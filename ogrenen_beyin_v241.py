# -*- coding: utf-8 -*-
"""V241: walk-forward expert ensemble. Only past draws inform each prediction."""
from collections import Counter
from math import exp

EXPERTS=("72C","12C","3C","Gun","Tekrar","Ters tekrar","Aile","Havuz")
def features(past):
    recent=past[-72:]
    c72=Counter(n for d in recent for n in d["nums"])
    c12=Counter(n for d in past[-12:] for n in d["nums"])
    c3=Counter(n for d in past[-3:] for n in d["nums"])
    day=past[-1]["day"]
    same=[d for d in past if d["day"]==day]
    cd=Counter(n for d in same for n in d["nums"])
    prev=set(past[-1]["nums"])
    order=sorted(range(1,81),key=lambda n:(-c72[n],n))
    pools=[order[i:i+16] for i in range(0,80,16)]
    loc={n:i for i,p in enumerate(pools) for n in p}
    family=Counter(n%10 for d in past[-12:] for n in d["nums"])
    def norm(v,den):return (v+1)/(den+4)
    data={}
    for n in range(1,81):
        data[n]=(
            norm(c72[n],len(recent)),
            norm(c12[n],min(12,len(past))),
            norm(c3[n],min(3,len(past))),
            norm(cd[n],len(same)),
            1.0 if n in prev else 0.0,
            1.0 if n not in prev else 0.0,
            (family[n%10]+1)/(8*min(12,len(past))+10),
            (4-loc[n])/4.0,
        )
    return data,pools,loc,c72,c12,c3,cd

def rank_expert(data,idx):
    return sorted(range(1,81),key=lambda n:(-data[n][idx],n))[:10]

def train(past,window=120):
    # Every expert is scored only on draws it could have predicted.
    scores=[0.0]*len(EXPERTS); weights=0.0
    begin=max(1,len(past)-window)
    for k in range(begin,len(past)):
        data,*_=features(past[:k])
        actual=set(past[k]["nums"])
        w=0.985**(len(past)-1-k)
        for i in range(len(EXPERTS)):
            scores[i]+=w*len(actual.intersection(rank_expert(data,i)))
        weights+=w
    means=[x/weights if weights else 2.5 for x in scores]
    # Shrink limited samples towards chance. Cap strength to avoid overfit.
    strength=min(0.7,weights/(weights+35))
    expert_weights=[exp(max(-1.5,min(1.5,(m-2.5)*strength*1.8))) for m in means]
    return means,expert_weights

def forecast(past,trained=None):
    if not past:return None
    data,pools,loc,c72,c12,c3,cd=features(past)
    means,weights=trained if trained is not None else train(past)
    # Rank-normalise each expert; ensemble learns from genuine past hit rates.
    ranks=[]
    for i in range(len(EXPERTS)):
        ranked=sorted(range(1,81),key=lambda n:(-data[n][i],n))
        ranks.append({n:j for j,n in enumerate(ranked)})
    total=sum(weights)
    score={n:sum(weights[i]*(80-ranks[i][n])/80 for i in range(len(EXPERTS)))/total
           for n in range(1,81)}
    # Avoid filling all picks from a single frequency band: soft pool constraint.
    def choose(adjust=None):
        selected=[];counts=[0]*5
        while len(selected)<10:
            available=[n for n in range(1,81) if n not in selected and counts[loc[n]]<4]
            if not available:break
            def value(n):
                penalty=0.045*counts[loc[n]]
                return score[n]-penalty+(adjust(n) if adjust else 0)
            n=max(available,key=lambda n:(value(n),-n))
            selected.append(n);counts[loc[n]]+=1
        return sorted(selected)
    pink=choose()
    pinkset=set(pink)
    # Complementary strategy, not merely a parity toggle. Limit overlap to 5.
    def yellow_adjust(n):
        return (-0.19 if n in pinkset else 0.0) + (0.015 if n not in past[-1]["nums"] else 0.0)
    yellow=choose(yellow_adjust)
    # Enforce distinctness explicitly if scoring penalties were insufficient.
    if len(set(yellow)&pinkset)>5:
        picked=set(yellow)
        for n in sorted(set(yellow)&pinkset,key=lambda n:score[n]):
            if len(picked&pinkset)<=5:break
            replacements=[x for x in range(1,81) if x not in picked and x not in pinkset
                          and sum(loc[v]==loc[x] for v in picked)<4]
            if replacements:
                picked.remove(n);picked.add(max(replacements,key=lambda x:(score[x],-x)))
        yellow=sorted(picked)
    quotas=[sum(loc[n]==i for n in pink) for i in range(5)]
    return {"pink":pink,"yellow":yellow,"quota":quotas,"pools":pools,"loc":loc,
            "score":score,"means":means,"weights":weights,"c72":c72,"c12":c12,
            "c3":c3,"daily":cd}

def backtest(history,window=60):
    tests=[]
    for k in range(max(1,len(history)-window),len(history)):
        pred=forecast(history[:k])
        if pred is None:continue
        actual=set(history[k]["nums"])
        tests.append((len(set(pred["pink"])&actual),len(set(pred["yellow"])&actual)))
    return tests
