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

def predict(masks,training,model="frequency",count=20):
    """Pre-aggregate historical groups once; O(training * 80), not per candidate."""
    if model in ("frequency","recency"):
        score=lambda m: (m.bit_count() if model=="frequency" else
                         sum((6-j)*bool(m&(1<<j)) for j in range(5)))
        return sorted(range(1,81),key=lambda n:(-score(masks[n]),n))[:count]
    def group(m):
        if model=="mask":return m
        if model=="pair":return (m.bit_count(),bool(m&1),bool(m&2))
        return m.bit_count()
    counts=defaultdict(lambda:[0,0])
    for record in training:
        for n in range(1,81):
            z=counts[group(record["masks"][n])]
            z[0]+=int(n in record["actual"])
            z[1]+=1
    alpha=400 if model=="mask" else 150
    def score(n):
        hit,seen=counts[group(masks[n])]
        return (hit+alpha*.25)/(seen+alpha)
    return sorted(range(1,81),key=lambda n:(-score(n),n))[:count]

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
