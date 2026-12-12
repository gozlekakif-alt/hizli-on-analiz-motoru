# -*- coding: utf-8 -*-
"""V246 MEGA: target-20 anatomy, co-occurrence and consecutive-draw relationships.
Uses only completed real draws. Observed association is not proof of predictability.
"""
from collections import Counter, defaultdict
from itertools import combinations

def mega_forecast(history, base, window=None):
    if len(history)<3 or not base:
        return None
    draws=sorted(history,key=lambda d:(d["dt"],int(d["no"])))
    start=2 if window is None else max(2,len(draws)-window)
    # Each historical target contributes all 20 real hits, 190 pairs and
    # 1140 triples. Cross-draw features describe prior->next behaviour.
    single=Counter()
    pairs=Counter()
    triples=Counter()
    family_next=defaultdict(Counter)
    pool_next=defaultdict(Counter)
    repeat_next=Counter()
    observed_consecutive_max=0
    seen_count=0
    for i in range(start,len(draws)):
        actual=sorted(set(draws[i]["nums"]))
        prev=set(draws[i-1]["nums"])
        previous_family=Counter(n%10 for n in prev)
        target_family=Counter(n%10 for n in actual)
        for digit in range(10):
            family_next[(digit,previous_family[digit])][target_family[digit]]+=1
        # Use target-hour frozen pools derived strictly from earlier draws.
        hour=draws[i]["dt"][:13]
        cut=i
        while cut>0 and draws[cut-1]["dt"][:13]==hour:cut-=1
        freq=Counter(n for d in draws[:cut][-72:] for n in d["nums"])
        ranked=sorted(range(1,81),key=lambda n:(-freq[n],n))
        pool={n:j//16+1 for j,n in enumerate(ranked)}
        prev_pool=Counter(pool[n] for n in prev)
        target_pool=Counter(pool[n] for n in actual)
        for p in range(1,6):
            pool_next[(p,prev_pool[p])][target_pool[p]]+=1
        shared=len(prev.intersection(actual))
        repeat_next[shared]+=1
        observed_consecutive_max=max(observed_consecutive_max,shared)
        single.update(actual)
        pairs.update(combinations(actual,2))
        triples.update(combinations(actual,3))
        seen_count+=1
    latest=set(draws[-1]["nums"])
    prev_family=Counter(n%10 for n in latest)
    loc={n:p+1 for p,group in enumerate(base["pools"]) for n in group}
    prev_pool=Counter(loc[n] for n in latest)
    def expected(dist,neutral):
        total=sum(dist.values())
        return (12*neutral+sum(k*v for k,v in dist.items()))/(12+total)
    family_targets={d:expected(family_next[(d,prev_family[d])],2) for d in range(10)}
    pool_targets={p:expected(pool_next[(p,prev_pool[p])],4) for p in range(1,6)}
    expected_repeats=expected(repeat_next,5)
    # Relationship scores are shrunk toward independence to avoid overfitting
    # the many rare exact pairs and triples.
    def pair_edge(a,b):
        key=tuple(sorted((a,b)))
        obs=pairs[key]
        neutral=single[a]*single[b]/max(1,seen_count)
        return (obs-neutral)/(seen_count+40)
    def triple_edge(a,b,c):
        key=tuple(sorted((a,b,c)))
        obs=triples[key]
        neutral=single[a]*single[b]*single[c]/max(1,seen_count**2)
        return (obs-neutral)/(seen_count+80)
    chosen=[]
    pool_counts=Counter()
    digit_counts=Counter()
    repeat_count=0
    # Greedy assembly of a coherent 10-number combination, rather than
    # ranking 10 individual frequencies independently.
    for _ in range(10):
        best=None
        for n in range(1,81):
            if n in chosen:continue
            p=loc[n];d=n%10
            # Learned 20-number composition scaled to a 10-number coupon.
            p_target=pool_targets[p]/2
            d_target=family_targets[d]/2
            anatomy=(.026*(p_target-pool_counts[p])
                     +.024*(d_target-digit_counts[d]))
            # Repeat target is also scaled to the 10-number selection.
            repeat_penalty=-.014*max(0,repeat_count+int(n in latest)-expected_repeats/2)
            # A number's relationship to already chosen numbers.
            relation=sum(pair_edge(n,m) for m in chosen)/max(1,len(chosen))
            triple_relation=(sum(triple_edge(n,a,b) for a,b in combinations(chosen,2))
                             /max(1,len(chosen)*(len(chosen)-1)//2))
            # Pair/triple compatibility dominates; mild individual stabiliser.
            frequency=(single[n]/max(1,seen_count)-.25)
            score=1.5*relation+1.0*triple_relation+.025*frequency+anatomy+repeat_penalty
            candidate=(score,-n)
            if best is None or candidate>best[0]:best=(candidate,n)
        n=best[1]
        chosen.append(n)
        pool_counts[loc[n]]+=1
        digit_counts[n%10]+=1
        repeat_count+=int(n in latest)
    return {"mega":sorted(chosen),"mega_training_draws":seen_count,
            "mega_pool_counts":dict(pool_counts),
            "mega_family_counts":dict(digit_counts),
            "mega_expected_repeat_20":round(expected_repeats,2),
            "mega_observed_consecutive_max":observed_consecutive_max,
            "mega_model":"V246_TARGET20_ANATOMY"}
