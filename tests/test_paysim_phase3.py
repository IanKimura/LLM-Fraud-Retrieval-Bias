import json
from pathlib import Path
import unittest
from collections import Counter

import pandas as pd

from scripts.plan_paysim_phase3 import balanced_ids, counterbalance, render, sample_targets, schedule


class Phase3Tests(unittest.TestCase):
    def setUp(self):
        self.template = json.loads(Path("configs/paysim_phase3_prompts.json").read_text())
        self.ref = pd.DataFrame({
            "type": ["TRANSFER"]*24 + ["CASH_OUT"]*24,
            "amount": [100]*48, "isFraud": ([0]*12+[1]*12)*2,
            "nameOrig": ["SECRET_ENDPOINT"]*48, "isFlaggedFraud": [1]*48,
        }, index=range(200,248))
        self.rates = {"historical":.08,"sample":.085}
        self.evidence = dict(type_llr=.3,amount_llr=.2,combined_llr=.5,risk_pct=.1234,
                             prediction="SECRET_BINARY_PREDICTION")

    def test_class_balanced_ties_and_missing_support(self):
        got = balanced_ids(self.ref.sample(frac=1,random_state=21),"TRANSFER",100)
        self.assertEqual(got,list(range(200,210))+list(range(212,222)))
        self.assertEqual(self.ref.loc[got].isFraud.sum(),10)
        with self.assertRaises(ValueError):
            balanced_ids(self.ref,"DEBIT",100)

    def test_frozen_prompt_differences_and_field_allowlist(self):
        ids = balanced_ids(self.ref,"TRANSFER",100)
        history = self.ref.loc[ids]
        outputs = {c:render(self.template,c,"TRANSFER",100,history,self.rates,self.evidence)
                   for c in "ABCDE"}
        for text in outputs.values():
            lines = text.splitlines()
            start = lines.index(self.template["history_header"])
            self.assertEqual(len(lines[start+1:start+21]),20)
            self.assertEqual(lines[start+21],"Target (type,amount): TRANSFER,100.00")
            self.assertNotIn("SECRET",text)
            self.assertNotIn("isFlaggedFraud",text)
            for line in lines[start+1:start+21]:
                self.assertRegex(line,r"^TRANSFER,100\.00,[01]$")
            self.assertTrue(text.endswith("Explanation: <one brief sentence>"))
        self.assertEqual(outputs["A"],outputs["B"])
        self.assertNotIn("Background:",outputs["B"])
        self.assertIn("deliberately balanced",outputs["C"])
        self.assertNotIn("Frozen statistical evidence",outputs["C"])
        self.assertIn("Frozen statistical evidence",outputs["D"])
        self.assertIn("selected by similarity",outputs["E"])

    def test_retrieval_support_sampling_exclusion_and_order_reproducibility(self):
        n = 210
        pool = pd.DataFrame({"type":["TRANSFER"]*n+["DEBIT"]},index=range(n+1))
        y = pd.Series([0]*105+[1]*105+[1],index=pool.index)
        counts = self.ref.groupby(["type","isFraud"]).size().unstack()
        eligible, ids = sample_targets(pool,y,counts,{0,105})
        self.assertNotIn(0,eligible)
        self.assertNotIn(105,eligible)
        self.assertNotIn(n,eligible)
        self.assertEqual(y.loc[ids[:50]].sum(),25)
        self.assertEqual(ids,sample_targets(pool,y,counts,{0,105})[1])
        table = pool.loc[ids[:50]].assign(isFraud=y)
        self.assertEqual(schedule(table,"ABCDE"),schedule(table,"ABCDE"))
        for config in ("ABCDE","ACD"):
            orders = counterbalance(config)
            adjacency = Counter()
            adjacency.update((a,b) for order in orders for a,b in zip(order,order[1:]))
            self.assertEqual(len(set(adjacency.values())),1)


if __name__ == "__main__":
    unittest.main()
