# -*- coding: utf-8 -*-
"""Separate test journal, with an independently timed GitHub lock."""
from collections import Counter
import base64
import hashlib
import json
import random
from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from v243_test_config import TEST_BRANCH

REPO = "gozlekakif-alt/hizli-on-analiz-motoru"
PATH = "tahmin_gunlugu_v243_test.json"
LEGACY_PATH = "tahmin_gunlugu_v241.json"
ISTANBUL = ZoneInfo("Europe/Istanbul")


def _parse(value, default_zone=None):
    try:
        dt = datetime.fromisoformat(value)
        if dt.tzinfo is None:
            if default_zone is None:
                return None
            dt = dt.replace(tzinfo=default_zone)
        return dt.astimezone(timezone.utc)
    except (TypeError, ValueError):
        return None


def next_draw_time(last):
    """Derive the official slot from the validated previous draw, not import time."""
    source = _parse(last.get("dt"), ISTANBUL)
    if source is None:
        return None
    local = source.astimezone(ISTANBUL)
    minute = 60 * local.hour + local.minute
    if local.second or local.microsecond or (minute - 2) % 5:
        return None
    if minute == 62:
        nxt = local.replace(hour=7, minute=2)
    elif 2 <= minute < 62 or 422 <= minute <= 1437:
        nxt = local + timedelta(minutes=5)
    else:
        return None
    return nxt.astimezone(timezone.utc)


def _game_day(local):
    return (local - timedelta(days=1)).date() if local.hour < 7 else local.date()


def selection_context(history, deadline, selections):
    """Measure selected numbers on the pre-draw board. Never use the target."""
    ordered = sorted(history, key=lambda d: int(d["no"]))
    source = ordered[-1]
    target = deadline.astimezone(ISTANBUL)
    target_hour = target.strftime("%Y-%m-%dT%H")
    prior = [(d, t.astimezone(ISTANBUL)) for d in ordered
             if (t := _parse(d.get("dt"), ISTANBUL)) is not None and t < deadline]
    frozen = [d for d, t in prior if t.strftime("%Y-%m-%dT%H") < target_hour][-72:]
    rolling = [d for d, _ in prior[-72:]]
    daily = [d for d, t in prior if _game_day(t) == _game_day(target)]
    def complete(window):
        ids = [int(d["no"]) for d in window]
        return len(ids) == 72 and all(b == a + 1 for a, b in zip(ids, ids[1:]))
    fc = Counter(n for d in frozen for n in d["nums"])
    rc = Counter(n for d in rolling for n in d["nums"])
    gc = Counter(n for d in daily for n in d["nums"])
    location = {n: divmod(i, 16) for i, n in enumerate(sorted(range(1,81), key=lambda n:(-fc[n],n)))}
    # The frozen window must also meet the first available draw of the target hour.
    first_hour_no = next((int(d["no"]) for d, t in prior
                          if t.strftime("%Y-%m-%dT%H") == target_hour), int(source["no"])+1)
    hour_start = target.replace(minute=2, second=0, microsecond=0)
    valid_board = (complete(frozen) and int(frozen[-1]["no"]) + 1 == first_hour_no
                   and next_draw_time(frozen[-1]) == hour_start)
    return {str(n): {"number": n, "pool": location[n][0]+1 if valid_board else None,
                     "position": location[n][1]+1 if valid_board else None, "band": (n-1)//10+1,
                     "last_digit": n%10, "G_before":gc[n], "G_draws_observed":len(daily),
                     "72C_before":rc[n] if complete(rolling) else None,
                     "in_previous":n in source["nums"]}
            for n in sorted(set(selections))}


def real_transition(previous, current):
    if (int(current["no"]) != int(previous["no"]) + 1
            or _parse(current.get("dt"), ISTANBUL) != next_draw_time(previous)):
        return None
    before, after = set(previous["nums"]), set(current["nums"])
    return {"retained": sorted(before & after), "departed": sorted(before - after),
            "arrived": sorted(after - before)}


def _lock_valid(entry):
    created = _parse(entry.get("created_utc"))
    committed = _parse(entry.get("github_commit_utc"))
    deadline = _parse(entry.get("scheduled_utc"))
    return bool(entry.get("github_commit_sha") and created and committed and deadline
                and created.replace(microsecond=0) <= committed < deadline)


def journal_label(entry, now=None):
    if entry.get("status") == "scored":
        actual = _parse(entry.get("result_dt"), ISTANBUL)
        if _lock_valid(entry) and actual == _parse(entry.get("scheduled_utc")):
            return "ÖNCEDEN KİLİTLENDİ"
        return "GERİYE DÖNÜK / KİLİT DOĞRULANMADI"
    deadline = _parse(entry.get("scheduled_utc"))
    if (entry.get("status") == "missing_result" or deadline is None
            or (now or datetime.now(timezone.utc)) >= deadline):
        return "SONUÇ EKSİK"
    return "ÖNCEDEN KİLİTLENDİ" if _lock_valid(entry) else "KİLİT DOĞRULANMADI"


def live_scored(journal, model=None):
    return [e for e in journal if e.get("status") == "scored"
            and (model is None or e.get("model") == model)
            and journal_label(e) == "ÖNCEDEN KİLİTLENDİ"]


def _github(path, payload=None):
    import streamlit as st
    token = st.secrets.get("GITHUB_TOKEN", "")
    if not token:
        raise RuntimeError("GITHUB_TOKEN bulunamadı.")
    url = f"https://api.github.com/repos/{REPO}/contents/{path}"
    if payload is None:
        url += "?" + urlencode({"ref": TEST_BRANCH})
    req = Request(url, data=json.dumps(payload, ensure_ascii=False).encode() if payload else None,
                  headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                           "User-Agent": "hizli-on-v243-test", "Content-Type": "application/json"},
                  method="PUT" if payload else "GET")
    try:
        with urlopen(req, timeout=20) as response:
            return json.load(response)
    except HTTPError as exc:
        if payload is None and exc.code == 404:
            return None
        raise


def read_journal(path=PATH):
    result = _github(path)
    if result is None:
        return [], None
    data = json.loads(base64.b64decode(result["content"]).decode())
    if not isinstance(data, list):
        raise ValueError("Tahmin günlüğü liste değil.")
    return data, result["sha"]


def read_display_journal():
    old, _ = read_journal(LEGACY_PATH)
    test, _ = read_journal()
    return old + test


def _save(journal, sha, message):
    payload = {"message": message, "branch": TEST_BRANCH,
               "content": base64.b64encode(json.dumps(journal, ensure_ascii=False, indent=2).encode()).decode()}
    if sha:
        payload["sha"] = sha
    return _github(PATH, payload)


def _random_column(target):
    seed = hashlib.sha256(f"v243-paper-baseline-v1:{target}".encode()).digest()
    return sorted(random.Random(seed).sample(range(1, 81), 10))


def sync_journal(history, prediction):
    if not history:
        return []
    journal, sha = read_journal()
    actual = {int(d["no"]): d for d in history}
    latest = max(history, key=lambda d: int(d["no"]))
    target = int(latest["no"]) + 1
    changed = False
    for entry in journal:
        if entry.get("status") not in {"pending", "missing_result"}:
            continue
        number = int(entry["target_no"])
        if number in actual:
            hit = set(actual[number]["nums"])
            for color in ("pink", "yellow", "random"):
                matches = sorted(hit.intersection(entry[color]))
                entry[f"{color}_hit_numbers"] = matches
                entry[f"{color}_hits"] = len(matches)
                if color in ("pink","yellow"):
                    context = entry.get("selection_context", {})
                    entry[f"{color}_hit_features"] = [context[str(n)] for n in matches if str(n) in context]
            draw = actual[number]
            entry["actual20"] = sorted(hit)
            entry["actual20_transition"] = real_transition(actual[number - 1], draw) if number - 1 in actual else None
            entry.update(status="scored", result_dt=draw["dt"])
            changed = True
        elif number < max(actual) and entry["status"] != "missing_result":
            entry["status"] = "missing_result"
            changed = True

    # Time the decision after fetching the journal. Never start a late lock.
    now = datetime.now(timezone.utc)
    source = _parse(latest.get("dt"), ISTANBUL)
    deadline = next_draw_time(latest)
    new = None
    if (source and deadline and source <= now < deadline
            and not any(int(e["target_no"]) == target for e in journal)):
        new = {"model": prediction.get("model", "V241"), "source_no": int(latest["no"]),
               "target_no": target, "created_utc": now.isoformat(), "scheduled_utc": deadline.isoformat(),
               "pink": list(prediction["pink"]), "yellow": list(prediction["yellow"]),
               "random": _random_column(target), "status": "pending"}
        new["selection_context"] = selection_context(history, deadline, new["pink"] + new["yellow"])
        journal.append(new)
        changed = True

    if changed:
        receipt = _save(journal, sha, f"V243 test: hedef {target} / sonuç eşitleme")
        if new is not None:
            # Contents API supplies the commit time; the request does not set it.
            commit = receipt.get("commit") or {}
            file = receipt.get("content") or {}
            committed = _parse((commit.get("committer") or {}).get("date"))
            if committed and commit.get("sha") and file.get("sha"):
                new.update(github_commit_sha=commit["sha"], github_commit_utc=committed.isoformat())
                _save(journal, file["sha"], f"V243 test: {target} GitHub kayıt zamanı")
    return journal
