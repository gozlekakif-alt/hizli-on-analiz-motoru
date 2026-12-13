# -*- coding: utf-8 -*-
"""V258: idempotent hourly first-six to last-six experience, chronological tests."""
import base64
import json
from collections import Counter
from datetime import datetime
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import streamlit as st
from ogrenen_beyin_v242 import frozen_pools

REPO="gozlekakif-alt/hizli-on-analiz-motoru"
ROOT="v258_saatlik_ogrenme"

def _api(path,payload=None):
    token=st.secrets.get("GITHUB_TOKEN","")
    if not token:raise RuntimeError("GITHUB_TOKEN eksik")
    req=Request(f"https://api.github.com/repos/{REPO}/contents/{path}",
        headers={"Authorization":f"Bearer {token}","Accept":"application/vnd.github+json",
                 "Content-Type":"application/json","User-Agent":"hizli-on-v258"},
        data=json.dumps(payload).encode() if payload is not None else None,
        method="PUT" if payload is not None else "GET")
    try:
        with urlopen(req,timeout=30) as r:return json.load(r)
    except HTTPError as e:
        if e.code==404 and payload is None:return None
        raise

def _read(path):
    r=_api(path)
    return json.loads(base64.b64decode(r["content"]).decode("utf-8")) if r else None

def _save_once(path,record):
    body=json.dumps(record,ensure_ascii=False,sort_keys=True,separators=(",",":"))
    payload={"message":f"V258 saatlik tecrube {record['draw_no']}",
             "content":base64.b64encode(body.encode()).decode(),"branch":"main"}
    for attempt in range(5):
        old=_read(path)
        if old is not None:
            if old["actual"]!=record["actual"] or old["draw_dt"]!=record["draw_dt"]:
                raise ValueError(f"{record['draw_no']} için farklı sonuç kaydı var")
            return False
        try:
            _api(path,payload)
            return True
        except HTTPError as exc:
            if exc.code not in (409,422) or attempt==4:raise
    return False

def build_records(history,targets):
    ordered=sorted(history,key=lambda d:(d["dt"],int(d["no"])))
    index={int(d["no"]):i for i,d in enumerate(ordered)}
    result=[]
    for target in sorted(set(map(int,targets)),key=lambda n:index.get(n,10**10)):
        if target not in index:raise ValueError(f"{target} arşivde yok")
        i=index[target];d=ordered[i];dt=datetime.fromisoformat(d["dt"])
        if dt.minute not in (32,37,42,47,52,57):continue
        h=dt.strftime("%Y-%m-%d %H")
        past=ordered[:i]
        hourly={}
        for p in past:
            t=datetime.fromisoformat(p["dt"])
            if t.strftime("%Y-%m-%d %H")==h:hourly[t.minute]=set(p["nums"])
        first=(2,7,12,17,22,27)
        if any(m not in hourly for m in first):continue
        if len(past)<72:continue
        pools=frozen_pools(past,dt.strftime("%Y-%m-%d %H:02"))
        loc={n:(j+1,k+1) for j,pool in enumerate(pools) for k,n in enumerate(pool)}
        actual=set(d["nums"])
        rows=[]
        for n in range(1,81):
            first_slots=[m for m in first if n in hourly[m]]
            later_slots=[m for m in (32,37,42,47,52,57) if m in hourly and n in hourly[m]]
            rows.append({"n":n,"first3":sum(m in first_slots for m in first[:3]),
                         "second3":sum(m in first_slots for m in first[3:]),
                         "first6":len(first_slots),"first_slots":first_slots,
                         "later_prior_slots":later_slots,
                         "pool":loc[n][0],"cell":loc[n][1],"hit":int(n in actual),
                         "first_arrival_in_second_half":bool(n in actual and not later_slots)})
        result.append({"schema":"v258-hourly-1","type":"RETROSPECTIVE_HOURLY_OBSERVATION",
                       "draw_no":int(d["no"]),"draw_dt":d["dt"],"hour":h,
                       "target_minute":dt.minute,"first_six_complete":True,
                       "actual":sorted(actual),"numbers":rows,
                       "pool_source":"72 actual draws before target, frozen hourly via frozen_pools"})
    return result

def save_hourly(history,targets):
    records=build_records(history,targets)
    created=[];existing=[]
    for record in records:
        day=record["draw_dt"][:10]
        path=f"{ROOT}/{day}/{record['draw_no']}.json"
        (created if _save_once(path,record) else existing).append(record["draw_no"])
    return {"created":created,"existing":existing,"eligible":len(records)}
