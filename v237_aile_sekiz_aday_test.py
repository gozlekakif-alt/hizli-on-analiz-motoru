# -*- coding: utf-8 -*-
"""V237 - every member of each 8-number last-digit family, before each draw."""
from collections import Counter
from pathlib import Path
import math
import pandas as pd
import streamlit as st
from v11_arastirma import read_draws

W=72
def snapshot(prior):
    f=Counter(n for d in prior[-W:] for n in d["nums"])
    rank=sorted(range(1,81),key=lambda n:(-f[n],n))
    pools={n:i+1 for i in range(5) for n in rank[i*16:(i+1)*16]}
    return f,pools

def analyze(draws,day):
    records=[];summary=[]
    for i,d in enumerate(draws):
        if d["day"]!=day or i<W:continue
        freq,pools=snapshot(draws[:i])
        _,oldp=snapshot(draws[:i-1]) if i>W else (None,pools)
        g=Counter(n for x in draws[:i] if x["day"]==day for n in x["nums"])
        actual=set(d["nums"])
        family_counts=Counter(n%10 for n in actual)
        maximum=max(family_counts.values())
        for fam in range(10):
            members=sorted((n for n in range(1,81) if n%10==fam),key=lambda n:(-freq[n],n))
            hot=set(members[:4])
            k=family_counts[fam]
            for n in members:
                direction="Yukari" if pools[n]<oldp[n] else "Asagi" if pools[n]>oldp[n] else "Sabit"
                records.append({"Cekilis":d["no"],"Tarih":day,"Saat":d["dt"][11:16],
                    "Aile":fam,"Aileden cikan":k,"Ana aile":k==maximum,
                    "Tam 4 gelen aile":k==4,"Sayi":n,"Cikti":int(n in actual),
                    "Sicak 4":int(n in hot),"Aile sicaklik sirasi":members.index(n)+1,
                    "72C once":freq[n],"G once":g[n],"Havuz":pools[n],
                    "Onceki havuz":oldp[n],"Yon":direction})
            if k==4:
                selected=[n for n in members if n in actual]
                summary.append({"Cekilis":d["no"],"Saat":d["dt"][11:16],"Aile":fam,
                    "Ana aile":k==maximum,
                    "Sicak 4 isabet":sum(n in hot for n in selected),
                    "Havuz deseni":"+".join(str(sum(pools[n]==h for n in selected)) for h in range(1,6)),
                    "Gelen sayilar":",".join(map(str,sorted(selected)))})
    return pd.DataFrame(records),pd.DataFrame(summary)

st.set_page_config(page_title="V237 Aile 8 Sayilik Kor Test",layout="wide")
st.title("V237 | Ailede cikan 4 ve cikmayan 4")
st.caption("Her ozellik hedef cekilis ONCESINDE hesaplanir. 72C onceki 72 gercek cekilis; G ayni gunun onceki cekilisleri.")
up=st.file_uploader("Istersen TXT yukle",type=["txt"])
p=Path(__file__).with_name("veri.txt")
if up:txt=up.getvalue().decode("utf-8-sig")
elif p.exists():txt=p.read_text(encoding="utf-8-sig")
else:st.error("veri.txt yok");st.stop()
draws,bad=read_draws(txt)
if bad:st.warning(f"Hatali satir: {len(bad)}")
days=sorted({d["day"] for i,d in enumerate(draws) if i>=W},reverse=True)
if not days:st.stop()
day=st.selectbox("Gun",days,index=days.index("2026-10-12") if "2026-10-12" in days else 0)
allrows,four=analyze(draws,day)
if allrows.empty:st.stop()
st.metric("Incelenen cekilis",allrows["Cekilis"].nunique())
st.metric("Tam 4 sayi gelen aile durumu",len(four))
st.caption("Bir cekiliste birden fazla aileden 4 sayi gelebilir. Ana aile = cekiliste en yuksek sayiya sahip aile (esitlikler dahil).")
st.subheader("Tam 4 gelen ailelerde: cikan ve cikmayan 4")
keys=four[["Cekilis","Aile"]].drop_duplicates()
fourrows=allrows.merge(keys,on=["Cekilis","Aile"])
def rate_table(df,col):
    return df.groupby(col,dropna=False).agg(
        Aday=("Cikti","size"),Cikan=("Cikti","sum"),Ortalama_72C=("72C once","mean")
    ).assign(Isabet_orani=lambda x:(100*x.Cikan/x.Aday).round(2)).reset_index()
for col in ["Sicak 4","Havuz","Yon","Aile sicaklik sirasi"]:
    st.markdown(f"#### {col}")
    st.dataframe(rate_table(fourrows,col),hide_index=True,use_container_width=True)
st.subheader("Sicak 4 ile diger 4 karsilastirmasi")
hot=rate_table(fourrows,"Sicak 4")
if len(hot)==2:
    a=hot.set_index("Sicak 4")
    st.write(f"Sicak 4: %{a.loc[1,'Isabet_orani']:.2f}; diger 4: %{a.loc[0,'Isabet_orani']:.2f}. "
             "Bu, sadece gercekte tam 4 gelen aileler kosulundaki geriye donuk karsilastirmadir.")
st.subheader("Gercekten tam 4 gelen ailelerin dokumu")
st.dataframe(four,hide_index=True,use_container_width=True)
st.download_button("Tum 8 aday CSV",allrows.to_csv(index=False).encode("utf-8-sig"),
                   "v237_tum_aile_adaylari.csv","text/csv")
st.download_button("4 gelen aile adaylari CSV",fourrows.to_csv(index=False).encode("utf-8-sig"),
                   "v237_dort_gelen_cikan_cikmayan.csv","text/csv")
st.download_button("4 gelen aile ozeti CSV",four.to_csv(index=False).encode("utf-8-sig"),
                   "v237_dort_gelen_ozet.csv","text/csv")
st.warning("Kontrol: 4 sayi gelecegini cekilis oncesinde bilmiyoruz. Bu nedenle burada bulunan farklar dogrudan kupon basarisi degildir. Yon/havuz frekanslari icin aday taban oranlarini karsilastirin.")
