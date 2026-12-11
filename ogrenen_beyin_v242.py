# -*- coding: utf-8 -*-
"""V242: chronological experience memory from actual 20-number draws.
No prediction is evaluated on information from its target draw.
"""
from collections import Counter
from itertools import combinations

WINDOWS = (3, 6, 12, 36, 72)

def validate(draw):
    nums = draw["nums"]
    if len(nums) != 20 or len(set(nums)) != 20 or any(not isinstance(n, int) or not 1 <= n <= 80 for n in nums):
        raise ValueError("Each draw must contain 20 unique integers in 1..80")

def frozen_pools(history, target_dt=None):
    """Pools are rebuilt on the first draw of each hour from PRE-hour 72 draws.
    For a future hour, all completed history is available.
    """
    if not history:
        return [list(range(i+1,i+17)) for i in range(0,80,16)]
    hour=(target_dt or history[-1]["dt"])[:13]
    start=len(history)
    while start>0 and history[start-1]["dt"][:13]==hour:
        start-=1
    base=history[:start][-72:]
    freq=Counter(n for d in base for n in d["nums"])
    ordered=sorted(range(1,81),key=lambda n:(-freq[n],n))
    return [ordered[i:i+16] for i in range(0,80,16)]

def snapshot(history):
    """Only prior observations enter features for the next target."""
    if not history:
        return None
    for d in history:
        validate(d)
    last = history[-1]
    pools = frozen_pools(history)
    loc = {n: (i + 1, j + 1) for i, p in enumerate(pools) for j, n in enumerate(p)}
    daily = [d for d in history if d["day"] == last["day"]]
    counts = {w: Counter(n for d in history[-w:] for n in d["nums"]) for w in WINDOWS}
    counts["day"] = Counter(n for d in daily for n in d["nums"])
    seen = set(last["nums"])
    gaps = {}
    for n in range(1, 81):
        gaps[n] = next((k for k, d in enumerate(reversed(history)) if n in d["nums"]), len(history))
    return {"pools": pools, "loc": loc, "counts": counts, "gaps": gaps,
            "last": seen, "source_no": last["no"]}

def experience(before, actual):
    """Immutable per-draw experience; preserves all 80 outcomes and relationships."""
    validate(actual)
    pre = snapshot(before)
    if pre is None:
        return None
    hit = set(actual["nums"])
    target_hour = actual["dt"][:13]
    first_in_hour = next((i for i, d in enumerate(before)
                          if d["dt"][:13] == target_hour), len(before))
    baseline = before[:first_in_hour][-72:]
    freq = Counter(n for d in baseline for n in d["nums"])
    ordered = sorted(range(1,81), key=lambda n:(-freq[n],n))
    pools = [ordered[k:k+16] for k in range(0,80,16)]
    pre["pools"] = pools
    pre["loc"] = {n:(i+1,j+1) for i,p in enumerate(pools) for j,n in enumerate(p)}
    pre["counts"]["day"] = Counter(n for d in before if d["day"] == actual["day"]
                                    for n in d["nums"])
    pool_counts = [sum(n in hit for n in p) for p in pre["pools"]]
    # Target identity: pool, numerical bands and each drawn number's pre-result state.
    bands=[list(range(k,k+10)) for k in range(1,81,10)]
    band_counts=[len(hit.intersection(b)) for b in bands]
    prev=set(before[-1]["nums"])
    prev_pool_counts=[len(prev.intersection(p)) for p in pools]
    prev_band_counts=[len(prev.intersection(b)) for b in bands]
    transitions={
        "from_no":before[-1]["no"],"to_no":actual["no"],
        "retained":sorted(hit & prev),
        "departed":sorted(prev-hit),
        "arrived":sorted(hit-prev),
        "retained_count":len(hit & prev),
        "pool_before":prev_pool_counts,
        "pool_after":[len(hit.intersection(p)) for p in pools],
        "pool_delta":[len(hit.intersection(p))-len(prev.intersection(p)) for p in pools],
        "band_before":prev_band_counts,
        "band_after":band_counts,
        "band_delta":[len(hit.intersection(b))-len(prev.intersection(b)) for b in bands],
        "pool_band_matrix":[[len(hit.intersection(set(p)).intersection(b)) for b in bands] for p in pools],
        "same_frozen_pool_basis":before[-1]["dt"][:13]==actual["dt"][:13],
    }
    identity={
        "band_counts":band_counts,
        "odd_count":sum(n%2==1 for n in hit),
        "even_count":sum(n%2==0 for n in hit),
        "lower_half_count":sum(n<=40 for n in hit),
        "upper_half_count":sum(n>40 for n in hit),
        "last_digit_counts":[sum(n%10==d for n in hit) for d in range(10)],
    }
    # Exact 5x16 position signatures, not merely pool totals.
    # Pool locations for the target are fixed before its result is observed.
    def signature(numbers, locations):
        return [[{"number":n,"position":j} for j,n in enumerate(p,1)
                 if n in numbers] for p in locations]
    position_signature=signature(hit,pools)
    previous_signature=signature(prev,pools)
    position_pairs=[
        {"a_pool":pre["loc"][a][0],"a_position":pre["loc"][a][1],
         "b_pool":pre["loc"][b][0],"b_position":pre["loc"][b][1],
         "a":a,"b":b}
        for a,b in combinations(sorted(hit),2)]
    # For each of 80 candidates, retain an exact observed trajectory across
    # available history, with the pool location that applied at that draw.
    # Historical observations are never treated as forecasts.
    trajectory={n:[] for n in range(1,81)}
    recent=before[-72:]
    offset=len(before)-len(recent)
    # Compute each historical pool layout once, then record all 80 numbers.
    for j,d in enumerate(recent):
        old_pools=frozen_pools(before[:offset+j],d["dt"])
        old_loc={x:(pi+1,pos+1) for pi,p in enumerate(old_pools)
                 for pos,x in enumerate(p)}
        drawn=set(d["nums"])
        for n in range(1,81):
            loc=old_loc.get(n)
            trajectory[n].append({"no":d["no"],"drawn":n in drawn,
                                  "pool":loc[0] if loc else None,
                                  "position":loc[1] if loc else None})
    # Exact transitions for the current frozen 5x16 coordinate system.
    position_transition={
        "previous":previous_signature,
        "current":position_signature,
        "retained_positions":[{"pool":pre["loc"][n][0],
                               "position":pre["loc"][n][1],"number":n}
                              for n in sorted(hit & prev)],
        "arrived_positions":[{"pool":pre["loc"][n][0],
                              "position":pre["loc"][n][1],"number":n}
                             for n in sorted(hit-prev)],
        "departed_positions":[{"pool":pre["loc"][n][0],
                               "position":pre["loc"][n][1],"number":n}
                              for n in sorted(prev-hit)],
    }
    pair_counts = Counter(tuple(sorted(p)) for p in combinations(hit, 2))
    triple_counts = Counter(tuple(sorted(p)) for p in combinations(hit, 3))
    records = []
    for n in range(1, 81):
        records.append({"number": n, "drawn": n in hit,
                        "pool": pre["loc"][n][0], "position": pre["loc"][n][1],
                        "band": (n-1)//10+1, "last_digit":n%10,
                        "in_previous":n in prev,
                        "recent_72_life":trajectory[n],
                        "G_before": pre["counts"]["day"][n],
                        "72C_before": pre["counts"][72][n],
                        "gap_before": pre["gaps"][n]})
    # Distribution of ACTUAL outcomes by pre-draw frequency ranks, not post-draw counters.
    # Quartiles are based on all 80 candidates and ties broken by number.
    g_order=sorted(range(1,81),key=lambda n:(-pre["counts"]["day"][n],n))
    c72_order=sorted(range(1,81),key=lambda n:(-pre["counts"][72][n],n))
    g_rank={n:i//20+1 for i,n in enumerate(g_order)}
    c72_rank={n:i//20+1 for i,n in enumerate(c72_order)}
    frequency_profile={
        "day_quartiles":[sum(n in hit and g_rank[n]==q for n in range(1,81)) for q in range(1,5)],
        "72_quartiles":[sum(n in hit and c72_rank[n]==q for n in range(1,81)) for q in range(1,5)],
        "day_mean_before":round(sum(pre["counts"]["day"][n] for n in hit)/20,4),
        "72_mean_before":round(sum(pre["counts"][72][n] for n in hit)/20,4),
    }
    for row in records:
        n=row["number"]
        row["G_rank_quartile_before"]=g_rank[n]
        row["72C_rank_quartile_before"]=c72_rank[n]
    return {"source_no": pre["source_no"], "target_no": actual["no"],
            "target_dt": actual["dt"], "numbers": sorted(hit),
            "frequency_profile":frequency_profile,
            "identity":identity,"transition":transitions,
            "position_signature":position_signature,
            "position_pairs":position_pairs,
            "position_transition":position_transition,
            "pool_counts": pool_counts, "overlap_previous": len(hit & pre["last"]),
            "pairs": [list(k) for k in pair_counts],
            "triples": [list(k) for k in triple_counts],
            "records": records}

def replay(draws):
    """Chronological replay, never using future results for a prior snapshot."""
    ordered = sorted(draws, key=lambda d: (d["dt"], d["no"]))
    if len({d["no"] for d in ordered}) != len(ordered):
        raise ValueError("Duplicate draw number")
    for d in ordered:
        validate(d)
    return [experience(ordered[:i], ordered[i]) for i in range(1, len(ordered))]

def learned_summary(draws):
    """Experience-derived statistics for downstream coupon generators."""
    memories = replay(draws)
    pair = Counter()
    triple = Counter()
    by_pool = Counter()
    by_hour = {}
    for e in memories:
        pair.update(tuple(x) for x in e["pairs"])
        triple.update(tuple(x) for x in e["triples"])
        by_pool.update({i+1: e["pool_counts"][i] for i in range(5)})
        hour = e["target_dt"][:13]
        by_hour.setdefault(hour, []).append(e["pool_counts"])
    return {"experiences": len(memories), "pairs": pair,
            "triples": triple, "pool_totals": by_pool,
            "hour_profiles": by_hour, "latest": snapshot(draws)}
