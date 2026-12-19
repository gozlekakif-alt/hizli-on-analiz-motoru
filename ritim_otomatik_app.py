"""Hızlı On: bağımsız, doğrulamalı CSV içe aktarma."""
from __future__ import annotations
import base64
import csv
import io
import json
import re
import unicodedata
from datetime import datetime
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

REPO = "gozlekakif-alt/hizli-on-analiz-motoru"
BRANCH = "ritim-otomatik-2026"
LEGACY_BRANCH = "ritim-10plus-lab"
LEGACY_PATH = "ritim_2026/veri.txt"
SOURCE = "https://www.lotobak.com.tr/veri/hizli-on/"
TZ = ZoneInfo("Europe/Istanbul")
UA = "RitimArchive/1.0 (+https://github.com/" + REPO + ")"

def norm(s):
    s = unicodedata.normalize("NFKD", str(s).casefold().replace("ı", "i"))
    return "".join(c for c in s if c.isascii() and c.isalnum())

def choose(fields, aliases, required=True):
    hits = [k for k in fields if norm(k) in aliases]
    if len(hits) == 1:
        return hits[0]
    if not hits and not required:
        return None
    raise ValueError("Sütun belirlenemedi: " + ", ".join(fields))

def parse_date(value):
    s = value.strip()
    try:
        d = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if not re.search(r"\d{1,2}:\d{2}", s):
            raise ValueError("Saat eksik")
    except ValueError:
        for fmt in ("%d.%m.%Y %H:%M", "%d.%m.%Y-%H:%M", "%d.%m.%Y %H:%M:%S", "%Y-%m-%d %H:%M", "%d/%m/%Y %H:%M"):
            try:
                d = datetime.strptime(s, fmt)
                break
            except ValueError:
                continue
        else:
            raise ValueError("Tarih ve saat okunamadı: " + s)
    if d.tzinfo:
        d = d.astimezone(TZ)
    return d

def parse_nums(value):
    s = str(value).strip()
    if not re.fullmatch(r"[\d\s,;\[\]|-]+", s):
        raise ValueError("Sayı biçimi tanınmadı")
    nums = sorted(map(int, re.findall(r"\d+", s)))
    if len(nums) != 20 or len(set(nums)) != 20 or nums[0] < 1 or nums[-1] > 80:
        raise ValueError("Her çekilişte 1–80 arasından 20 farklı sayı gerekir")
    return tuple(nums)

def parse_csv(raw, month):
    try:
        dialect = csv.Sniffer().sniff(raw[:8192], delimiters=",;\t")
    except csv.Error:
        raise ValueError("CSV biçimi okunamadı")
    reader = csv.DictReader(io.StringIO(raw), dialect=dialect)
    fields = reader.fieldnames or []
    idkey = choose(fields, {"cekilis","cekilisno","cekilisnumarasi","cekilisnumara","drawnumber","drawno","drawid","draw","number","id","concourse"})
    datekey = choose(fields, {"tarih","cekilistarihi","datetime","drawdate","date","timestamp","drawdatetime","tarihsaat","cekilistarihsaat"})
    timekey = choose(fields, {"saat","time","cekilissaati","hour","drawhour","drawtime"}, False)
    numskey = choose(fields, {"sayilar","numaralar","numbers","winningnumbers","winningnumber","sonuclar","kazananumaralar","kazanannumaralar","winningnums","drawnumbers"})
    rows = {}
    for line, record in enumerate(reader, 2):
        if not any(record.values()):
            continue
        try:
            if None in record or not all(record.get(k) for k in (idkey,datekey,numskey)):
                raise ValueError("Eksik CSV alanı")
            idstr = record[idkey].strip()
            if not idstr.isdecimal() or int(idstr) <= 0:
                raise ValueError("Geçersiz çekiliş numarası")
            date = record[datekey].strip()
            if timekey and not re.search(r"\d{1,2}:\d{2}", date):
                date += " " + record[timekey].strip()
            dt = parse_date(date)
            if dt.year != 2026 or dt.strftime("%Y-%m") != month:
                raise ValueError("Kayıt istenen aydan farklı")
            row = (dt.strftime("%d.%m.%Y %H:%M"), parse_nums(record[numskey]))
            n = int(idstr)
            if n in rows and rows[n] != row:
                raise ValueError("Çelişkili çift kayıt")
            rows[n] = row
        except (ValueError, TypeError, AttributeError) as exc:
            raise ValueError(f"CSV satır {line}: {exc}") from exc
    if not rows:
        raise ValueError("Kaynak boş; kayıt yapılmadı")
    ordered = sorted(rows)
    stamps = [parse_date(rows[n][0]) for n in ordered]
    if any(b <= a for a,b in zip(stamps,stamps[1:])):
        raise ValueError("Çekiliş sırası ile tarih sırası uyuşmuyor")
    return rows

def parse_archive(raw):
    rows = {}
    for line in raw.splitlines():
        if not line.strip():
            continue
        n, date, ns = line.split(";")
        n = int(n)
        row = (parse_date(date).strftime("%d.%m.%Y %H:%M"),parse_nums(ns))
        if n in rows and rows[n] != row:
            raise ValueError(f"Arşiv içi çelişki: {n}")
        rows[n] = row
    return rows

def serialize(rows):
    return "".join(f"{n};{date};{','.join(map(str, ns))}\n" for n,(date,ns) in sorted(rows.items()))

def request(url, token=None, payload=None, accept=None):
    headers = {"User-Agent":UA,"Accept":"application/vnd.github+json"} if token else {"User-Agent":UA,"Accept":"text/csv"}
    if accept:
        headers["Accept"] = accept
    if token:
        headers["Authorization"] = "Bearer " + token
    data = json.dumps(payload).encode() if payload is not None else None
    req = Request(url, data=data, headers=headers, method="PUT" if data is not None else "GET")
    with urlopen(req, timeout=45) as response:
        return response.read()

def github_read(path, token, branch=BRANCH, missing_ok=False):
    url = f"https://api.github.com/repos/{REPO}/contents/{path}?ref={branch}"
    try:
        obj = json.loads(request(url,token))
    except HTTPError as exc:
        if exc.code == 404 and missing_ok:
            return "",None
        raise
    if obj.get("encoding") != "base64":
        return request(url,token,accept="application/vnd.github.raw+json").decode("utf-8-sig"),obj["sha"]
    return base64.b64decode(obj["content"]).decode("utf-8-sig"),obj["sha"]

def github_save(path, rows, token, sha):
    if not re.fullmatch(r"ritim_otomatik_2026/2026-(0[1-9]|1[0-2])\.txt",path):
        raise ValueError("Bu program yalnızca bağımsız otomatik arşive yazabilir")
    payload = {"message":"Import validated Hızlı On monthly data","branch":BRANCH,"content":base64.b64encode(serialize(rows).encode()).decode()}
    if sha:
        payload["sha"] = sha
    return json.loads(request(f"https://api.github.com/repos/{REPO}/contents/{path}",token,payload))["commit"]["sha"]

def download(month):
    if not re.fullmatch(r"2026-(0[1-9]|1[0-2])",month):
        raise ValueError("2026 ayı seçin")
    return request(SOURCE+month+".csv").decode("utf-8-sig")

def compare(incoming, legacy):
    common = set(incoming)&set(legacy)
    conflicts = [n for n in sorted(common) if incoming[n][1] != legacy[n][1]]
    return len(common),conflicts

def merge(old,new):
    merged = dict(old)
    for n,row in new.items():
        if n in merged and merged[n] != row:
            raise ValueError(f"Otomatik arşivde çelişkili kayıt: {n}")
        merged[n] = row
    return merged

def main():
    import streamlit as st
    st.set_page_config(page_title="Bağımsız Hızlı On Arşivi",layout="wide")
    st.title("Bağımsız Hızlı On Arşivi · 2026")
    st.caption("Eski ritim arşivi salt okunur. Yeni kayıtlar ayrı GitHub dalına, ay bazında kaydedilir.")
    st.markdown("[CSV veri kaynağı — Lotobak](https://www.lotobak.com.tr/veri/gelistiriciler/)")
    all_months=[f"2026-{i:02}" for i in range(1,13)]
    if st.checkbox("2026 yılının bütün aylarını tara",value=True):
        months=all_months
    else:
        months=sorted(st.multiselect("Alınacak aylar",all_months,default=["2026-11","2026-12"]))
    try:
        token=st.secrets.get("GITHUB_TOKEN")
    except Exception:
        token=None
    if not token:
        st.warning("GitHub kayıt ve karşılaştırma için Streamlit Secrets içinde GITHUB_TOKEN gerekir. Tokeni sohbet ekranına yazmayın.")
    if st.button("Kaynağı indir ve doğrula",disabled=not months):
        st.session_state.pop("preview",None)
        data={}
        errors={}
        seen=set()
        for month in months:
            try:
                with st.spinner(month+" indiriliyor..."):
                    rows=parse_csv(download(month),month)
                if seen & set(rows):
                    raise ValueError("Aylar arasında tekrarlı çekiliş numarası")
                seen.update(rows)
                data[month]=rows
            except HTTPError as exc:
                errors[month]=f"Kaynakta bulunamadı (HTTP {exc.code})" if exc.code==404 else f"HTTP {exc.code}"
            except Exception as exc:
                errors[month]=f"{type(exc).__name__}: {str(exc)[:150]}"
        st.session_state["preview"]=(months,data,errors)
    preview=st.session_state.get("preview")
    if not preview or preview[0]!=months:
        return
    data=preview[1]
    errors=preview[2] if len(preview)>2 else {}
    if errors:
        st.warning("Bazı aylar alınamadı. Başarıyla alınan aylar korunur.")
        st.dataframe([{"ay":m,"durum":err} for m,err in errors.items()])
    if not data:
        st.error("Seçilen aylardan hiçbir kayıt alınamadı.")
        return
    incoming={n:row for rows in data.values() for n,row in rows.items()}
    ids=sorted(incoming)
    st.metric("Kaynakta geçerli toplam kayıt",len(incoming))
    st.write(f"Çekiliş aralığı: {ids[0]}–{ids[-1]}; aradaki eksik numara: {ids[-1]-ids[0]+1-len(ids)}")
    from calendar import monthrange
    from collections import Counter
    from datetime import date
    today=datetime.now(TZ).date()
    coverage=[]
    incomplete=bool(errors)
    for m,rows in data.items():
        y,mo=map(int,m.split("-"))
        counts=Counter(parse_date(row[0]).date() for row in rows.values())
        finished=[date(y,mo,d) for d in range(1,monthrange(y,mo)[1]+1) if date(y,mo,d)<today]
        missing_days=sum(counts[d]==0 for d in finished)
        incomplete_days=sum(counts[d]<217 for d in finished)
        estimated_missing=sum(max(0,217-counts[d]) for d in finished)
        gaps=max(rows)-min(rows)+1-len(rows)
        incomplete |= bool(incomplete_days or gaps)
        coverage.append({"ay":m,"kayıt":len(rows),"ilk":min(rows),"son":max(rows),"numara boşluğu":gaps,"verisiz gün":missing_days,"eksik gün":incomplete_days,"tahmini eksik kayıt":estimated_missing})
    st.dataframe(coverage)
    if incomplete:
        st.warning("Bu veri tam ay arşivi değildir. 217 çekiliş/gün varsayımıyla geçmiş tamamlanmış günlerin kapsama durumu gösterilir. Numara boşluğu 0 olması ayın eksiksiz olduğu anlamına gelmez.")
    allow_partial=st.checkbox("Eksik arşivi ayrı, kısmi veri olarak kaydetmeyi kabul ediyorum") if incomplete else True
    st.download_button("Doğrulanmış biçimde TXT indir",serialize(incoming),"ritim_otomatik_2026.txt")
    if not token:
        return
    try:
        legacy=parse_archive(github_read(LEGACY_PATH,token,LEGACY_BRANCH)[0])
        count,conflicts=compare(incoming,legacy)
        st.metric("Eski arşivle ortak çekiliş",count)
        if conflicts:
            st.error(f"Sayı uyuşmazlığı ({len(conflicts)}): {conflicts[:10]}. Kayıt engellendi.")
            return
        if not count:
            st.warning("Seçilen aylar eski arşivle örtüşmüyor; resmi sonuçlarla bağımsız doğrulama henüz yapılmadı.")
        st.caption("Karşılaştırma numara ve 20 sayı üzerindendir; saat dilimi farkları ayrı değerlendirilmelidir.")
        updates=[]
        for month,rows in data.items():
            path=f"ritim_otomatik_2026/{month}.txt"
            oldraw,sha=github_read(path,token,missing_ok=True)
            old=parse_archive(oldraw)
            merged=merge(old,rows)
            if len(merged)>len(old):
                updates.append((path,merged,sha,len(merged)-len(old)))
        st.metric("Yeni kayıt",sum(u[3] for u in updates))
        if st.button("Bağımsız arşive kaydet",disabled=not updates or not allow_partial):
            completed=0
            for path,merged,sha,added in updates:
                commit=github_save(path,merged,token,sha)
                completed+=added
                st.success(f"{path}: {added} yeni kayıt kaydedildi ({commit[:8]})")
            st.success(f"Toplam {completed} yeni kayıt kaydedildi.")
    except Exception as exc:
        st.error(f"GitHub doğrulama veya kayıt başarısız: {type(exc).__name__}: {str(exc)[:300]}. Daha önce başarı mesajı verilen aylar kaydedilmiş olabilir.")

if __name__ == "__main__":
    main()
