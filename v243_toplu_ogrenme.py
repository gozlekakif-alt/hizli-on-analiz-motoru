# -*- coding: utf-8 -*-
"""Chronological retrospective batch test and blue-feature evidence.
Never label reconstructed predictions as pre-draw registered tickets.
"""
import base64
import json
from collections import Counter
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import streamlit as st
from ogrenen_beyin_v242 import frozen_pools
from v243_yapay_zeka_beyni import forecast

PATH="v243_toplu_test_hafizasi.json"
REPO="gozlekakif-alt/hizli-on-analiz-motoru"

def _api(payload=None):
    token=st.secrets.get("GITHUB_TOKEN","")
    if not token:
        raise RuntimeError("GITHUB_TOKEN bulunamadı.")
    req=Request(f"https://api.github.com/repos/{REPO}/contents/{PATH}",
        headers={"Authorization":f"Bearer {token}","Accept":"application/vnd.github+json",
                 "Content-Type":"application/json","User-Agent":"hizli-on-batch"},
        data=json.dumps(payload).encode("utf-8") if payload is not None else None,
        method="PUT" if payload is not None else "GET")
    try:
        with urlopen(req,timeout=30) as resp:
            return json.load(resp)
    except HTTPError as exc:
        if exc.code==404 and payload is None:
            return None
        raise

def _read():
    r=_api()
    if r is None:
        return {},None
    return json.loads(base64.b64decode(r["content"]).decode("utf-8")),r["sha"]

def _features(before, actual, pred):
    pools=frozen_pools(before,actual["dt"])
    loc={n:(pi+1,pos+1) for pi,p in enumerate(pools) for pos,n in enumerate(p)}
    counts72=Counter(n for d in before[-72:] for n in d["nums"])
    counts12=Counter(n for d in before[-12:] for n in d["nums"])
    previous=set(before[-1]["nums"])
    hit=set(actual["nums"])
    result=[]
    for colour in ("pink","yellow"):
        for n in pred[colour]:
            pool,pos=loc[n]
            result.append({"colour":colour,"number":n,"hit":n in hit,
                "pool":pool,"position":pos,"frequency72":counts72[n],
                "frequency12":counts12[n],"previous_draw":n in previous,
                "last_digit":n%10,"band":(n-1)//10+1,
                "expert_score":round(float(pred["score"][n]),6)})
    return result

def test_batch(history,target_numbers,progress=None):
    ordered=sorted(history,key=lambda d:(d["dt"],int(d["no"])))
    target=set(map(int,target_numbers))
    selected=[i for i,d in enumerate(ordered) if int(d["no"]) in target]
    if len(selected)!=len(target):
        raise ValueError("Bazı hedef çekilişler arşivde bulunamadı.")
    saved,_=_read()
    results=[]
    for step,i in enumerate(selected):
        d=ordered[i]
        key=str(d["no"])
        if key in saved:
            results.append(saved[key])
        elif i>0:
            before=ordered[:i]
            pred=forecast(before)
            actual=set(d["nums"])
            pink=sorted(pred["pink"])
            yellow=sorted(pred["yellow"])
            features=_features(before,d,pred)
            record={"target_no":d["no"],"target_dt":d["dt"],"source_no":before[-1]["no"],
                "type":"RETROSPECTIVE_WALK_FORWARD","training_draws":len(before),
                "pink":pink,"yellow":yellow,
                "pink_hits":len(actual.intersection(pink)),
                "yellow_hits":len(actual.intersection(yellow)),
                "pink_hit_numbers":sorted(actual.intersection(pink)),
                "yellow_hit_numbers":sorted(actual.intersection(yellow)),
                "features":features,
                "model_weights":{k:round(float(v),6) for k,v in pred["weights"].items()}}
            results.append(record)
            saved[key]=record
            # Persist each completed target so an interrupted 12-draw job can resume.
            for attempt in range(5):
                latest,sha=_read()
                if key in latest:
                    saved[key]=latest[key]
                    break
                latest[key]=record
                payload={"message":f"V243 kronolojik toplu test {key}",
                    "content":base64.b64encode(json.dumps(latest,ensure_ascii=False,separators=(",",":")).encode("utf-8")).decode("ascii"),
                    "branch":"main"}
                if sha:
                    payload["sha"]=sha
                try:
                    _api(payload)
                    break
                except HTTPError as exc:
                    if exc.code not in (409,422) or attempt==4:
                        raise
        if progress:
            progress((step+1)/len(selected))
    return results

def blue_evidence(results):
    # Count failures too: do not train solely on lucky hits.
    groups={}
    for r in results:
        for f in r.get("features",[]):
            key=(f["pool"],f["position"],f["previous_draw"])
            group=groups.setdefault(key,{"tested":0,"hits":0})
            group["tested"]+=1
            group["hits"]+=int(f["hit"])
    return [{"pool":k[0],"position":k[1],"previous_draw":k[2],
             "tested":v["tested"],"hits":v["hits"],
             "rate":round(v["hits"]/v["tested"],3)}
            for k,v in sorted(groups.items())]
