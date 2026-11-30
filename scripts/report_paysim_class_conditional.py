"""Open sealed PaySim outcomes only after frozen scores exist, then report once."""

import json
import zipfile

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.special import expit, logit
from sklearn.metrics import (average_precision_score, brier_score_loss, log_loss,
                             precision_recall_curve, roc_auc_score, roc_curve)

from fraud_harness.class_conditional import probability
from scripts.seal_paysim_class_conditional import DATA, ROOT, digest


MODELS = {
    "type": "Type only", "knn_majority": "KNN majority", "knn": "Tuned KNN",
    "weighted_knn": "Weighted KNN", "relative": "Relative radius", "density": "Factored density",
    "amount_density_only": "Amount density", "kde": "KDE", "logistic": "Logistic", "boosting": "Boosting",
}
REFERENCES = ("natural", "enriched", "full")
TARGET_TYPES = ("CASH_OUT", "TRANSFER")


def classification(y, prediction):
    tp = int((y & prediction).sum())
    fp = int((~y & prediction).sum())
    pos, neg = int(y.sum()), int((~y).sum())
    fn, tn = pos-tp, neg-fp
    den = np.sqrt(float((tp+fp)*(tp+fn)*(tn+fp)*(tn+fn)))
    return dict(tp=tp,fp=fp,tn=tn,fn=fn,recall=tp/pos if pos else np.nan,
                fpr=fp/neg if neg else np.nan, precision=tp/(tp+fp) if tp+fp else np.nan,
                f1=2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else np.nan,
                mcc=(tp*tn-fp*fn)/den if den else 0.)


def ranking(y, scores):
    if not y.any() or y.all():
        return dict(average_precision=np.nan,roc_auc=np.nan)
    return dict(average_precision=average_precision_score(y,scores),roc_auc=roc_auc_score(y,scores))


def interval(a, b, rng, reps):
    delta = a.astype(int)-b.astype(int)
    count = np.bincount(delta+1,minlength=3)
    simulated = rng.multinomial(len(delta),count/len(delta),size=reps)
    lo,hi = np.quantile((simulated[:,2]-simulated[:,0])/len(delta),[.025,.975])
    return dict(delta=float(delta.mean()),lower=lo,upper=hi,n=len(delta),
                upward=int(count[2]),downward=int(count[0]))


def open_outcomes():
    seal = json.loads((ROOT/"seal.json").read_text())
    frozen_path = ROOT/"frozen_models.json"
    frozen = json.loads(frozen_path.read_text())
    receipt = json.loads((ROOT/"score_receipt.json").read_text())
    for path, expected in ((frozen_path,receipt["models_sha256"]),
                           (ROOT/"sealed_scores.npz",receipt["scores_sha256"]),
                           (ROOT/"sealed_features.csv.gz",seal["sealed_features_sha256"]),
                           (ROOT/"protocol.json",frozen["protocol_sha256"]),
                           (ROOT/"seal.json",frozen["seal_sha256"]),
                           (DATA,seal["archive_sha256"])):
        if digest(path) != expected:
            raise ValueError(f"Outcome gate failed: {path}")
    with np.load(ROOT/"sealed_scores.npz") as archive:
        scores = {name:archive[name] for name in archive.files if name != "row_ids"}
        ids = archive["row_ids"]
    targets = pd.read_csv(ROOT/"sealed_features.csv.gz",usecols=["row_id","step","type","amount"]).set_index("row_id")
    np.testing.assert_array_equal(ids,targets.index)
    with zipfile.ZipFile(DATA) as archive, archive.open(archive.namelist()[0]) as source:
        later = pd.read_csv(source,usecols=["isFraud"],skiprows=range(1,seal["development_prefix_rows"]+1),
                            dtype={"isFraud":"int8"})
    offset = ids - seal["development_prefix_rows"]
    assert np.all((offset >= 0) & (offset < len(later)))
    y = later.isFraud.to_numpy()[offset].astype(bool)
    return frozen, scores, targets, y


def tables(frozen,scores,targets,y,config):
    types = targets.type.to_numpy()
    points, ranks, reliability, priors, contrasts = [], [], [], [], []
    predictions, probabilities = {}, {}
    groups = {"overall":np.ones(len(y),dtype=bool), **{t:types==t for t in TARGET_TYPES}}
    groups["excluding_exact_10m"] = targets.amount.ne(10_000_000).to_numpy()
    groups |= {f"steps_{start}_{end}":targets.step.between(start,end).to_numpy()
               for start,end in ((601,650),(651,700),(701,743))}
    support = frozen["validation_support"]["calibrate"]
    pi_cal = support["1"] / sum(support.values())
    class_counts = pd.read_csv(ROOT/"reference_counts.csv").query("reference=='full'")
    pi_ref = class_counts.loc[class_counts.isFraud.eq(1),"count"].sum()/class_counts["count"].sum()
    for key,score in scores.items():
        ref,method = key.split("/")
        settings = frozen["settings"][ref][method]
        prob = probability(score,settings["calibration"])
        probabilities[key]=prob
        for group,mask in groups.items():
            sy,ns,p = y[mask], score[mask], prob[mask]
            ranks.append(dict(reference=ref,method=method,group=group,n=len(sy),
                              fraud=int(sy.sum()),**ranking(sy,ns),
                              brier=brier_score_loss(sy,p),log_loss=log_loss(sy,p,labels=[0,1])))
            for fpr in config["operating_fprs"]:
                pred = ns>settings["thresholds"][str(fpr)]
                if group == "overall" and fpr == config["metric_primary_fpr"]:
                    predictions[key]=pred
                points.append(dict(reference=ref,method=method,group=group,target_fpr=fpr,
                                   **classification(sy,pred)))
        edges = np.array([0,.0001,.0005,.001,.005,.01,.02,.05,.1,.2,.5,1.000001])
        for left,right in zip(edges,edges[1:]):
            sel=(prob>=left)&(prob<right)
            if sel.any():
                reliability.append(dict(reference=ref,method=method,lower=left,upper=right,
                                        count=int(sel.sum()),average_prediction=prob[sel].mean(),
                                        empirical_rate=y[sel].mean()))
        if method=="density":
            calibrated_shift = expit(logit(np.clip(prob,1e-15,1-1e-15))+logit(pi_ref)-logit(pi_cal))
            for name,p in (("raw_historical_prior",expit(score+logit(pi_ref))),
                           ("raw_validation_prior",expit(score+logit(pi_cal))),
                           ("validation_calibrated",prob),("calibrated_shift_to_historical",calibrated_shift)):
                priors.append(dict(reference=ref,variant=name,calibration_prevalence=pi_cal,
                                   historical_prevalence=pi_ref,**ranking(y,score),
                                   brier=brier_score_loss(y,p),log_loss=log_loss(y,p,labels=[0,1])))
    rng=np.random.default_rng(config["bootstrap_seed"])
    comparisons=[(f"natural/{name}","natural/knn") for name in MODELS if name!="knn"]
    comparisons += [("enriched/knn","natural/knn"),("full/density","natural/density"),
                    ("enriched/density","natural/density"),("full/density","full/knn"),
                    ("enriched/density","enriched/knn"),("natural/density","natural/type")]
    for a,b in comparisons:
        for group in ("overall",*TARGET_TYPES):
            for label,metric in ((True,"recall"),(False,"fpr")):
                mask=groups[group] & (y==label)
                if mask.any():
                    contrasts.append(dict(after=a,before=b,group=group,metric=metric,
                                     **interval(predictions[a][mask],predictions[b][mask],rng,
                                                config["bootstrap_replicates"])))
    for a,b in (("natural/density","natural/type"),("natural/density","natural/knn")):
        cash=y & groups["CASH_OUT"]
        transfer=y & groups["TRANSFER"]
        if cash.any() and transfer.any():
            parts=[]
            for mask in (cash,transfer):
                diff=predictions[a][mask].astype(int)-predictions[b][mask].astype(int)
                freq=np.bincount(diff+1,minlength=3)
                draws=rng.multinomial(len(diff),freq/len(diff),size=config["bootstrap_replicates"])
                parts.append((diff.mean(),(draws[:,2]-draws[:,0])/len(diff)))
            lo,hi=np.quantile(parts[0][1]-parts[1][1],[.025,.975])
            contrasts.append(dict(after=a,before=b,group="CASH_OUT minus TRANSFER",metric="recall interaction",
                                  delta=parts[0][0]-parts[1][0],lower=lo,upper=hi,n=int(cash.sum()+transfer.sum())))
    return (pd.DataFrame(points),pd.DataFrame(ranks),pd.DataFrame(reliability),
            pd.DataFrame(priors),pd.DataFrame(contrasts),probabilities)


def plots(scores,y,points,reliability,ranks):
    directory=ROOT/"figures"
    directory.mkdir(exist_ok=True)
    plt.rcParams.update({"font.family":"DejaVu Sans","font.size":10,"axes.spines.top":False,
                         "axes.spines.right":False,"figure.facecolor":"white"})
    colors=plt.get_cmap("tab10").colors
    natural=[(f"natural/{m}",MODELS[m]) for m in MODELS if m!="knn_majority"]+[("enriched/knn","2% tuned KNN")]

    def finish(fig, name, note):
        fig.text(.075,.021,note,fontsize=9,color="#4f6073")
        fig.tight_layout(rect=(.05,.065,.99,.97))
        for ext in ("png","svg"):
            fig.savefig(directory/f"{name}.{ext}",dpi=200,facecolor="white")
        plt.close(fig)

    for mode in ("pr","roc"):
        fig,ax=plt.subplots(figsize=(10.5,5.8))
        for (key,label),color in zip(natural,colors):
            if mode=="pr":
                p,r,_=precision_recall_curve(y,scores[key])
                ax.step(r,p,where="pre",label=label,color=color,lw=1.4)
            else:
                fpr,tpr,_=roc_curve(y,scores[key])
                ax.plot(fpr*100,tpr,label=label,color=color,lw=1.4)
        if mode=="pr":
            ax.axhline(y.mean(),color="#8b96a2",ls="--",lw=.9)
            ax.set(xlabel="Recall",ylabel="Precision",title="Precision–recall on the same-period holdout")
        else:
            ax.set(xlim=(0,.55),ylim=(0,.38),xlabel="False-positive rate (%)",ylabel="Recall",title="ROC at low false-positive rates")
        ax.legend(loc="best",fontsize=8,ncol=2,frameon=False)
        ax.grid(alpha=.2)
        finish(fig,"01_precision_recall" if mode=="pr" else "02_low_fpr_roc",
               "Raw score curves describe ranking; reported operating points use thresholds frozen on validation.")

    fig,ax=plt.subplots(figsize=(10.5,5.5))
    for (key,label),color in zip(natural,colors):
        ref,method=key.split("/")
        frame=points.query("group=='overall' and reference==@ref and method==@method")
        ax.plot(frame.target_fpr*100,frame.recall*100,marker="o",ms=3.5,color=color,label=label)
    ax.set(xscale="log",xlabel="Validation-targeted FPR (%)",ylabel="Holdout recall (%)",
           title="Recall at frozen validation operating points")
    ax.legend(fontsize=8,ncol=2,frameon=False)
    ax.grid(alpha=.2)
    finish(fig,"03_operating_points","Recall is measured on held-out rows; realized FPR can differ from the validation target.")

    fig,axes=plt.subplots(1,2,figsize=(11,4.9))
    for key,label,ax in (("natural/density","Factored density",axes[0]),("natural/knn","Tuned KNN",axes[1])):
        s=scores[key]
        bins=np.linspace(s.min()-1e-9,s.max()+1e-9,41)
        for c,name,col in ((False,"Legitimate","#305d92"),(True,"Fraud","#a44970")):
            ax.hist(s[y==c],bins=bins,density=True,histtype="step",lw=1.6,label=name,color=col)
        ax.set(title=label,xlabel="Raw score",ylabel="Within-class density")
        ax.legend(frameon=False)
    finish(fig,"04_score_distributions","Per-class normalization highlights overlap independently of the fraud base rate.")

    fig,axes=plt.subplots(1,2,figsize=(11,5))
    for group,ax in zip(TARGET_TYPES,axes):
        subset=ranks.query("reference=='natural' and group==@group and method!='knn_majority'")
        labels=[MODELS[m] for m in subset.method]
        ax.barh(labels,subset.roc_auc,color="#5279a4")
        ax.axvline(.5,ls="--",lw=1,color="#7c8695")
        ax.set(title=group,xlabel="Within-type ROC-AUC",xlim=(0,1))
        ax.tick_params(axis="y",labelsize=8)
    finish(fig,"05_transaction_type","Type-only is constant within each type; AUC measures discriminatory benefit of amount evidence.")

    fig,axes=plt.subplots(1,2,figsize=(11,5))
    for method,color in zip(("knn","density","kde","boosting"),colors):
        rows=points.query("group=='overall' and target_fpr==0.001 and method==@method").set_index("reference").loc[list(REFERENCES)]
        for key,ax in zip(("recall","fpr"),axes):
            ax.plot(["Natural 100k","2% 100k","Full"],rows[key]*100,marker="o",color=color,label=MODELS[method])
    axes[0].set(ylabel="Holdout recall (%)",title="Fraud recall")
    axes[1].set(ylabel="Holdout FPR (%)",title="False-positive rate")
    axes[0].legend(frameon=False,fontsize=8)
    finish(fig,"06_reference_population","Same eligible universe and holdout; the full pool comparison varies data coverage.")

    fig,ax=plt.subplots(figsize=(10,5.7))
    for method,color in zip(("type","knn","density","kde","logistic","boosting"),colors):
        rows=reliability.query("reference=='natural' and method==@method")
        ax.plot(rows.average_prediction,rows.empirical_rate,marker="o",ms=4,label=MODELS[method],color=color)
    ax.plot([0,1],[0,1],ls="--",color="#8b96a2",lw=1)
    ax.set(xlim=(0,1),ylim=(0,1),xlabel="Mean calibrated prediction",ylabel="Observed fraud share",
           title="Reliability of calibration learned on earlier validation rows")
    ax.legend(frameon=False,fontsize=8)
    finish(fig,"07_calibration","Fixed probability bins; exact bin support and calibration metrics are in the tables.")

    fig,axes=plt.subplots(1,2,figsize=(11,5))
    curves=pd.read_csv(ROOT/"likelihood_curves.csv")
    for kind,ax in zip(TARGET_TYPES,axes):
        for ref,col in zip(REFERENCES,colors):
            rows=curves.query("type==@kind and reference==@ref")
            ax.plot(rows.log_amount,rows.combined_log_ratio,label=ref,color=col)
        ax.axhline(0,color="#8b96a2",lw=.8)
        ax.set(title=kind,xlabel="log(1 + amount)",ylabel="Factored log-likelihood ratio")
    axes[0].legend(frameon=False)
    finish(fig,"08_likelihood_ratio","Curves are calculated from the frozen historical models, without holdout labels.")


def main():
    frozen,scores,targets,y=open_outcomes()
    config=json.loads((ROOT/"protocol.json").read_text())
    points,ranks,reliability,priors,contrasts,_=tables(frozen,scores,targets,y,config)
    for name,table in (("holdout_operating_points",points),("holdout_ranking_calibration",ranks),
                       ("reliability_bins",reliability),("prior_calibration_ablation",priors),
                       ("paired_intervals",contrasts)):
        table.to_csv(ROOT/f"{name}.csv",index=False)
    holdout_summary={"n":len(y),"fraud":int(y.sum()),"legitimate":int((~y).sum()),
                     "first_step":int(targets.step.min()),"last_step":int(targets.step.max())}
    (ROOT/"holdout_summary.json").write_text(json.dumps(holdout_summary,indent=2)+"\n")
    targets.drop(columns="amount").assign(isFraud=y.astype(int)).rename_axis("row_id").to_csv(
        ROOT/"holdout_outcomes.csv.gz", compression={"method":"gzip","mtime":0})
    plots(scores,y,points,reliability,ranks)
    print(holdout_summary)
    print(points.query("group=='overall' and target_fpr==0.001").to_string(index=False))


if __name__=="__main__":
    main()
