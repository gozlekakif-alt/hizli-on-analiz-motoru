# -*- coding: utf-8 -*-
"""V238: previous/current real draws in fixed 5x4x4 pool views."""
from collections import Counter
from pathlib import Path
import streamlit as st
from v11_arastirma import read_draws

st.set_page_config(page_title="V238 Havuz Takip",layout="wide")
st.title("V238 | 5 havuz - onceki ve yeni cekilis")
st.caption("Her iki panelde havuzlar, ilgili cekilisten ONCEKI 72 gercek cekilisle belirlenir. G ve 72C ise goruntulenen sonucun DAHIL oldugu sayaclardir.")
upload=st.file_uploader("Yeni TXT dosyasi yukle (istege bagli)",type=["txt"])
path=Path(__file__).with_name("veri.txt")
if upload: txt=upload.getvalue().decode("utf-8-sig")
elif path.exists(): txt=path.read_text(encoding="utf-8-sig")
else: st.error("veri.txt bulunamadi");st.stop()
draws,bad=read_draws(txt)
if bad:st.warning(f"Gecersiz satir: {len(bad)}")
if len(draws)<74:st.error("Iki karsilastirma icin en az 74 cekilis gerekli.");st.stop()
def pools_before(i):
    f=Counter(n for d in draws[i-72:i] for n in d["nums"])
    ranked=sorted(range(1,81),key=lambda n:(-f[n],n))
    return [ranked[k:k+16] for k in range(0,80,16)]
def pos_map(pools):
    return {n:h for h,p in enumerate(pools) for n in p}
def panel(i,other_i):
    d=draws[i];p=pools_before(i);prev=pools_before(other_i)
    positions=pos_map(p);prevpositions=pos_map(prev)
    today=Counter(n for x in draws if x["day"]==d["day"] and x["dt"]<=d["dt"] for n in x["nums"])
    rolling=Counter(n for x in draws[i-71:i+1] for n in x["nums"])
    actual=set(d["nums"]);other=set(draws[other_i]["nums"])
    st.markdown(f"### {d['no']} · {d['dt'][11:16]}")
    st.caption(f"{d['day']} · Cikan 20: "+", ".join(f"{n:02d}" for n in sorted(actual)))
    for h,pool in enumerate(p):
        st.markdown(f"**H{h+1} · {len(actual.intersection(pool))} isabet**")
        for k in range(0,16,4):
            cols=st.columns(4,gap="small")
            for col,n in zip(cols,pool[k:k+4]):
                hit=n in actual; repeated=hit and n in other
                moved=positions[n]!=prevpositions[n]
                arrow="↑" if positions[n]<prevpositions[n] else "↓" if positions[n]>prevpositions[n] else "→"
                color="#14532d" if hit else "#273244"
                border="#ef4444" if repeated else "#38bdf8" if moved else "#64748b"
                col.markdown(
                    f'<div style="background:{color};color:white;text-align:center;'
                    f'border:3px solid {border};border-radius:8px;padding:5px 1px;'
                    f'min-height:62px"><b>{n:02d} {arrow}</b><br>'
                    f'<span style="font-size:11px">G:{today[n]} / 72Ç:{rolling[n]}</span></div>',
                    unsafe_allow_html=True)
days=sorted({d["day"] for d in draws[73:]},reverse=True)
day=st.selectbox("Gun sec",days,index=days.index("2026-12-07") if "2026-12-07" in days else 0)
valid=[i for i in range(73,len(draws)) if draws[i]["day"]==day]
if not valid:st.stop()
index=st.select_slider("Yeni cekilis sec",options=valid,value=valid[-1],
    format_func=lambda i:f"{draws[i]['no']} - {draws[i]['dt'][11:16]}")
st.caption("Secim degistikce iki panel de yenilenir. Solda bir onceki gercek cekilis, sagda secilen cekilis.")
left,right=st.columns(2,gap="medium")
with left:panel(index-1,index)
with right:panel(index,index-1)
st.markdown("**Renkler:** yesil dolgu = cikan; kirmizi cerceve = iki cekiliste de cikan; mavi cerceve = karsilastirilan havuzlar arasinda yer degistiren. Kirmizi onceliklidir.")
st.info("Havuz degisimi 72 cekilislik frekans siralamasindan kaynaklanir. Gelecek cekilisi tahmin ettigi kanitlanmis degildir.")
