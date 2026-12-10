# -*- coding: utf-8 -*-
"""V234: 72-draw rolling 5x16 pools, digit families and prospective backtest."""
from collections import Counter
from pathlib import Path
import random
import pandas as pd
import streamlit as st
from v11_arastirma import read_draws

WINDOW=72
PATTERNS={"5+3+2":[5,3,2],"4+3+2+1":[4,3,2,1],"3+3+2+2":[3,3,2,2],"5+2+2+1":[5,2,2,1]}
COLORS=["#e11d48","#d97706","#2563eb","#7c3aed","#15803d"]

def pools_before(history):
    if len(history)<WINDOW: raise ValueError("En az 72 gercek cekilis gerekli")
    freq=Counter(n for row in history[-WINDOW:] for n in row["nums"])
    ranked=sorted(range(1,81),key=lambda n:(-freq[n],n))
    return [ranked[i:i+16] for i in range(0,80,16)],freq

def features(history):
    pools,freq=pools_before(history)
    recent={k:Counter(n%10 for d in history[-k:] for n in d["nums"]) for k in (3,6,12,72)}
    return pools,freq,recent

def choose(history,pattern):
    """Deterministic prospective model; never reads target result."""
    pools,freq,recent=features(history)
    pool_of={n:i for i,p in enumerate(pools) for n in p}
    # Baseline 2.0 numbers per family per draw. Weighted history signal.
    family_score={f:0.5*recent[3][f]/3+0.3*recent[12][f]/12+0.2*recent[72][f]/72
                  for f in range(10)}
    families=sorted(range(10),key=lambda f:(-family_score[f],f))
    selected=[]; groups=[]
    for family,amount in zip(families, PATTERNS[pattern]):
        candidates=[n for n in range(1,81) if n%10==family]
        # Diversify pool locations before frequency tie break.
        candidates.sort(key=lambda n:(-freq[n],pool_of[n],n))
        picked=[]
        for n in candidates:
            if len(picked)==amount:break
            if pool_of[n] not in {pool_of[v] for v in picked}:picked.append(n)
        for n in candidates:
            if len(picked)==amount:break
            if n not in picked:picked.append(n)
        selected+=picked
        groups.append((family,picked))
    assert len(selected)==10 and len(set(selected))==10
    return selected,groups,pools,freq,family_score

def evaluate(draws,limit):
    records=[]
    start=max(WINDOW,len(draws)-limit)
    for i in range(start,len(draws)):
        actual=set(draws[i]["nums"])
        for pattern in PATTERNS:
            numbers,groups,pools,_,_=choose(draws[:i],pattern)
            hits=sorted(actual.intersection(numbers))
            main_family=groups[0][0]
            actual_family=sum(n%10==main_family for n in actual)
            records.append({"Cekilis":draws[i]["no"],"Yontem":pattern,
                            "Ana aile":main_family,"Ana aile gercek":actual_family,
                            "Ana aile 5+":int(actual_family>=5),
                            "Isabet":len(hits),"Isabet sayilari":",".join(map(str,hits)),
                            "Tahmin":",".join(map(str,numbers)),
                            "Havuz isabet":",".join(str(len(actual.intersection(p))) for p in pools)})
    return pd.DataFrame(records)

st.set_page_config(page_title="V234 - 72 Kayan Aile Ogrenme",layout="wide")
st.title("V234 | 72 Kayan Havuz + Son Hane Aile Ogrenme")
st.caption("5 havuz x 16 sayi. Her hedefin havuzlari yalnizca onceki 72 gercek cekilisten hesaplanir.")
st.warning("Aile frekansi ve havuz konumu bir tahmin avantajini kanitlamaz. Kor testte rastgele 10 sayilik kolonun beklenen isabeti 2,5'tir.")
upload=st.file_uploader("Cekilis TXT yukle (no;GG.AA.YYYY SS:DD;1,2,...)",type=["txt"])
path=Path(__file__).with_name("veri.txt")
if upload:
    raw=upload.getvalue().decode("utf-8-sig")
elif path.exists():
    raw=path.read_text(encoding="utf-8-sig")
else:
    st.info("veri.txt bulunamadi; TXT yukleyin.")
    st.stop()
draws,bad=read_draws(raw)
if bad:st.warning(f"{len(bad)} gecersiz satir atlandi.")
if len(draws)<73:
    st.error("Kor test icin en az 73 gercek cekilis gerekiyor.")
    st.stop()
st.metric("Kayitli gercek cekilis",len(draws))
mode=st.radio("Inceleme",["Sonraki cekilis icin onceden secim","Gecmis cekilisi kor incele"],horizontal=True)
if mode.startswith("Gecmis"):
    idx=st.selectbox("Hedef",list(range(WINDOW,len(draws))),index=len(draws)-WINDOW-1,
                     format_func=lambda i:str(draws[i]["no"])+" / "+draws[i]["dt"])
    history=draws[:idx];actual=set(draws[idx]["nums"])
else:
    history=draws;actual=set()
pattern=st.selectbox("Aile yapisi",list(PATTERNS))
numbers,groups,pools,freq,scores=choose(history,pattern)
st.subheader("Onceden secilen 10 sayi")
for family,ns in groups:
    st.write(f"Aile {family}: "+", ".join(f"{n:02d}" for n in ns))
st.caption("Secim: "+", ".join(f"{n:02d}" for n in sorted(numbers)))
if actual:
    st.metric("Kor isabet",len(actual.intersection(numbers)))
    st.write("Isabetler: "+", ".join(f"{n:02d}" for n in sorted(actual.intersection(numbers))))
pool_of={n:i+1 for i,p in enumerate(pools) for n in p}
rows=[]
for family in range(10):
    row={"Aile":family,"Puan":round(scores[family],3)}
    for j,p in enumerate(pools):
        cells=[f"{k+1}:{n:02d}"+("✓" if n in actual else "") for k,n in enumerate(p) if n%10==family]
        row[f"H{j+1}"]=" ".join(cells)
    rows.append(row)
st.subheader("Aile x Havuz: hucre adresleri")
st.dataframe(pd.DataFrame(rows),hide_index=True,use_container_width=True)
for j,p in enumerate(pools):
    st.markdown(f"#### H{j+1} | 16 sayi"+(f" | Cikan: {len(actual.intersection(p))}" if actual else ""))
    for r in range(4):
        cols=st.columns(4)
        for c,n in zip(cols,p[r*4:r*4+4]):
            chosen=n in numbers;hit=n in actual
            border="#eab308" if chosen else "#64748b"
            bg="#166534" if hit else "transparent"
            fg="#ffffff" if hit else "inherit"
            c.markdown(f'<div style="text-align:center;border:3px solid {border};border-radius:8px;'
                       f'background:{bg};color:{fg};padding:6px 0"><b>{n:02d}</b><br>'
                       f'<small>A{n%10} / 72C:{freq[n]}</small></div>',unsafe_allow_html=True)
st.subheader("Kronolojik kor test")
limit=st.slider("Son kac hedef",20,min(1000,len(draws)-WINDOW),min(200,len(draws)-WINDOW))
if st.button("4 aile yapisini geriye donuk kor test et",type="primary"):
    report=evaluate(draws,limit)
    st.dataframe(report.groupby("Yontem").agg(
        Test=("Isabet","size"),Ortalama_isabet=("Isabet","mean"),
        En_yuksek=("Isabet","max"),Ana_aile_5plus=("Ana aile 5+","sum")
    ).reset_index(),hide_index=True,use_container_width=True)
    st.dataframe(report.tail(40),hide_index=True,use_container_width=True)
    st.download_button("Kor test CSV indir",report.to_csv(index=False).encode("utf-8-sig"),
                       "v234_kor_test.csv","text/csv")
    st.caption("2,5 isabet rastgele 10 sayilik kolon referansidir. Model secimi ayni testte optimize edilmemelidir.")
