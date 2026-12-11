import base64
import json
from datetime import datetime
from urllib.request import Request, urlopen
from urllib.error import HTTPError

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
    """Merge and save without overwriting conflicting draw identities.

    GitHub may return 409 if another writer updates the branch. On each
    retry read the newest content and SHA; never silently change an existing
    draw's numbers.
    """
    for attempt in range(5):
        old_text, sha = read_remote()
        old_draws, bad = read_draws(old_text)
        if bad:
            raise ValueError("GitHub arşivi geçersiz kayıtlar içeriyor.")
        merged = {
            str(d["no"]): str(d["no"]) + ";" +
            datetime.fromisoformat(d["dt"]).strftime("%d.%m.%Y %H:%M") + ";" +
            ",".join(map(str, d["nums"]))
            for d in old_draws
        }
        for no,line in new_lines.items():
            no=str(no)
            if no in merged and merged[no]!=line:
                raise ValueError(f"{no}: Arşivde farklı sonuç var; mevcut kayıt değiştirilmedi.")
            merged[no]=line
        new_text="\\n".join(merged.values())+"\\n"
        valid,bad=read_draws(new_text)
        if bad or len(valid)!=len(merged):
            raise ValueError("Arşiv doğrulaması başarısız: "+ "; ".join(f"satır {ln}: {reason}" for ln,reason in bad[:8]) + f" (geçerli {len(valid)}, beklenen {len(merged)}, hatalı {len(bad)})")
        if new_text.strip()==old_text.strip():
            return old_text
        try:
            request_github("PUT",{
                "message":f"Yeni çekilişler: {len(new_lines)} kayıt",
                "content":base64.b64encode(new_text.encode("utf-8")).decode("ascii"),
                "sha":sha,"branch":"main"})
            return new_text
        except HTTPError as exc:
            if exc.code not in (409,422) or attempt==4:
                raise
            # Another GitHub write won the race; reload before retry.
    raise RuntimeError("GitHub arşiv kaydı çakışması çözülemedi.")
