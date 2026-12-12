# -*- coding: utf-8 -*-
"""V244 experimental blue coupon: train on PRIOR completed walk-forward tests only.
Historical tests are simulations, not proof of predictive advantage.
"""
from collections import Counter,defaultdict
from ogrenen_beyin_v242 import frozen_pools

def blue_forecast(history, base, records):
    if not history or not base:
        return None
    source_no=int(history[-1]["no"])
    # Strict temporal boundary. Never use a test of the target or later.
    prior=[r for r in records.values() if int(r["target_no"])<=source_no
           and r.get("type")=="RETROSPECTIVE_WALK_FORWARD"]
    prior.sort(key=lambda r:int(r["target_no"]))
    # Only selected numbers were logged. Shrink estimates to the 25% baseline
    # and avoid rewarding tiny groups or raw success counts.
    stats=defaultdict(lambda:[0,0])
    for r in prior:
        for f in r.get("features",[]):
            keys=[("pool",f["pool"]),("position",f["pool"],f["position"]),
                  ("repeat",bool(f["previous_draw"])),
                  ("pool_repeat",f["pool"],bool(f["previous_draw"])),
                  ("band",f["band"])]
            for key in keys:
                stats[key][0]+=1
                stats[key][1]+=int(f["hit"])
    def adjustment(key):
        n,h=stats[key]
        # Bayesian shrinkage: 40 baseline-equivalent observations.
        return (h+10)/(n+40)-.25
    # Match the existing hourly-frozen V243 pools exactly.
    pools=base["pools"]
    loc={n:(pi+1,pos+1) for pi,p in enumerate(pools) for pos,n in enumerate(p)}
    previous=set(history[-1]["nums"])
    scores={}
    base_ranks={n:i/79 for i,n in enumerate(sorted(range(1,81),key=lambda n:float(base["score"][n])))}
    for n in range(1,81):
        pool,pos=loc[n]
        repeat=n in previous
        # V243 prior-only score + weak historical feature corrections.
        evidence=(.30*adjustment(("pool",pool))
                  +.25*adjustment(("position",pool,pos))
                  +.20*adjustment(("repeat",repeat))
                  +.15*adjustment(("pool_repeat",pool,repeat))
                  +.10*adjustment(("band",(n-1)//10+1)))
        # Normalise V243 scores to prevent the old model dominating blue.
        scores[n]=.45*base_ranks[n]+.55*(.5+evidence)
    # Allow dynamic pool quotas, cap 4 per pool for diversity, same as V243.
    chosen=[];counts=Counter()
    pink=set(base["pink"]);yellow=set(base["yellow"])
    for _ in range(10):
        candidates=[n for n in range(1,81) if n not in chosen and counts[loc[n][0]]<4]
        # Allow shared selections, but ensure blue cannot clone pink or yellow.
        eligible=[n for n in candidates if (n not in pink or len(pink.intersection(chosen))<5)
                  and (n not in yellow or len(yellow.intersection(chosen))<6)]
        if eligible: candidates=eligible
        n=max(candidates,key=lambda n:(scores[n]-.035*counts[loc[n][0]],-n))
        chosen.append(n)
        counts[loc[n][0]]+=1
    return {"blue":sorted(chosen),"score":scores,"pool_counts":dict(counts),
            "training_tests":len(prior),"source_no":source_no,
            "model":"V244_EXPERIMENTAL_BLUE"}
