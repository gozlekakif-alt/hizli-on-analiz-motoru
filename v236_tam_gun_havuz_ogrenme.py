# -*- coding: utf-8 -*-
"""V236: tam gun, gercek cekilislerin havuz/aile olusumunu gozlemsel inceleme."""
from collections import Counter,defaultdict
from pathlib import Path
import pandas as pd
import streamlit as st
from v11_arastirma import read_draws

W=72
def state(prior):
    f=Counter(n for d in prior[-W:] for n in d["nums"])
    rank=sorted(range(1,81),key=lambda n:(-f[n],n))
    pools=[rank[i:i+16] for i in range(0,80,16)]
    pos={n:(i,j) for i,p in enumerate(pools) for j,n in enumerate(p)}
    return f,pools,pos

def build(draws,day):
    rows=[];details=[];previous=None
    for i,d in enumerate(draws):
        if d["day"]!=day or i<W:continue
        prior=draws[:i]
        f,pools,pos=state(prior)
        prevpos=state(draws[:i-1])[2] if i>W else pos
        daily=Counter(n for x in prior if x["day"]==day for n in x["nums"])
        actual=set(d["nums"])
        poolcounts=[len(actual.intersection(p)) for p in pools]
        fam=Counter(n%10 for n in actual)
        maxfam=max(fam.values())
        main=[a for a,c in fam.items() if c==maxfam]
        direction={n:("yukari" if pos[n][0]<prevpos[n][0] else "asagi" if pos[n][0]>prevpos[n][0] else "sabit") for n in range(1,81)}
        dircounts=Counter(direction[n] for n in actual)
        row={"No":d["no"],"Saat":d["dt"][11:16],"Tarih":day,
             "Havuz deseni":"+".join(map(str,poolcounts)),
             "H1":poolcounts[0],"H2":poolcounts[1],"H3":poolcounts[2],"H4":poolcounts[3],"H5":poolcounts[4],
             "Ana aileler":",".join(map(str,sorted(main))),"Ana aile adet":maxfam,
             "Yukari":dircounts["yukari"],"Asagi":dircounts["asagi"],"Sabit":dircounts["sabit"],
             "Sicak H1+H2":poolcounts[0]+poolcounts[1],
             "Ilik H3":poolcounts[2],"Soguk H4+H5":poolcounts[3]+poolcounts[4]}
        if previous is not None:
            row["H1 fark"]=poolcounts[0]-previous[0]
            row["H2 fark"]=poolcounts[1]-previous[1]
            row["H3 fark"]=poolcounts[2]-previous[2]
            row["H4 fark"]=poolcounts[3]-previous[3]
            row["H5 fark"]=poolcounts[4]-previous[4]
        else:
            for k in range(1,6):row[f"H{k} fark"]=None
        previous=poolcounts
        rows.append(row)
        for family in range(10):
            selected=sorted(n for n in actual if n%10==family)
            members=sorted((n for n in range(1,81) if n%10==family),key=lambda n:(-f[n],n))
            hot4=set(members[:4])
            hit_hot4=len(set(selected)&hot4)
            details.append({"No":d["no"],"Saat":d["dt"][11:16],"Aile":family,
                "Aile gelen":len(selected),"Ana aile":family in main,
                "Gelen sayilar":",".join(f"{n:02d}" for n in selected),
                "En sicak 4":",".join(f"{n:02d}" for n in members[:4]),
                "Sicak 4 icinden gelen":hit_hot4,
                "Diger 4 icinden gelen":len(selected)-hit_hot4,
                "Gelen H1":sum(pos[n][0]==0 for n in selected),
                "Gelen H2":sum(pos[n][0]==1 for n in selected),
                "Gelen H3":sum(pos[n][0]==2 for n in selected),
                "Gelen H4":sum(pos[n][0]==3 for n in selected),
                "Gelen H5":sum(pos[n][0]==4 for n in selected),
                "Gelen yukari":sum(direction[n]=="yukari" for n in selected),
                "Gelen asagi":sum(direction[n]=="asagi" for n in selected),
                "Gelen sabit":sum(direction[n]=="sabit" for n in selected),
                "Gelen G toplam":sum(daily[n] for n in selected),
                "Gelen 72C toplam":sum(f[n] for n in selected)})
    return pd.DataFrame(rows),pd.DataFrame(details)

st.set_page_config(page_title="V236 Tam Gun Havuz Ogrenme",layout="wide")
st.title("V236 | Tam gun gercek 20 sayi olusumu")
st.caption("00:02 gun baslangici. G: hedef cekilis ONCESI gunluk sayac. 72C: hedef ONCESI 72 cekilis. G ve 72C hedefi icermez.")
up=st.file_uploader("TXT yukle (istege bagli)",type=["txt"])
path=Path(__file__).with_name("veri.txt")
if up:raw=up.getvalue().decode("utf-8-sig")
elif path.exists():raw=path.read_text(encoding="utf-8-sig")
else:st.error("veri.txt bulunamadi.");st.stop()
draws,bad=read_draws(raw)
if bad:st.warning(f"Gecersiz satir: {len(bad)}")
if len(draws)<73:st.error("En az 73 cekilis gerekli.");st.stop()
days=sorted({d["day"] for i,d in enumerate(draws) if i>=W},reverse=True)
day=st.selectbox("Incelenecek gun",days,index=days.index("2026-12-07") if "2026-12-07" in days else 0)
df,fd=build(draws,day)
if df.empty:st.error("Bu gunde onceki 72 cekilisli kayit bulunamadi.");st.stop()
st.metric("Incelenen gercek cekilis",len(df))
st.caption("Eksik saat veya cekilis kayitlari varsa tam gun sonucu degil, kayitli cekilis sonucu gosterilir.")
st.subheader("Gercek 20 sayinin havuzlara dagilimi")
st.dataframe(df,hide_index=True,use_container_width=True)
st.download_button("Havuz gecis CSV",df.to_csv(index=False).encode("utf-8-sig"),"v236_havuz_gecis.csv","text/csv")
st.subheader("Havuz dagilimlari kac kez olustu?")
st.dataframe(df["Havuz deseni"].value_counts().rename_axis("Desen").reset_index(name="Adet"),hide_index=True)
st.subheader("Ana aileler: sicak 4 mu, diger 4 mu?")
main=fd[fd["Ana aile"]].copy()
st.dataframe(main,hide_index=True,use_container_width=True)
st.download_button("Aile ogrenme CSV",fd.to_csv(index=False).encode("utf-8-sig"),"v236_aile_ogrenme.csv","text/csv")
if len(main):
    st.write("Ana aile sayisi (esitlikler dahil):",len(main))
    st.write("Ana ailelerin sicak dortlu icinden gelen sayi toplami:",int(main["Sicak 4 icinden gelen"].sum()))
    st.write("Ana ailelerin diger dortlu icinden gelen sayi toplami:",int(main["Diger 4 icinden gelen"].sum()))
    st.caption("Sicak dortlu: ayni son hane ailesindeki 8 sayinin hedef ONCESI 72C frekansina gore ilk 4'u. Rastgele 4/8 secimin beklenen payi %50'dir.")
st.subheader("Bir cekilisi 5 x 16 havuzda incele")
j=st.selectbox("Cekilis",list(range(len(df))),format_func=lambda j:f'{df.iloc[j]["No"]} - {df.iloc[j]["Saat"]}')
no=int(df.iloc[j]["No"])
i=next(i for i,d in enumerate(draws) if d["no"]==no)
d=draws[i];prior=draws[:i];f,pools,pos=state(prior)
prevpos=state(draws[:i-1])[2] if i>W else pos
daily=Counter(n for x in prior if x["day"]==day for n in x["nums"])
actual=set(d["nums"])
st.write("Gercek cikan 20 sayi:",", ".join(f"{n:02d}" for n in sorted(actual)))
for h,p in enumerate(pools):
    st.markdown(f"#### H{h+1} - {len(actual.intersection(p))} gercek sayi")
    for start in range(0,16,4):
        cols=st.columns(4)
        for c,n in zip(cols,p[start:start+4]):
            old=prevpos[n][0];new=pos[n][0]
            arrow="↑" if new<old else "↓" if new>old else "→"
            bg="#166534" if n in actual else "#202a37"
            c.markdown(f'<div style="background:{bg};color:white;text-align:center;border:1px solid #778899;border-radius:8px;padding:8px 0">'
                       f'<b>{n:02d} {arrow}</b><br><small>A{n%10} | G:{daily[n]} | 72C:{f[n]}</small></div>',unsafe_allow_html=True)
st.caption("Yesil: gercek cekiliste cikan. ↑ daha sicak havuza, ↓ daha soguk havuza, → ayni havuzda. "
           "Yon, onceki cekilisin 72C havuzuyla hedef oncesi 72C havuzunun karsilastirmasidir.")
st.warning("Bu gozlemsel analizdir. Tekrarlanan desenler, sonraki cekilisi tahmin edebildigimizi kanitlamaz.")
