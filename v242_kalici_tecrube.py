# -*- coding: utf-8 -*-
"""V242 immutable draw-by-draw experience archive in GitHub.
One JSON document per real draw, never retroactively treated as a prediction.
"""
import base64
import json
from urllib.request import Request, urlopen
from urllib.error import HTTPError
import streamlit as st
from ogrenen_beyin_v242 import experience, validate

REPO="gozlekakif-alt/hizli-on-analiz-motoru"
ROOT="v243_tecrube"
def _api(path, payload=None):
    token=st.secrets.get("GITHUB_TOKEN","")
    if not token:
        raise RuntimeError("GITHUB_TOKEN bulunamadı; tecrübe kaydı yapılamadı.")
    url=f"https://api.github.com/repos/{REPO}/contents/{path}"
    headers={"Authorization":f"Bearer {token}","Accept":"application/vnd.github+json",
             "User-Agent":"hizli-on-v242","X-GitHub-Api-Version":"2022-11-28"}
    data=json.dumps(payload,ensure_ascii=False).encode("utf-8") if payload else None
    req=Request(url,headers=headers,data=data,method="PUT" if payload else "GET")
    try:
        with urlopen(req,timeout=30) as resp:
            return json.load(resp)
    except HTTPError as exc:
        if exc.code==404 and payload is None:
            return None
        raise

def save_experiences(draws, target_numbers):
    """Write each selected draw's 80 outcomes and 190/1140 relations.
    Missing historical context is never fabricated; retry is idempotent.
    """
    ordered=sorted(draws,key=lambda d:(d["dt"],int(d["no"])))
    ids=[int(d["no"]) for d in ordered]
    if len(ids)!=len(set(ids)):
        raise ValueError("Tekrarlanan çekiliş numarası.")
    for d in ordered:
        validate(d)
    targets=set(map(int,target_numbers))
    present=set(ids)
    missing=targets-present
    if missing:
        raise ValueError(f"Arşivde olmayan hedef çekiliş: {sorted(missing)}")
    created=[];existing=[]
    for i,d in enumerate(ordered):
        no=int(d["no"])
        if no not in targets:
            continue
        if i==0:
            raise ValueError(f"{no} için önceki çekiliş yok; tecrübe hesaplanamaz.")
        path=f"{ROOT}/{d['day']}/{no}.json"
        e=experience(ordered[:i],d)
        # Include source data, explicit analysis version, all 80 candidate records.
        e["schema"]="v243-experience-2"
        e["draw_no"]=no
        e["draw_dt"]=d["dt"]
        e["observed_numbers"]=sorted(d["nums"])
        content=json.dumps(e,ensure_ascii=False,sort_keys=True,separators=(",",":"))
        old=_api(path)
        if old is not None:
            previous=json.loads(base64.b64decode(old["content"]).decode("utf-8"))
            if previous!=e:
                raise ValueError(f"{no}: Kalıcı tecrübe mevcut fakat farklı; üzerine yazılmadı.")
            existing.append(no)
            continue
        payload={"message":f"V243 frekans ve ilişki tecrübesi {no}",
                 "content":base64.b64encode(content.encode("utf-8")).decode("ascii"),
                 "branch":"main"}
        for attempt in range(5):
            try:
                _api(path,payload)
                created.append(no)
                break
            except HTTPError as exc:
                if exc.code not in (409,422) or attempt==4:
                    raise
                # Re-check the exact draw file after another GitHub writer
                # changes the branch. Never overwrite a different memory.
                current=_api(path)
                if current is not None:
                    stored=json.loads(base64.b64decode(current["content"]).decode("utf-8"))
                    if stored!=e:
                        raise ValueError(f"{no}: Çakışan farklı tecrübe kaydı; üzerine yazılmadı.")
                    existing.append(no)
                    break
    return {"created":created,"existing":existing}
