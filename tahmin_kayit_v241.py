# -*- coding: utf-8 -*-
"""Persistent pre-draw forecast journal. Never retroactively invent predictions."""
import base64
import json
from datetime import datetime, timezone
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import streamlit as st

REPO="gozlekakif-alt/hizli-on-analiz-motoru"
PATH="tahmin_gunlugu_v241.json"

def _github(method="GET", payload=None):
    token=st.secrets.get("GITHUB_TOKEN","")
    if not token:raise RuntimeError("GITHUB_TOKEN bulunamadı.")
    url=f"https://api.github.com/repos/{REPO}/contents/{PATH}"
    headers={"Authorization":f"Bearer {token}","Accept":"application/vnd.github+json",
             "User-Agent":"hizli-on-v241","X-GitHub-Api-Version":"2022-11-28"}
    data=json.dumps(payload,ensure_ascii=False).encode("utf-8") if payload is not None else None
    req=Request(url,data=data,headers=headers,method=method)
    try:
        with urlopen(req,timeout=20) as response:return json.load(response)
    except HTTPError as exc:
        if method=="GET" and exc.code==404:return None
        raise

def read_journal():
    r=_github()
    if r is None:return [],None
    data=json.loads(base64.b64decode(r["content"]).decode("utf-8"))
    if not isinstance(data,list):raise ValueError("Tahmin günlüğü liste değil.")
    return data,r["sha"]

def _sync_journal_once(history,prediction):
    """Resolve only predictions actually stored before results; persist one next prediction."""
    if not history:return []
    journal,sha=read_journal()
    actual={int(d["no"]):d for d in history}
    changed=False
    for entry in journal:
        if entry.get("status")!="pending":continue
        target=int(entry["target_no"])
        if target in actual:
            hit=set(actual[target]["nums"])
            entry["pink_hits"]=len(hit.intersection(entry["pink"]))
            entry["yellow_hits"]=len(hit.intersection(entry["yellow"]))
            if entry.get("mega"):
                entry["mega_hits"]=len(hit.intersection(entry["mega"]))
                entry["mega_hit_numbers"]=sorted(hit.intersection(entry["mega"]))
            if entry.get("red"):
                entry["red_hits"]=len(hit.intersection(entry["red"]))
                entry["red_hit_numbers"]=sorted(hit.intersection(entry["red"]))
            if entry.get("blue"):
                entry["blue_hits"]=len(hit.intersection(entry["blue"]))
                entry["blue_hit_numbers"]=sorted(hit.intersection(entry["blue"]))
            entry["pink_hit_numbers"]=sorted(hit.intersection(entry["pink"]))
            entry["yellow_hit_numbers"]=sorted(hit.intersection(entry["yellow"]))
            entry["status"]="scored"
            entry["result_dt"]=actual[target]["dt"]
            changed=True
        elif max(actual)>target:
            entry["status"]="missing_result"
            changed=True
    latest=history[-1]
    target=int(latest["no"])+1
    if not any(int(x["target_no"])==target for x in journal):
        journal.append({"model":prediction.get("model","V241"),"source_no":int(latest["no"]),
                        "source_dt":latest["dt"],"target_no":target,
                        "created_utc":datetime.now(timezone.utc).isoformat(),
                        "pink":prediction["pink"],"yellow":prediction["yellow"],
                        "blue":prediction.get("blue",[]),
                        "red":prediction.get("red",[]),
                        "mega":prediction.get("mega",[]),
                        "mega_training_draws":int(prediction.get("mega_training_draws",0)),
                        "red_training_draws":int(prediction.get("red_training_draws",0)),
                        "blue_training_tests":int(prediction.get("blue_training_tests",0)),
                        "model_weights":{k:round(float(v),8) for k,v in prediction.get("weights",{}).items()} if isinstance(prediction.get("weights"),dict) else {},
                        "model_skill":{k:round(float(v),8) for k,v in prediction.get("skill",{}).items()} if isinstance(prediction.get("skill"),dict) else {},
                        "training_targets":int(prediction.get("tested",0)),
                        "status":"pending"})
        changed=True
    if changed:
        encoded=base64.b64encode(json.dumps(journal,ensure_ascii=False,indent=2).encode("utf-8")).decode("ascii")
        payload={"message":f"V241 gerçek tahmin günlüğü: hedef {target}",
                 "content":encoded,"branch":"main"}
        if sha:payload["sha"]=sha
        _github("PUT",payload)
    return journal

def sync_journal(history,prediction):
    """Retry optimistic GitHub updates on concurrent writers.

    Re-read the latest journal and reconcile pending results on every retry.
    Never overwrite a journal with a stale SHA or invent a historical forecast.
    """
    for attempt in range(4):
        try:
            return _sync_journal_once(history,prediction)
        except HTTPError as exc:
            if exc.code not in (409,422) or attempt==3:
                raise
            # Another writer updated the file. Next attempt reloads its
            # latest SHA and entries, then applies only missing changes.
    raise RuntimeError("Tahmin günlüğü çakışması çözülemedi.")
