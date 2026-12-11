import base64
import json
from datetime import datetime
from urllib.request import Request, urlopen

import streamlit as st
from v11_arastirma import read_draws

REPO = "gozlekakif-alt/hizli-on-analiz-motoru"
PATH = "veri_yeni.txt"

def request_github(method="GET", payload=None):
    token = st.secrets.get("GITHUB_TOKEN", "")
    if not token:
        raise RuntimeError("GITHUB_TOKEN Streamlit Secrets bölümünde tanımlı değil.")
    url = f"https://api.github.com/repos/{REPO}/contents/{PATH}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "hizli-on-streamlit",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if payload is not None:
        headers["Content-Type"] = "application/json"
    req = Request(url, data=json.dumps(payload).encode("utf-8") if payload is not None else None,
                  headers=headers, method=method)
    with urlopen(req, timeout=20) as response:
        return json.load(response)

def read_remote():
    result = request_github()
    return base64.b64decode(result["content"]).decode("utf-8-sig"), result["sha"]

def save_draws(new_lines):
    old_text, sha = read_remote()
    old_draws, bad = read_draws(old_text)
    if bad:
        raise ValueError("GitHub veri.txt geçersiz kayıtlar içeriyor.")
    merged = {
        str(d["no"]): str(d["no"]) + ";" +
        datetime.fromisoformat(d["dt"]).strftime("%d.%m.%Y %H:%M") + ";" +
        ",".join(map(str, d["nums"]))
        for d in old_draws
    }
    merged.update(new_lines)
    new_text = "\n".join(merged.values()) + "\n"
    valid, bad = read_draws(new_text)
    if bad or len(valid) != len(merged):
        raise ValueError("Çekiliş numarası, tarih/saat veya sayı çakışması var.")
    request_github("PUT", {
        "message": f"Yeni çekilişler: {len(new_lines)} kayıt",
        "content": base64.b64encode(new_text.encode("utf-8")).decode("ascii"),
        "sha": sha,
        "branch": "main",
    })
    return new_text
