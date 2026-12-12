# -*- coding: utf-8 -*-
"""V245 Red: full-target-20 learning, using all 80 candidates per prior draw.
Retrospective feature statistics only; no target-result leakage.
"""
from collections import Counter, defaultdict

def red_forecast(history, base, window=144):
    if not history or not base:
        return None
    ordered=sorted(history,key=lambda d:(d["dt"],int(d["no"])))
    # Train using only completed draws; each row's features are computed
    # from draws strictly before that row. Count misses as well as hits.
    stats=defaultdict(lambda:[0,0])
    start=max(1,len(ordered)-window)
    for i in range(start,len(ordered)):
        before=ordered[:i]
        target=ordered[i]
        hour=target["dt"][:13]
        cut=i
        while cut>0 and ordered[cut-1]["dt"][:13]==hour:
            cut-=1
        frozen=Counter(n for d in ordered[:cut][-72:] for n in d["nums"])
        ranked=sorted(range(1,81),key=lambda n:(-frozen[n],n))
        loc={n:(j//16+1,j%16+1) for j,n in enumerate(ranked)}
        previous=set(before[-1]["nums"])
        hit=set(target["nums"])
        for n in range(1,81):
            pool,pos=loc[n]
            repeat=n in previous
            keys=(("pool",pool),("position",pool,pos),
                  ("repeat",repeat),("pool_repeat",pool,repeat),
                  ("band",(n-1)//10+1),("digit",n%10))
            for key in keys:
                stats[key][0]+=1
                stats[key][1]+=int(n in hit)
    def delta(key):
        count,hits=stats[key]
        # Strong shrinkage to 20/80=.25 chance baseline.
        return (hits+20)/(count+80)-.25
    pools=base["pools"]
    loc={n:(pi+1,pos+1) for pi,p in enumerate(pools) for pos,n in enumerate(p)}
    prev=set(ordered[-1]["nums"])
    scores={}
    for n in range(1,81):
        p,pos=loc[n]
        repeat=n in prev
        scores[n]=(.27*delta(("pool",p))+.25*delta(("position",p,pos))
                   +.20*delta(("pool_repeat",p,repeat))
                   +.13*delta(("repeat",repeat))
                   +.10*delta(("band",(n-1)//10+1))
                   +.05*delta(("digit",n%10)))
    # No forced difference from other colours: independent red evidence.
    chosen=[];counts=Counter()
    for _ in range(10):
        eligible=[n for n in range(1,81) if n not in chosen and counts[loc[n][0]]<4]
        pick=max(eligible,key=lambda n:(scores[n]-.006*counts[loc[n][0]],-n))
        chosen.append(pick)
        counts[loc[pick][0]]+=1
    return {"red":sorted(chosen),"red_training_draws":len(ordered)-start,
            "red_pool_counts":dict(counts),"red_model":"V245_FULL_20_OUTCOMES"}
