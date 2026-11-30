"""Local statistical scores for PaySim type and log amount."""

import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.optimize import minimize
from scipy.special import expit


TYPES = ("CASH_IN", "CASH_OUT", "DEBIT", "PAYMENT", "TRANSFER")


def features(frame):
    codes = frame.type.map({name: i for i, name in enumerate(TYPES)}).to_numpy(dtype=int)
    return codes, np.log1p(frame.amount.to_numpy())


def design(t, a):
    return np.column_stack((np.eye(len(TYPES))[t], a))


def kth_distances(values, queries, orders):
    """Exact 1-D radii, retaining duplicate observations."""
    out = np.full((len(queries), len(orders)), np.inf)
    if not len(values):
        return out
    k = max(orders)
    queries = np.asarray(queries, dtype=float)
    pivot = np.searchsorted(values, queries)
    positions = pivot[:, None] + np.arange(-k, k)
    valid = (positions >= 0) & (positions < len(values))
    distances = np.abs(values[positions.clip(0, len(values)-1)] - queries[:, None])
    distances[~valid] = np.inf
    distances.sort(axis=1)
    return distances[:, np.asarray(orders)-1]


def volume(a, radius):
    return radius + np.minimum(a, radius)


class ConditionalIndex:
    def __init__(self, t, a, y, alpha, grid_step):
        self.pools = [[np.sort(a[(t == i) & (y == c)]) for c in (0, 1)] for i in range(len(TYPES))]
        self.counts = np.array([[len(x) for x in pair] for pair in self.pools])
        self.prior = self.counts.sum(axis=0)
        probs = (self.counts + alpha) / (self.prior + alpha * len(TYPES))
        self.type_evidence = np.log(probs[:, 1]) - np.log(probs[:, 0])
        edges = np.arange(int(np.ceil(a.max()/grid_step)) + 2) * grid_step
        self.centers = (edges[:-1] + edges[1:]) / 2
        self.step = grid_step
        self.bins = [[np.histogram(values, bins=edges)[0] for values in pair] for pair in self.pools]

    def radii(self, types, amounts, orders):
        result = np.full((len(amounts), 2, len(orders)), np.inf)
        for i, pair in enumerate(self.pools):
            mask = types == i
            if mask.any():
                for c, pool in enumerate(pair):
                    result[mask, c] = kth_distances(pool, amounts[mask], orders)
        return result

    def distance_scores(self, t, a, radii, epsilon):
        supported = np.isfinite(radii).all(axis=1)
        safe = np.maximum(radii[supported], epsilon)
        relative = np.zeros(len(a))
        amount = relative.copy()
        relative[supported] = np.log(safe[:, 0]) - np.log(safe[:, 1])
        sizes = self.counts[t[supported]]
        spans = volume(a[supported, None], safe)
        amount[supported] = (
            np.log(sizes[:, 0]) - np.log(sizes[:, 1])
            + np.log(spans[:, 0]) - np.log(spans[:, 1])
        )
        return relative, amount, amount + self.type_evidence[t]

    def kde(self, t, a, bandwidth):
        evidence = self.type_evidence[t].copy()
        for i, histograms in enumerate(self.bins):
            mask = t == i
            if not mask.any() or (self.counts[i] == 0).any():
                continue
            densities = []
            for c, histogram in enumerate(histograms):
                smooth = gaussian_filter1d(histogram.astype(float), bandwidth/self.step, mode="reflect")
                smooth /= self.counts[i, c] * self.step
                density = np.interp(a[mask], self.centers, smooth, right=0)
                densities.append(np.log(np.maximum(density, 1e-12)))
            evidence[mask] += densities[1] - densities[0]
        return evidence


class CosineIndex:
    """Exact candidate reduction for one-hot type plus standardized scalar amount."""

    def __init__(self, t, a, labels, k):
        self.mean, self.scale = float(a.mean()), float(a.std())
        self.labels, self.k, self.types = labels, k, t
        self.angle = np.arctan((a - self.mean) / self.scale)
        self.axis = np.sin(self.angle)
        self.indices = []
        for kind in range(len(TYPES)):
            same = np.flatnonzero(t == kind)
            outside = np.flatnonzero(t != kind)
            ascending = same[np.argsort(self.angle[same], kind="stable")]
            descending = same[np.argsort(-self.angle[same], kind="stable")]
            low = outside[np.argsort(self.axis[outside], kind="stable")[:k]]
            high = outside[np.argsort(-self.axis[outside], kind="stable")[:k]]
            self.indices.append((ascending, descending, low, high, outside[:k]))

    def _slice(self, order, insertion):
        at = insertion[:, None] + np.arange(self.k)
        return np.where(at < len(order), order[at.clip(0, len(order)-1)], -1) if len(order) else np.full_like(at, -1)

    def neighbors(self, types, amount):
        result = np.empty((len(amount), self.k), dtype=int)
        weights = np.empty_like(result, dtype=float)
        angle = np.arctan((amount - self.mean) / self.scale)
        for kind, (asc, desc, low, high, neutral) in enumerate(self.indices):
            mask = types == kind
            theta = angle[mask]
            if not len(theta):
                continue
            right = self._slice(asc, np.searchsorted(self.angle[asc], theta, side="left"))
            left = self._slice(desc, np.searchsorted(-self.angle[desc], -theta, side="right"))
            cross = np.where(theta[:, None] > 0, high, np.where(theta[:, None] < 0, low, neutral))
            choices = np.column_stack((left, right, cross))
            delta = theta[:, None] - self.angle[choices]
            loss = np.where(self.types[choices] == kind, 2*np.sin(delta/2)**2,
                            1 - np.sin(theta[:, None])*self.axis[choices])
            loss[choices < 0] = np.inf
            top = np.lexsort((choices, loss), axis=1)[:, :self.k]
            result[mask] = np.take_along_axis(choices, top, axis=1)
            weights[mask] = np.maximum(1 - np.take_along_axis(loss, top, axis=1), 0)
        return result, weights

    def scores(self, types, amounts):
        ids, weights = self.neighbors(types, amounts)
        labels = self.labels[ids]
        ordinary = labels.mean(axis=1)
        denominator = weights.sum(axis=1)
        weighted = np.divide((labels*weights).sum(axis=1), denominator,
                             out=ordinary.copy(), where=denominator > 0)
        return ordinary, weighted


def operating_threshold(y, scores, fpr):
    """Strict score > threshold with ties kept below the operating threshold."""
    negatives = np.sort(scores[~y])
    budget = int(np.floor(fpr * len(negatives)))
    boundary = negatives[-(budget+1)]
    return float(boundary), budget


def calibrate(scores, y):
    mean, scale = float(scores.mean()), max(float(scores.std()), 1e-12)
    z = (scores - mean) / scale

    def objective(w):
        logits = w[0] + w[1]*z
        residual = expit(logits) - y
        loss = np.mean(np.logaddexp(0, logits) - y*logits) + 5e-7*w[1]**2
        return loss, np.array([residual.mean(), (residual*z).mean() + 1e-6*w[1]])

    prevalence = y.mean()
    fit = minimize(objective, [np.log(prevalence/(1-prevalence)), 1.], jac=True,
                   method="L-BFGS-B", bounds=[(None, None), (0, None)])
    if not fit.success:
        raise ValueError(f"Calibration failed: {fit.message}")
    return dict(center=mean, scale=scale, intercept=float(fit.x[0]), slope=float(fit.x[1]))


def probability(scores, calibration):
    c = calibration
    return expit(c["intercept"] + c["slope"] * (scores-c["center"])/c["scale"])
