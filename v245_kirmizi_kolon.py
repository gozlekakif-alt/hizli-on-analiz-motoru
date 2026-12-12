# -*- coding: utf-8 -*-
"""V245 red: learns prior real 20-number transitions, not just frequencies.
All training examples use only features available BEFORE their target draw.
"""
from collections import Counter, defaultdict

def red_forecast(history, base, window=144):
    if not history or not base:
        return None
    ordered=sorted(history,key=lambda d:(d["dt"],int(d["no"])))
    stats=defaultdict(lambda:[0,0])
    transitions=defaultdict(Counter)
    start=max(2,len(ordered)-window)
    # Precompute hourly pool layout once per historical hour.
    pool_cache={}
    def locations(i):
        hour=ordered[i]["dt"][:13]
        if hour not in pool_cache:
            cut=i
            while cut>0 and ordered[cut-1]["dt"][:13]==hour:cut-=1
            freq=Counter(n for d in ordered[:cut][-72:] for n in d["nums"])
            ranked=sorted(range(1,81),key=lambda n:(-freq[n],n))
            pool_cache[hour]={n:(j//16+1,j%16+1) for j,n in enumerate(ranked)}
        return pool_cache[hour]
    for i in range(start,len(ordered)):
        loc=locations(i)
        previous=set(ordered[i-1]["nums"])
        prev2=set(ordered[i-2]["nums"])
        hit=set(ordered[i]["nums"])
        prev_pool=Counter(loc[n][0] for n in previous)
        actual_pool=Counter(loc[n][0] for n in hit)
        for p in range(1,6):
            transitions[("pool",p,prev_pool[p])][actual_pool[p]]+=1
        for n in range(1,81):
            pool,pos=loc[n]
            repeat=n in previous
            keys=(("pool",pool),("position",pool,pos),
                  ("repeat",repeat),("pool_repeat",pool,repeat),
                  ("twostep",n in prev2,repeat),
                  ("prev_pool_count",pool,prev_pool[pool]),
                  ("band",(n-1)//10+1),("digit",n%10))
            for key in keys:
                stats[key][0]+=1
                stats[key][1]+=int(n in hit)
    def delta(key):
        count,hits=stats[key]
        return (hits+20)/(count+80)-.25
    pools=base["pools"]
    loc={n:(pi+1,pos+1) for pi,p in enumerate(pools) for pos,n in enumerate(p)}
    prev=set(ordered[-1]["nums"])
    prev2=set(ordered[-2]["nums"]) if len(ordered)>1 else set()
    prev_pool=Counter(loc[n][0] for n in prev)
    # Estimate expected next pool occupancy from observed previous->next
    # transitions. Shrink to neutral expected occupancy 4 per pool.
    pool_targets={}
    for p in range(1,6):
        dist=transitions[("pool",p,prev_pool[p])]
        k=sum(dist.values())
        pool_targets[p]=(4*12+sum(v*c for v,c in dist.items()))/(12+k)
    scores={}
    for n in range(1,81):
        p,pos=loc[n]
        repeat=n in prev
        scores[n]=(.19*delta(("pool",p))+.19*delta(("position",p,pos))
                   +.16*delta(("pool_repeat",p,repeat))
                   +.16*delta(("twostep",n in prev2,repeat))
                   +.12*delta(("prev_pool_count",p,prev_pool[p]))
                   +.08*delta(("repeat",repeat))
                   +.06*delta(("band",(n-1)//10+1))
                   +.04*delta(("digit",n%10)))
    chosen=[];counts=Counter()
    for _ in range(10):
        eligible=[n for n in range(1,81) if n not in chosen and counts[loc[n][0]]<4]
        pick=max(eligible,key=lambda n:(
            scores[n] + .012*(pool_targets[loc[n][0]]-4)
            - .007*counts[loc[n][0]],-n))
        chosen.append(pick)
        counts[loc[pick][0]]+=1
    return {"red":sorted(chosen),"red_training_draws":len(ordered)-start,
            "red_pool_counts":dict(counts),
            "red_pool_transition_targets":{p:round(x,2) for p,x in pool_targets.items()},
            "red_model":"V245_FULL20_TRANSITION_LEARNING"}
