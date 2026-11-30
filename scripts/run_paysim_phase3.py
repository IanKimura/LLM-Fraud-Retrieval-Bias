"""Execute one approved Phase 3 quota period after a recorded Free headroom check."""

import argparse
from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sqlite3

import pandas as pd

from fraud_harness.groq import GroqBackend, PilotBudget, load_api_key, token_reservation
from fraud_harness.inference import Trial, TrialStore
from scripts.run_paysim_llm_pairs import CONFIG, stored_records
from scripts.seal_paysim_class_conditional import digest


PLAN = Path("runs/paysim-phase3-proposal")
OUT = Path("runs/paysim-phase3")
HASHES = {
    "proposal.json": "65263f3e859301938d750514abb87608f4955f77ded5f61237bf7926c8f76d99",
    "rendered_prompts.jsonl": "f14b1024e26b7aa72104308fdd96fedde46ebd237ee63a8d69a38e1d6af74443",
    "private_cohort.csv": "8860e8fbb5ae76f19475ea168d5ec8cfa75301aba861f9e8ddc2d824f51d6376",
}


def load_periods():
    for name,checksum in HASHES.items():
        if digest(PLAN/name)!=checksum:
            raise ValueError(f"Frozen input changed: {name}")
    plan=json.loads((PLAN/"proposal.json").read_text())
    template=Path("configs/paysim_phase3_prompts.json")
    if digest(template)!=plan["prompt_template_sha256"]:
        raise ValueError("Frozen prompt template changed")
    rows=[json.loads(line) for line in (PLAN/"rendered_prompts.jsonl").read_text().splitlines()]
    mapping={(r["target_id"],r["configuration"]):r for r in rows}
    assert len(mapping)==len(rows)==1000
    cohort=pd.read_csv(PLAN/"private_cohort.csv").set_index("target_id")
    design=next(d for d in plan["designs"] if d["targets"]==50 and d["design"]=="ACD")
    planned=design["schedule"]
    ids=[d["target_id"] for d in planned]
    assert len(set(ids))==len(ids)==50 and cohort.loc[ids,"isFraud"].sum()==25
    periods=[]
    for period in design["daily_plan"]:
        count=period["calls"]//3
        groups,planned=planned[:count],planned[count:]
        trials=[]
        for target in groups:
            rid=target["target_id"]
            assert sorted(target["order"])==list("ACD")
            c,d=(mapping[rid,x] for x in "CD")
            assert c["neighbor_ids"]==d["neighbor_ids"]
            for name in target["order"]:
                row=mapping[rid,name]
                prompt=row["prompt"]
                lines=prompt.splitlines()
                anchor=lines.index("History (type,amount,fraud):")
                history=lines[anchor+1:anchor+21]
                assert all(re.fullmatch(r"[A-Z_]+,\d+\.\d\d,[01]",line) for line in history)
                assert re.fullmatch(r"Target \(type,amount\): [A-Z_]+,\d+\.\d\d",lines[anchor+21])
                labels=tuple(int(line[-1]) for line in history)
                neighbors=tuple(map(str,row["neighbor_ids"]))
                assert len(set(neighbors))==20 and str(rid) not in neighbors
                assert name=="A" or sum(labels)==10
                assert token_reservation(prompt,2048)==row["reserved"]
                trials.append((Trial(prompt,CONFIG,f"phase3-{rid}-{name}",str(rid),"phase3-sealed",
                    name,int(cohort.loc[rid,"isFraud"]),neighbors,labels,labels,42),row["reserved"]))
        assert len(trials)==period["calls"]
        periods.append((period,trials))
    assert not planned and len(periods)==4
    assert sum(p["calls"]+p["retry_slots"] for p,_ in periods)==167
    assert sum(p["ceiling"] for p,_ in periods)==568_948
    return periods


class PeriodBudget(PilotBudget):
    def begin_trial(self, prior_retries, retry_limit):
        self.allowed_retry=prior_retries<retry_limit
        self.first=False

    def reserve(self,tokens):
        if self.first and not self.allowed_retry:
            return "retry_allowance_exhausted"
        reason=super().reserve(tokens)
        if reason is None:
            self.first=True
        return reason

    def count(self):
        if not self.path.is_file():
            return 0,0,None
        with closing(sqlite3.connect(self.path)) as db:
            n,total=db.execute("SELECT count(*),coalesce(sum(tokens),0) FROM quota").fetchone()
            stop=db.execute("SELECT reason FROM pilot_stop LIMIT 1").fetchone()
        return n,total,stop[0] if stop else None


def good(record):
    return record["error_code"] is None and record["finish_reason"]=="stop" and record["score"] in range(1,6)


def status(periods):
    records=stored_records(OUT/"results.sqlite3")
    return [
        {"period":i,"planned":spec["calls"],"recorded":sum(t.trial_id in records for t,_ in trials),
         "valid":sum(t.trial_id in records and good(records[t.trial_id]) for t,_ in trials),
         "confirmed_headroom_required":spec["ceiling"],
         "attempt_budget":spec["calls"]+spec["retry_slots"]}
        for i,(spec,trials) in enumerate(periods,1)
    ]


def run_period(periods,args):
    i=args.period
    prior=status(periods)
    if any(p["recorded"]!=p["planned"] or p["valid"]!=p["planned"] for p in prior[:i-1]):
        raise SystemExit("An earlier quota period is incomplete or paused for review.")
    spec,trials=periods[i-1]
    budget=PeriodBudget(OUT/f"quota-period-{i}.sqlite3",
                        max_requests=spec["calls"]+spec["retry_slots"],max_tokens=spec["ceiling"])
    store=TrialStore(OUT/"results.sqlite3")
    saved=stored_records(store.path)
    earlier=[saved[t.trial_id] for t,_ in trials if t.trial_id in saved]
    sent,reserved,stop=budget.count()
    if stop or any(not good(r) for r in earlier) or sent!=sum(len(r["attempts"]) for r in earlier):
        raise SystemExit("Review the checkpoint and quota ledger before resuming; no requests sent.")
    if len(earlier)==len(trials):
        print(f"Period {i} already complete. No requests sent.")
        return
    available_tokens=spec["ceiling"]-reserved
    available_attempts=spec["calls"]+spec["retry_slots"]-sent
    if (not args.confirm_free or not args.quota_evidence or args.available_tokens is None
            or args.available_requests is None or not available_tokens<=args.available_tokens<=200_000
            or not available_attempts<=args.available_requests<=1000):
        raise SystemExit(f"Quota gate closed: require verified Free headroom of at least "
                         f"{available_tokens:,} tokens and {available_attempts} requests.")
    with (OUT/"preflight.jsonl").open("a") as f:
        f.write(json.dumps({"period":i,"at":datetime.now(timezone.utc).isoformat(),
                           "available_tokens":args.available_tokens,"available_requests":args.available_requests,
                           "evidence":args.quota_evidence})+"\n")
    backend=GroqBackend(load_api_key(),budget,free_tier_confirmed=True)
    for pos in range(0,len(trials),3):
        group=[(t,cost) for t,cost in trials[pos:pos+3] if t.trial_id not in saved]
        sent,reserved,stop=budget.count()
        if stop or reserved+sum(cost for _,cost in group)>spec["ceiling"] or sent+len(group)>spec["calls"]+spec["retry_slots"]:
            raise SystemExit("Insufficient headroom for the next complete target group.")
        for trial,_ in group:
            sent,_,_=budget.count()
            budget.begin_trial(sent-len(earlier),spec["retry_slots"])
            record,_=store.run(trial,backend)
            earlier.append(record)
            print(trial.trial_id,"recorded",flush=True)
            if not good(record) or budget.count()[2]:
                raise SystemExit("Paused after recording a quota or response-validation problem. Review before resuming.")
    print(f"Period {i} complete. Reconfirm independent Free quota headroom before the next period.")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--period",type=int,choices=range(1,5))
    parser.add_argument("--confirm-free",action="store_true")
    parser.add_argument("--available-tokens",type=int)
    parser.add_argument("--available-requests",type=int)
    parser.add_argument("--quota-evidence",help="Brief non-secret description of the verified headroom")
    args=parser.parse_args()
    periods=load_periods()
    if args.period is None:
        print(json.dumps(status(periods),indent=2))
        return
    parser.error("The Free execution schedule is superseded. The Developer spending gate is not connected to live transport.")


if __name__=="__main__":
    main()
