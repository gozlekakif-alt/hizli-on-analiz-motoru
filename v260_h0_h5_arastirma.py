# -*- coding: utf-8 -*-
"""V260: H0 target vs H1..H5 (five immediately preceding draws).
Strictly chronological, deterministic research. No future-target leakage.
This H1..H5 naming is unrelated to the legacy five 16-number pools.
"""
from collections import defaultdict
from datetime import datetime
from math import sqrt

def ordered_valid(draws):
    result=[]
    for d in draws:
        try:
            nums=set(map(int,d["nums"]))
            if len(nums)!=20 or min(nums)<1 or max(nums)>80:continue
            result.append({"no":int(d["no"]),"dt":str(d["dt"]),"nums":nums})
        except (KeyError,TypeError,ValueError):continue
    return sorted(result,key=lambda d:(d["dt"],d["no"]))

def features(five):
    """five ordered H1,H2,H3,H4,H5, each 20 numbers."""
    masks=[0]*81
    for j,d in enumerate(five):
        for n in d["nums"]:masks[n]|=1<<j
    return masks

def sample(draws,i):
    if i<5:return None
    target=draws[i]
    previous=[draws[i-j] for j in range(1,6)]
    # Never bridge missing draw numbers or unrelated dates.
    if any(previous[j]["no"]!=target["no"]-j-1 for j in range(5)):return None
    masks=features(previous)
    actual=target["nums"]
    return {"no":target["no"],"dt":target["dt"],"masks":masks,
            "actual":actual,"overlap":[len(actual & p["nums"]) for p in previous],
            "union":len(actual & set().union(*(p["nums"] for p in previous)))}

def _score(mask,model,training):
    # Smoothed probability estimates: sparse patterns shrink to chance (0.25).
    if model=="frequency":
        return mask.bit_count()
    if model=="recency":
        return sum((6-j)*bool(mask&(1<<j)) for j in range(5))
    if model=="mask":
        group=mask
    elif model=="pair":
        group=(mask.bit_count(),bool(mask&1),bool(mask&2))
    else:
        group=mask.bit_count()
    hits=0;seen=0
    for record in training:
        for n in range(1,81):
            m=record["masks"][n]
            k=m if model=="mask" else ((m.bit_count(),bool(m&1),bool(m&2)) if model=="pair" else m.bit_count())
            if k==group:
                seen+=1
                hits+=int(n in record["actual"])
    alpha=400 if model=="mask" else 150
    return (hits+alpha*0.25)/(seen+alpha)

def predict(masks,training,model="frequency",count=20):
    # Scores depend ONLY on preceding historical targets and H1..H5.
    distinct=set(masks[1:])
    scores={m:_score(m,model,training) for m in distinct}
    return sorted(range(1,81),key=lambda n:(-scores[masks[n]],n))[:count]

def backtest(draws,min_train=120,limit=120):
    valid=[r for i in range(len(draws)) if (r:=sample(draws,i)) is not None]
    if len(valid)<=min_train:return {"total":len(valid),"tested":0,"rows":[],"summary":[],"next":None}
    # Chronological rolling evaluation; last N targets only; train only earlier.
    start=max(min_train,len(valid)-limit)
    models=("frequency","recency","learned_frequency","mask","pair")
    rows=[]
    for i in range(start,len(valid)):
        target=valid[i];training=valid[max(0,i-300):i]
        row={"H0":target["no"],"Tarih":target["dt"],"H0-H1":target["overlap"][0],
             "H0-H2":target["overlap"][1],"H0-H3":target["overlap"][2],
             "H0-H4":target["overlap"][3],"H0-H5":target["overlap"][4],
             "H0-birlesim":target["union"]}
        for model in models:
            pred=predict(target["masks"],training,model)
            row[model]=len(set(pred)&target["actual"])
        rows.append(row)
    summary=[]
    for model in models:
        scores=[r[model] for r in rows]
        summary.append({"Model":model,"Ortalama / 20":round(sum(scores)/len(scores),3),
                        "8+ isabet":sum(x>=8 for x in scores),
                        "Test sayisi":len(scores)})
    return {"total":len(valid),"tested":len(rows),"rows":rows,"summary":summary}

def next_predictions(draws,min_train=120):
    valid=[r for i in range(len(draws)) if (r:=sample(draws,i)) is not None]
    if len(draws)<5 or len(valid)<min_train:return None
    five=list(reversed(draws[-5:]))
    if any(five[j]["no"]!=draws[-1]["no"]-j for j in range(5)):return None
    masks=features(five)
    training=valid[-300:]
    return {"next_no":draws[-1]["no"]+1,"after":draws[-1]["dt"],
            "models":{m:predict(masks,training,m) for m in
                      ("frequency","recency","learned_frequency","mask","pair")}}
