# -*- coding: utf-8 -*-
"""V235: rolling 72 draws, five 16-number pools, family + location learning.
Every historical prediction uses only strictly earlier draws.
"""
from collections import Counter
from pathlib import Path
import random
import pandas as pd
import streamlit as st
from v11_arastirma import read_draws

WINDOW=72
PATTERNS={"5+3+2":(5,3,2),"4+3+2+1":(4,3,2,1),
          "3+3+2+2":(3,3,2,2),"5+2+2+1":(5,2,2,1)}

def prepare(history):
    if len(history)<WINDOW: raise ValueError("72 onceki cekilis gerekli")
    window=history[-WINDOW:]
    freq=Counter(n for d in window for n in d["nums"])
    ranked=sorted(range(1,81),key=lambda n:(-freq[n],n))
    pools=[ranked[i:i+16] for i in range(0,80,16)]
    loc={n:(i,j) for i,p in enumerate(pools) for j,n in enumerate(p)}
    family_windows={k:Counter(n%10 for d in history[-k:] for n in d["nums"])
                    for k in (3,12,72)}
    # Co-occurrence is measured strictly on the 72 prior draws.
    pair=Counter()
    for d in window:
        by_family={}
        for n in d["nums"]: by_family.setdefault(n%10,[]).append(n)
        for nums in by_family.values():
            for i,n in enumerate(sorted(nums)):
                for m in sorted(nums)[i+1:]: pair[(n,m)]+=1
    return pools,loc,freq,family_windows,pair

def predict(history,pattern,method="konum_ve_birliktelik"):
    pools,loc,freq,fw,pair=prepare(history)
    family_score={f:.45*fw[3][f]/3+.35*fw[12][f]/12+.20*fw[72][f]/72
                  for f in range(10)}
    families=sorted(range(10),key=lambda f:(-family_score[f],f))
    groups=[]
    for f,k in zip(families,PATTERNS[pattern]):
        candidates=[n for n in range(1,81) if n%10==f]
        chosen=[]
        for _ in range(k):
            def score(n):
                h=loc[n][0]
                spread=sum(loc[x][0]==h for x in chosen)
                together=sum(pair[tuple(sorted((n,x)))] for x in chosen)
                if method=="frekans":return (freq[n],-n)
                if method=="havuz_dagilimi":return (-spread,freq[n],-n)
                return (freq[n]/72 + .55*together/72 - .12*spread, freq[n],-n)
            n=max((x for x in candidates if x not in chosen),key=score)
            chosen.append(n)
        groups.append((f,chosen))
    nums=[n for _,g in groups for n in g]
    assert len(nums)==10 and len(set(nums))==10
    return nums,groups,pools,loc,freq,family_score

def test(draws,count):
    out=[]
    for i in range(max(WINDOW,len(draws)-count),len(draws)):
        actual=set(draws[i]["nums"])
        for method in ("frekans","havuz_dagilimi","konum_ve_birliktelik"):
            for pattern in PATTERNS:
                nums,groups,pools,loc,_,_=predict(draws[:i],pattern,method)
                hits=sorted(actual.intersection(nums))
                main=groups[0][0]
                out.append({"Cekilis":draws[i]["no"],"Yontem":method,
                            "Aile yapisi":pattern,"Isabet":len(hits),
                            "Ana aile":main,"Ana aile gercek":sum(n%10==main for n in actual),
                            "Ana aile 5+":int(sum(n%10==main for n in actual)>=5),
                            "Secilen":",".join(f"{n:02d}" for n in nums),
                            "Isabet sayilari":",".join(f"{n:02d}" for n in hits),
                            "Havuz gercek":",".join(str(len(actual.intersection(p))) for p in pools)})
    return pd.DataFrame(out)

st.set_page_config(page_title="V235 - Kayan Aile ve Havuz",layout="wide")
st.title("V235 | 72 Kayan Havuz + Aile Konum Ogrenmesi")
st.caption("5 x 16 sayi, 4x4 hucreler, son hane aileleri 0-9, onceden dondurulmus kronolojik test.")
st.info("Havuz konumlari 72 cekilislik frekans siralamasindan turetilir. Bu bir tahmin garantisi degildir.")
uploaded=st.file_uploader("Cekilis TXT yukle",type=["txt"])
file=Path(__file__).with_name("veri.txt")
if uploaded is not None:raw=uploaded.getvalue().decode("utf-8-sig")
elif file.exists():raw=file.read_text(encoding="utf-8-sig")
else:
    st.error("veri.txt bulunamadi; TXT yukleyin.")
    st.stop()
draws,bad=read_draws(raw)
if bad:st.warning(f"{len(bad)} gecersiz satir atlandi.")
if len(draws)<73:
    st.error("En az 73 cekilis gerekiyor.")
    st.stop()
mode=st.radio("Mod",["Sonraki cekilis","Gecmis hedefi kor incele"],horizontal=True)
if mode=="Gecmis hedefi kor incele":
    idx=st.selectbox("Hedef cekilis",list(range(WINDOW,len(draws))),index=len(draws)-WINDOW-1,
                     format_func=lambda i:f'{draws[i]["no"]} - {draws[i]["dt"]}')
    history=draws[:idx];actual=set(draws[idx]["nums"])
else:
    history=draws;actual=set()
pattern=st.selectbox("Aile yapisi",list(PATTERNS))
method=st.selectbox("Sayi secme yontemi",["konum_ve_birliktelik","havuz_dagilimi","frekans"])
nums,groups,pools,loc,freq,scores=predict(history,pattern,method)
st.subheader("Secilen 10 sayi")
for f,ns in groups:
    st.write(f"Aile {f}: "+", ".join(f"{n:02d} (H{loc[n][0]+1})" for n in ns))
if actual:
    hits=sorted(actual.intersection(nums))
    st.metric("Isabet",f"{len(hits)}/10")
    st.write("Gelenler: "+", ".join(f"{n:02d}" for n in hits))
st.caption(f'72 cekilislik hafiza: {history[-72]["no"]} - {history[-1]["no"]}')
st.subheader("10 ailenin havuz ve hucre adresleri")
rows=[]
for f in range(10):
    row={"Aile":f,"Aile puani":round(scores[f],3)}
    for h,p in enumerate(pools):
        row[f"H{h+1}"]=" ".join(f"{j+1}:{n:02d}"+("✓" if n in actual else "")
                                 for j,n in enumerate(p) if n%10==f)
    rows.append(row)
st.dataframe(pd.DataFrame(rows),hide_index=True,use_container_width=True)
st.caption("Hucre adresi 1-16 arasindadir; ✓ gercek cekiliste cikan sayidir.")
for h,p in enumerate(pools):
    st.markdown(f"#### H{h+1} | 16 sayi"+(f" | Gercek: {len(actual.intersection(p))}" if actual else ""))
    for r in range(4):
        cols=st.columns(4)
        for col,n in zip(cols,p[r*4:r*4+4]):
            hit=n in actual;chosen=n in nums
            bg="#166534" if hit else "transparent"
            border="#f59e0b" if chosen else "#64748b"
            fg="#fff" if hit else "inherit"
            col.markdown(f'<div style="background:{bg};color:{fg};border:3px solid {border};'
                         f'border-radius:8px;text-align:center;padding:8px 0">'
                         f'<b>{n:02d}</b><br><small>A{n%10} | 72C {freq[n]}</small></div>',
                         unsafe_allow_html=True)
st.subheader("3 secim yontemi x 4 aile yapisi: kor test")
max_count=len(draws)-WINDOW
count=st.slider("Son kac hedef",1,min(1000,max_count),min(200,max_count))
if st.button("Kronolojik testi calistir",type="primary"):
    report=test(draws,count)
    summary=report.groupby(["Yontem","Aile yapisi"]).agg(
        Test=("Isabet","size"),Ortalama=("Isabet","mean"),
        En_yuksek=("Isabet","max"),Ana_aile_5plus=("Ana aile 5+","sum")
    ).reset_index().sort_values("Ortalama",ascending=False)
    st.dataframe(summary,hide_index=True,use_container_width=True)
    st.caption("Rastgele 10 sayilik kolonun teorik ortalama isabeti 2,5/10. "
               "En iyi yontemi ayni testte secmek yanlilik yaratir; sonraki verilerde tekrar test edin.")
    st.download_button("V235 test CSV indir",report.to_csv(index=False).encode("utf-8-sig"),
                       "v235_kor_test.csv","text/csv")
    st.dataframe(report.tail(36),hide_index=True,use_container_width=True)
