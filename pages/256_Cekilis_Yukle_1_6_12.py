# -*- coding: utf-8 -*-
"""V256 — Enter 1, 6, or 12 Hızlı On draws and persist to GitHub."""
import re
from datetime import datetime
import streamlit as st
from v11_arastirma import read_draws
from github_kalici_kayit import read_remote, save_draws

st.set_page_config(page_title="V256 | Çekiliş Yükle",layout="wide")
st.title("V256 · Canlı çekiliş yükleme")
st.caption("Tek çekiliş, 6 çekiliş veya 12 çekilişi GitHub arşivine ekle. İlk 6 gözlem, son 6 tahmin (:32–:57).")
st.page_link("pages/255_Alti_Gozlem_Alti_Tahmin.py",label="V255 · Canlı havuz ve pembe/sarı analizine git",icon="📊")
mode=st.radio("Yükleme biçimi",["Tek tek (1 çekiliş)","6 çekiliş toplu","12 çekiliş toplu"],horizontal=True)
count=1 if mode.startswith("Tek") else 6 if mode.startswith("6") else 12

def canonical(no,dt,nums):
    return f'{int(no)};{dt.strftime("%d.%m.%Y %H:%M")};'+",".join(map(str,sorted(nums)))

def check_one(no,date_text,time_text,number_text):
    dt=datetime.strptime(date_text.strip()+" "+time_text.strip(),"%d.%m.%Y %H:%M")
    nums=[int(x) for x in re.findall(r"\d+",number_text)]
    if len(nums)!=20 or len(set(nums))!=20 or any(n<1 or n>80 for n in nums):
        raise ValueError("Her çekilişte 1–80 arasında 20 farklı sayı bulunmalı.")
    line=canonical(no,dt,nums)
    valid,bad=read_draws(line)
    if bad or len(valid)!=1:
        raise ValueError("Çekiliş numarası veya tarih-saat geçersiz. Hızlı On çekiliş dakikasını kontrol et.")
    return line

def parse_batch(raw):
    # Accepted canonical format: no;DD.MM.YYYY HH:MM;n1,n2,...,n20
    # Also accepts Milli Piyango copy/paste: 'Çekiliş no: 123', date-time, 20 number lines.
    blocks=re.split(r"(?im)^\s*(?:#{1,4}\s*)?Çekiliş\s*no\s*:\s*",raw)
    if len(blocks)>1:
        out=[]
        for block in blocks[1:]:
            lines=[x.strip() for x in block.splitlines() if x.strip()]
            if not lines:raise ValueError("Çekiliş numarası eksik.")
            no_match=re.match(r"(\d+)",lines[0])
            if not no_match:raise ValueError("Çekiliş numarası okunamadı.")
            no=int(no_match.group(1))
            date_match=re.search(r"(\d{2}\.\d{2}\.\d{4})\s*[- ]\s*(\d{2}:\d{2})",block)
            if not date_match:raise ValueError(f"{no}: Tarih ve saat bulunamadı.")
            date_text,time_text=date_match.groups()
            remaining=block[date_match.end():]
            # Stop at 'Detaylar' or next unrelated section.
            remaining=re.split(r"(?im)^\s*(?:Detaylar|\[Detaylar\])",remaining)[0]
            nums=[int(x) for x in re.findall(r"(?m)^\s*(\d{1,2})\s*$",remaining)]
            out.append(check_one(no,date_text,time_text," ".join(map(str,nums))))
        return out
    out=[]
    for line in raw.splitlines():
        if not re.match(r"^\s*\d+\s*;",line):continue
        p=line.strip().split(";")
        if len(p)!=3:raise ValueError("Her satır: NO;GG.AA.YYYY SS:DD;20 sayı biçiminde olmalı.")
        dt=datetime.strptime(p[1].strip(),"%d.%m.%Y %H:%M")
        nums=[int(x) for x in re.findall(r"\d+",p[2])]
        out.append(check_one(p[0],dt.strftime("%d.%m.%Y"),dt.strftime("%H:%M")," ".join(map(str,nums))))
    return out

if count==1:
    with st.form("single_draw"):
        a,b,c=st.columns([1,2,1])
        with a:no=st.number_input("Çekiliş numarası",min_value=1,step=1)
        with b:date=st.text_input("Tarih",value=datetime.now().strftime("%d.%m.%Y"))
        with c:time=st.text_input("Saat",placeholder="23:27")
        numbers=st.text_area("Çıkan 20 sayı",height=140,placeholder="2 4 7 11 20 22 24 28 34 41 43 50 51 52 63 65 68 72 74 80")
        submit=st.form_submit_button("1 çekilişi doğrula ve GitHub'a kaydet",type="primary")
    if submit:
        try:
            lines=[check_one(no,date,time,numbers)]
            with st.spinner("GitHub arşivine kaydediliyor..."):
                save_draws({x.split(";")[0]:x for x in lines})
            st.success("1 çekiliş GitHub arşivine kaydedildi. V255 analiz sayfasını açabilirsin.")
        except Exception as exc:st.error(f"Kayıt yapılamadı: {exc}")
else:
    st.info(f"Tam {count} çekiliş yükle. Her satır 'NO;GG.AA.YYYY SS:DD;20 sayı' biçiminde olabilir; Milli Piyango'dan kopyalanmış 'Çekiliş no:' blokları da kabul edilir.")
    with st.form("batch_draw"):
        raw=st.text_area("Çekilişleri buraya yapıştır",height=320,placeholder="73853;07.12.2026 11:57;2,4,7,11,20,22,24,28,34,41,43,50,51,52,63,65,68,72,74,80")
        submit=st.form_submit_button(f"{count} çekilişi doğrula ve GitHub'a kaydet",type="primary")
    if submit:
        try:
            lines=parse_batch(raw)
            if len(lines)!=count:raise ValueError(f"{count} çekiliş bekleniyor, {len(lines)} çekiliş bulundu.")
            nos=[x.split(";")[0] for x in lines]
            if len(set(nos))!=count:raise ValueError("Aynı çekiliş numarası birden fazla girildi.")
            merged="\n".join(lines)
            parsed,bad=read_draws(merged)
            if bad or len(parsed)!=count:raise ValueError("Çakışan tarih/saat veya geçersiz çekiliş var.")
            with st.spinner("GitHub arşivine kaydediliyor..."):
                save_draws({x.split(";")[0]:x for x in lines})
            st.success(f"{count} çekiliş doğrulandı ve GitHub arşivine kaydedildi.")
            st.dataframe([{"Çekiliş":x["no"],"Tarih/saat":x["dt"],"Sayı":len(x["nums"])} for x in parsed],hide_index=True)
        except Exception as exc:st.error(f"Kayıt yapılamadı: {exc}")


st.divider()
st.subheader("İlk 3 ve ilk 6 çekiliş · 80 sayının tamamı")
st.caption("Bu bölüm GitHub arşivindeki son saatten beslenir. Gelenler ve gelmeyenler ayrı gösterilir; saat içindeki eksik çekilişler otomatik tamamlanmış sayılmaz.")
try:
    saved_text,_=read_remote()
    archive,archive_errors=read_draws(saved_text)
    if archive_errors:st.warning(f"Arşivde {len(archive_errors)} geçersiz kayıt var.")
    if archive:
        byhour={}
        for draw in archive:
            dt=datetime.fromisoformat(draw["dt"])
            key=dt.strftime("%Y-%m-%d %H")
            byhour.setdefault(key,{})[dt.minute]=set(draw["nums"])
        # Prefer most recent hour with observation data.
        candidates=[h for h,items in byhour.items() if any(m in items for m in (2,7,12,17,22,27))]
        if candidates:
            default=candidates[-1]
            selected=st.selectbox("İncelenecek saat",list(reversed(candidates[-48:])),key="v256_hour")
            d=byhour[selected]
            first=(2,7,12)
            six=(2,7,12,17,22,27)
            st.write("İlk üçlü kayıt:",", ".join(f":{m:02d}" for m in first if m in d) or "Henüz yok")
            st.write("İlk altılı kayıt:",", ".join(f":{m:02d}" for m in six if m in d) or "Henüz yok")
            for title,slots in (("İlk 3 çekiliş",first),("İlk 6 çekiliş",six)):
                available=[m for m in slots if m in d]
                st.markdown("#### "+title)
                if len(available)<len(slots):
                    st.info(f"{len(available)}/{len(slots)} çekiliş kayıtlı. Eksik: "+", ".join(f":{m:02d}" for m in slots if m not in d))
                counts={n:sum(n in d[m] for m in available) for n in range(1,81)}
                arrived=[n for n in range(1,81) if counts[n]>0]
                missing=[n for n in range(1,81) if counts[n]==0]
                a,b=st.columns(2)
                a.metric("Gelen farklı sayı",len(arrived))
                b.metric("Hiç gelmeyen sayı",len(missing))
                st.markdown("**Gelen sayılar:** "+(", ".join(map(str,arrived)) if arrived else "Yok"))
                st.markdown("**Çıkmayan sayılar:** "+(", ".join(map(str,missing)) if missing else "Yok"))
                table=[{"Sayı":n,"Geliş":counts[n],"Durum":"Geldi" if counts[n] else "Çıkmadı",
                        "İlk 3":sum(n in d[m] for m in first if m in d),
                        "İkinci 3":sum(n in d[m] for m in (17,22,27) if m in d)}
                       for n in range(1,81)]
                st.dataframe(table,hide_index=True,use_container_width=True,height=260)
                for k in range(len(available)+1):
                    group=[n for n in range(1,81) if counts[n]==k]
                    if group:
                        with st.expander(f"{k} kez gelenler · {len(group)} sayı",expanded=(k==0)):
                            st.write(", ".join(map(str,group)))
        else:st.info("Arşivde :02–:27 arasında çekiliş bulunamadı.")
    else:st.info("GitHub arşivi boş.")
except Exception as exc:
    st.warning(f"Canlı arşiv okunamadı: {exc}. Streamlit Secrets GITHUB_TOKEN ayarını kontrol et.")

st.divider()
st.caption("GitHub'a yazmak için Streamlit Secrets içinde GITHUB_TOKEN bulunmalı. Kayıt başarısızsa veri kaydedildi sayılmaz. Aynı çekilişin farklı sonucu arşivde varsa mevcut kayıt korunur.")
