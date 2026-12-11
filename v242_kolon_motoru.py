# -*- coding: utf-8 -*-
"""V242 coupon adapter: V241 ensemble plus leakage-free V242 draw experience."""
from collections import Counter
from itertools import combinations
from ogrenen_beyin_v241 import forecast as baseline_forecast, EXPERTS
from ogrenen_beyin_v242 import frozen_pools

def forecast(past, trained=None):
    if not past:
        return None
    base=baseline_forecast(past, trained=trained)
    # Frozen pools: first forecast of a new clock hour uses latest 72 draws.
    pools=frozen_pools(past)
    loc={n:i for i,p in enumerate(pools) for n in p}
    recent=past[-72:]
    counts={w:Counter(n for d in past[-w:] for n in d["nums"])
            for w in (3,6,12,36,72)}
    pairs=Counter()
    triples=Counter()
    for d in recent:
        nums=sorted(d["nums"])
        pairs.update(combinations(nums,2))
        triples.update(combinations(nums,3))
    last=set(past[-1]["nums"])
    # All terms are computed from completed draws only; no future leakage.
    def normalize(values):
        lo=min(values.values());hi=max(values.values())
        return {n:(values[n]-lo)/(hi-lo) if hi>lo else 0.5 for n in values}
    frequency={n:sum(counts[w][n]/w for w in (3,6,12,36,72))/5
               for n in range(1,81)}
    cooccurrence={}
    for n in range(1,81):
        companions=[m for m in last if m!=n]
        cooccurrence[n]=sum(pairs[tuple(sorted((n,m)))] for m in companions)/max(1,len(companions)*len(recent))
        # Three-number relationships are measured against pairs from the last draw.
        cooccurrence[n]+=sum(triples[tuple(sorted((n,a,b)))]
            for a,b in combinations(companions,2))/max(1, len(recent)*max(1,len(companions)*(len(companions)-1)//2))
    freq=normalize(frequency)
    relation=normalize(cooccurrence)
    score={n:0.75*base["score"][n]+0.17*freq[n]+0.08*relation[n]
           for n in range(1,81)}
    def choose(penalty=None):
        picked=[];quota=[0]*5
        while len(picked)<10:
            options=[n for n in range(1,81) if n not in picked and quota[loc[n]]<4]
            n=max(options,key=lambda x:(score[x]-0.045*quota[loc[x]]+
                  (penalty(x) if penalty else 0),-x))
            picked.append(n);quota[loc[n]]+=1
        return sorted(picked)
    pink=choose()
    pinkset=set(pink)
    yellow=choose(lambda n:(-0.22 if n in pinkset else 0.0)+
                  (0.015 if n not in last else 0.0))
    base.update(pink=pink,yellow=yellow,score=score,pools=pools,loc=loc,
                quota=[sum(loc[n]==i for n in pink) for i in range(5)],
                c72=counts[72],c12=counts[12],c3=counts[3],
                daily=Counter(n for d in past if d["day"]==past[-1]["day"]
                              for n in d["nums"]),model="V242")
    return base

def backtest(history,window=60):
    tests=[]
    for k in range(max(1,len(history)-window),len(history)):
        pred=forecast(history[:k])
        actual=set(history[k]["nums"])
        tests.append((len(actual.intersection(pred["pink"])),
                      len(actual.intersection(pred["yellow"]))))
    return tests
