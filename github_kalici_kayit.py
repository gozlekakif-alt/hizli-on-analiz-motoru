import base64
import json
from datetime import datetime
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import streamlit as st
from v11_arastirma import read_draws

from v243_test_config import TEST_BRANCH

REPO = "gozlekakif-alt/hizli-on-analiz-motoru"
PATH = "veri_yeni.txt"

def request_github(method="GET", payload=None, *, read_ref=TEST_BRANCH):
    token = st.secrets.get("GITHUB_TOKEN", "")
    if not token:
        raise RuntimeError("GITHUB_TOKEN Streamlit Secrets bölümünde tanımlı değil.")
    url = f"https://api.github.com/repos/{REPO}/contents/{PATH}"
    if method == "GET":
        url += "?" + urlencode({"ref": read_ref})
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

def _lines(text):
    draws, bad = read_draws(text)
    if bad:
        raise ValueError("GitHub çekiliş arşivinde geçersiz kayıt var.")
    return {str(d["no"]): str(d["no"]) + ";" +
            datetime.fromisoformat(d["dt"]).strftime("%d.%m.%Y %H:%M") + ";" +
            ",".join(map(str, d["nums"])) for d in draws}


def read_remote():
    test = request_github()
    main = request_github(read_ref="main")  # Read only; no re-upload of existing results.
    test_lines = _lines(base64.b64decode(test["content"]).decode("utf-8-sig"))
    main_lines = _lines(base64.b64decode(main["content"]).decode("utf-8-sig"))
    if any(test_lines[n] != main_lines[n] for n in test_lines.keys() & main_lines.keys()):
        raise ValueError("Ana arşiv ve test arşivinde çelişen çekiliş var; veri birleştirilmedi.")
    merged = {**main_lines, **test_lines}
    return "\n".join(merged[n] for n in sorted(merged,key=int))+"\n", test["sha"]


def save_draws(new_lines):
    old_text, sha = read_remote()
    merged = _lines(old_text)
    if any(n in merged and merged[n] != line for n, line in new_lines.items()):
        raise ValueError("Var olan çekiliş kaydı farklı; üzerine yazılmadı.")
    merged.update(new_lines)
    new_text = "\n".join(merged.values()) + "\n"
    valid, bad = read_draws(new_text)
    if bad or len(valid) != len(merged):
        raise ValueError("Çekiliş numarası, tarih/saat veya sayı çakışması var.")
    request_github("PUT", {
        "message": f"Yeni çekilişler: {len(new_lines)} kayıt",
        "content": base64.b64encode(new_text.encode("utf-8")).decode("ascii"),
        "sha": sha,
        "branch": TEST_BRANCH,
    })
    return new_text
