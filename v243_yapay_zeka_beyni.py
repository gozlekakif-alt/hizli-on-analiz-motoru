# -*- coding: utf-8 -*-
"""V243 adaptive multi-expert brain. All features are strictly prior-draw only.
Performance is measured by chronological walk-forward testing; no guarantee of advantage.
"""
from collections import Counter
from itertools import combinations
from math import exp
from functools import lru_cache

# Reuse expensive expert evaluations shared by consecutive walk-forward targets.
# The cache is bounded; input history is immutable draw content, not a mutable list.
_EXPERT_CACHE = {}
_EXPERT_CACHE_LIMIT = 96

def _expert_cached(history):
    key=(len(history),tuple((d["no"],d["dt"],tuple(d["nums"])) for d in history[-72:]))
    if key not in _EXPERT_CACHE:
        if len(_EXPERT_CACHE)>=_EXPERT_CACHE_LIMIT:
            _EXPERT_CACHE.pop(next(iter(_EXPERT_CACHE)))
        _EXPERT_CACHE[key]=expert_scores(history)
    return _EXPERT_CACHE[key]
from ogrenen_beyin_v242 import validate

WINDOWS=(3,6,12,36,72)
EXPERTS=("short","hour","three_hour","day","long","pair","triple","gap","frequency_context","position_transition")
def _normalized(values):
    lo=min(values.values());hi=max(values.values())
    return {n:(values[n]-lo)/(hi-lo) if hi>lo else .5 for n in values}

def position_transition_scores(history, window=72):
    """Learn previous-draw -> next-draw exact 5x16 position transitions.
    Each historical target uses pools built from draws BEFORE its hour.
    Forecast location uses only completed history; Laplace smoothing prevents
    rare position coincidences from dominating.
    """
    if not history:
        return {n:.25 for n in range(1,81)}
    from ogrenen_beyin_v242 import frozen_pools
    last=history[-1]
    next_hour=last["dt"][:13] if not last["dt"].endswith(":57") else ""
    target_pools=frozen_pools(history, next_hour or "NEXT_HOUR")
    current_loc={n:(i,j) for i,p in enumerate(target_pools) for j,n in enumerate(p)}
    prev_set=set(last["nums"])
    # Exact position signatures of the previous real 20, expressed in
    # the target's pool coordinates, including transitions across hours.
    prev_positions={current_loc[n] for n in prev_set}
    hit=Counter(); trials=Counter()
    repeat_hits=Counter();repeat_trials=Counter()
    start=max(1,len(history)-window)
    for i in range(start,len(history)):
        before=history[:i]
        actual=history[i]
        pools=frozen_pools(before,actual["dt"])
        loc={n:(pi,pos) for pi,p in enumerate(pools) for pos,n in enumerate(p)}
        prev=set(before[-1]["nums"])
        actual_set=set(actual["nums"])
        prev_signature={loc[n] for n in prev}
        # Exact 5x16 position co-occurrence between consecutive draws.
        for n in range(1,81):
            key=(loc[n],n in prev)
            trials[key]+=1
            hit[key]+=n in actual_set
        # Learn historical conditional transitions from occupied prior
        # positions to target positions, with all 80 candidate outcomes.
        for pos in prev_signature:
            repeat_trials[pos]+=1
            for n in actual_set:
                repeat_hits[(pos,loc[n])]+=1
    scores={}
    for n in range(1,81):
        loc=current_loc[n]
        base=(hit[(loc,n in prev_set)]+5)/(trials[(loc,n in prev_set)]+20)
        conditional=sum((repeat_hits[(p,loc)]+5)/(repeat_trials[p]+20)
                        for p in prev_positions)/max(1,len(prev_positions))
        scores[n]=.65*base+.35*conditional
    return scores

def expert_scores(history):
    if not history: raise ValueError("At least one past draw required")
    for d in history:validate(d)
    last=history[-1]
    nums=range(1,81)
    def freq(draws):
        c=Counter(n for d in draws for n in d["nums"])
        return {n:c[n]/max(1,len(draws)) for n in nums}
    hour=last["dt"][:13]
    same_hour=[d for d in history if d["dt"][:13]==hour]
    today=[d for d in history if d["day"]==last["day"]]
    short=freq(history[-3:])
    hour_score=freq(same_hour[-12:] if same_hour else history[-12:])
    three=freq(history[-36:])
    daily=freq(today)
    long=freq(history[-72:])
    pair=Counter()
    triple=Counter()
    for d in history[-72:]:
        arr=sorted(d["nums"])
        pair.update(combinations(arr,2))
        triple.update(combinations(arr,3))
    prev=set(last["nums"])
    pair_score={n:sum(pair[tuple(sorted((n,m)))] for m in prev if m!=n) for n in nums}
    triple_score={n:sum(triple[tuple(sorted((n,a,b)))] for a,b in combinations(prev-{n},2)) for n in nums}
    gap={}
    for n in nums:
        gap[n]=next((i for i,d in enumerate(reversed(history)) if n in d["nums"]),len(history))
    # Learn which PRE-draw frequency quartiles historically contained the
    # actual 20 numbers. No target result enters its own features.
    # Each quartile has 20 candidates; baseline per-number hit rate is 0.25.
    from ogrenen_beyin_v242 import experience
    quartile_hits=Counter()
    quartile_trials=Counter()
    for i in range(max(1,len(history)-12),len(history)):
        e=experience(history[:i],history[i])
        if e is None:continue
        for row in e["records"]:
            key=(row["G_rank_quartile_before"],row["72C_rank_quartile_before"])
            quartile_trials[key]+=1
            quartile_hits[key]+=int(row["drawn"])
    day_counts=Counter(n for d in today for n in d["nums"])
    last_counts=Counter(n for d in history[-72:] for n in d["nums"])
    day_rank={n:i//20+1 for i,n in enumerate(sorted(nums,key=lambda n:(-day_counts[n],n)))}
    c72_rank={n:i//20+1 for i,n in enumerate(sorted(nums,key=lambda n:(-last_counts[n],n)))}
    context={}
    for n in nums:
        key=(day_rank[n],c72_rank[n])
        context[n]=(quartile_hits[key]+5)/(quartile_trials[key]+20)
    transition=position_transition_scores(history)
    return dict(zip(EXPERTS,[_normalized(x) for x in
        (short,hour_score,three,daily,long,pair_score,triple_score,gap,context,transition)]))

def learn_weights(history,window=24,min_train=24):
    """Online exponential-weights update. Each historical expert is graded only
    after the corresponding actual result becomes known."""
    weights={name:1.0 for name in EXPERTS}
    scores={name:0.0 for name in EXPERTS}
    tested=0
    start=max(min_train,len(history)-window)
    for i in range(start,len(history)):
        e=_expert_cached(history[:i])
        hit=set(history[i]["nums"])
        for name in EXPERTS:
            # Compare mean selected-score against mean of all 80 (zero-sum calibration).
            vals=e[name]
            ranked=sorted(range(1,81),key=lambda n:(-vals[n],n))[:10]
            reward=len(hit.intersection(ranked))/10-.25
            scores[name]+=(reward-scores[name])*.10
        tested+=1
    # Small weights for weak models, never zero. This is descriptive adaptation.
    for name in EXPERTS:weights[name]=exp(max(-3,min(3,6*scores[name])))
    total=sum(weights.values())
    return {k:v/total for k,v in weights.items()},scores,tested

def forecast(history):
    if not history:return None
    features=_expert_cached(history)
    weights,skill,tested=learn_weights(history)
    scores={n:sum(weights[k]*features[k][n] for k in EXPERTS) for n in range(1,81)}
    # Pool positions are computed from prior 72 completed draws.
    # Forecast for the NEXT draw: remain in hour unless the last slot is :57.
    # A :57 draw closes the hour; new pools use all completed 72 draws.
    last_dt=history[-1]["dt"]
    same_hour=not last_dt.endswith(":57")
    hour=last_dt[:13] if same_hour else ""
    first=len(history)
    while first>0 and history[first-1]["dt"][:13]==hour:first-=1
    prior=history[:first]
    freq=Counter(n for d in prior[-72:] for n in d["nums"])
    order=sorted(range(1,81),key=lambda n:(-freq[n],n))
    pools=[order[i:i+16] for i in range(0,80,16)]
    loc={n:i for i,p in enumerate(pools) for n in p}
    def pick(disfavor=frozenset()):
        chosen=[];pool_count=Counter()
        for _ in range(10):
            choices=[n for n in range(1,81) if n not in chosen and pool_count[loc[n]]<4]
            n=max(choices,key=lambda n:(scores[n]-.04*pool_count[loc[n]]-(.18 if n in disfavor else 0),-n))
            chosen.append(n);pool_count[loc[n]]+=1
        return sorted(chosen)
    pink=pick()
    yellow=pick(frozenset(pink))
    return {"pink":pink,"yellow":yellow,"score":scores,"weights":weights,
            "skill":skill,"tested":tested,"pools":pools,"loc":loc,"model":"V243"}

def backtest(history,window=60,min_train=24):
    """Chronological replay. min_train=1 tests every predictable draw from #2.
    Results are retrospective simulations, NEVER pre-registered coupons.
    """
    rows=[]
    for i in range(max(1,min_train,len(history)-window),len(history)):
        pred=forecast(history[:i])
        if pred is None:continue
        actual=set(history[i]["nums"])
        pink_hits=sorted(actual.intersection(pred["pink"]))
        yellow_hits=sorted(actual.intersection(pred["yellow"]))
        rows.append({"target_no":history[i]["no"],"target_dt":history[i]["dt"],
                     "training_draws":i,"model":pred["model"],
                     "pink":pred["pink"],"yellow":pred["yellow"],
                     "actual":sorted(actual),"pink_hit_numbers":pink_hits,
                     "yellow_hit_numbers":yellow_hits,
                     "pink_hits":len(pink_hits),"yellow_hits":len(yellow_hits),
                     "type":"RETROSPECTIVE_WALK_FORWARD"})
    return rows
