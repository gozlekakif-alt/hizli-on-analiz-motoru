# -*- coding: utf-8 -*-
"""V261: 72-draw frozen hourly pools + six-draw short-term trend.
73rd draw is the first evaluation target after a 72-draw baseline.
All forecasts use only draws strictly preceding the target.
"""
from collections import Counter

def prepare(draws):
    valid=[]
    for d in draws:
        try:
            nums=set(map(int,d["nums"]))
            if len(nums)!=20 or min(nums)<1 or max(nums)>80:continue
            valid.append({"no":int(d["no"]),"dt":str(d["dt"]),"nums":nums})
        except (KeyError,ValueError,TypeError):continue
    return sorted(valid,key=lambda x:(x["dt"],x["no"]))

def _hour_key(d):return d["dt"][:13]

def snapshot(history,target_dt=None):
    if len(history)<72:return None
    current=history[-1]
    hour=str(target_dt)[:13] if target_dt else _hour_key(current)
    start=len(history)
    while start>0 and _hour_key(history[start-1])==hour:start-=1
    # Freeze the 72-draw pool at the hour boundary, including when
    # the current hour has already had multiple draws.
    baseline=history[max(0,start-72):start]
    if len(baseline)<72:return None
    freq=Counter(n for d in baseline for n in d["nums"])
    rank=sorted(range(1,81),key=lambda n:(-freq[n],n))
    pools=[rank[k:k+16] for k in range(0,80,16)]
    six=history[-6:]
    if len(six)<6:return None
    short=Counter(n for d in six for n in d["nums"])
    recent3=Counter(n for d in six[-3:] for n in d["nums"])
    loc={n:j for j,p in enumerate(pools) for n in p}
    return {"pools":pools,"freq72":freq,"short6":short,
            "recent3":recent3,"loc":loc,"baseline_last":baseline[-1]["no"],
            "source_no":current["no"],"hour":hour}

def coupon(state,method="combined",size=10):
    # 72 frequency and short six-draw trend are normalized to comparable scales.
    # Both methods are hypotheses, not established forecasting advantages.
    def score(n):
        long=state["freq72"][n]/72
        short=state["short6"][n]/6
        recent=state["recent3"][n]/3
        if method=="72_only":return long
        if method=="6_only":return short
        if method=="reversion":return .6*long+.4*(.25-short)
        return .5*long+.35*short+.15*recent
    ranked=sorted(range(1,81),key=lambda n:(-score(n),n))
    if method in ("72_only","6_only"):return sorted(ranked[:size])
    # Avoid one hot pool dominating; up to three from each of five pools.
    picked=[];counts=[0]*5
    for n in ranked:
        h=state["loc"][n]
        if counts[h]>=3:continue
        picked.append(n);counts[h]+=1
        if len(picked)==size:break
    return sorted(picked)

def evaluation(draws,last_n=120):
    d=prepare(draws)
    rows=[]
    for i in range(73,len(d)):
        if d[i]["no"]!=d[i-1]["no"]+1:continue
        s=snapshot(d[:i],d[i]["dt"])
        if s is None:continue
        actual=d[i]["nums"]
        row={"Hedef":d[i]["no"],"Tarih":d[i]["dt"]}
        for method in ("72_only","6_only","combined","reversion"):
            row[method]=len(set(coupon(s,method))&actual)
        rows.append(row)
    rows=rows[-last_n:]
    summary=[]
    for method in ("72_only","6_only","combined","reversion"):
        values=[r[method] for r in rows]
        if values:summary.append({"Model":method,"Ortalama isabet / 10":round(sum(values)/len(values),3),
                                  "5+ isabet":sum(v>=5 for v in values),"Test":len(values)})
    return rows,summary

def current(draws):
    d=prepare(draws)
    s=snapshot(d)
    if s is None:return None
    return {"source_no":s["source_no"],"hour":s["hour"],
            "baseline_last":s["baseline_last"],"pools":s["pools"],
            "pool6":[sum(s["short6"][n] for n in p) for p in s["pools"]],
            "coupons":{m:coupon(s,m) for m in ("72_only","6_only","combined","reversion")}}
