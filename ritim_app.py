import streamlit as st
import numpy as np
import pandas as pd
from numba import njit
from pathlib import Path
import re
from math import comb

st.set_page_config(page_title="10+ Ritim Laboratuvarı",layout="wide")
st.title("10+ Ritim Laboratuvarı")
st.caption("Araştırma amaçlıdır. Geçmiş ritimler gelecekte kazanç garantisi değildir.")

@njit
def pop(x):
    n=0
    while x:
        x=x & (x-np.uint64(1))
        n+=1
    return n

@njit
def edges(a,b,i,minimum):
    js=np.empty(len(a)-i-1,np.int64)
    count=0
    for j in range(i+1,len(a)):
        if pop(a[i]&a[j])+pop(b[i]&b[j])>=minimum:
            js[count]=j
            count+=1
    return js[:count]

@st.cache_data
def parse(raw):
    rows={}
    for line in raw.splitlines():
        m=re.fullmatch(r"(\d+);(\d{2}\.\d{2}\.\d{4} \d{2}:\d{2});([\d,]+)",line.strip())
        if m:
            ns=sorted(set(map(int,m[3].split(","))))
            if len(ns)==20 and min(ns)>=1 and max(ns)<=80:
                rows[int(m[1])]=(m[2],ns)
    return [(i,*rows[i]) for i in sorted(rows)]

def scan(rows,minimum,maxdepth,limit):
    n=len(rows)
    a=np.zeros(n,np.uint64); b=a.copy()
    for i,(_,_,ns) in enumerate(rows):
        for x in ns:
            if x<=64:a[i]|=np.uint64(1)<<np.uint64(x-1)
            else:b[i]|=np.uint64(1)<<np.uint64(x-65)
    results=[]
    counts={k:0 for k in range(3,maxdepth+1)}
    progress=st.progress(0)
    truncated=False
    for i in range(n):
        neighbors=edges(a,b,i,minimum)
        def walk(ids,x,y,start):
            nonlocal truncated
            if len(ids)>=3:
                counts[len(ids)]+=1
                gaps=np.diff([rows[j][0] for j in ids])
                if len(results)<limit:
                    nums=[k+1 for k in range(64) if x>>k&1]+[k+65 for k in range(16) if y>>k&1]
                    results.append(dict(ortak=len(nums),tekrar=len(ids),aile=",".join(map(str,nums)),cekilisler=",".join(str(rows[j][0]) for j in ids),tarihler=" | ".join(rows[j][1] for j in ids),araliklar=",".join(map(str,gaps)),sapma=int(max(gaps)-min(gaps))))
                else:truncated=True
            if len(ids)==maxdepth:return
            for t in range(start,len(neighbors)):
                j=int(neighbors[t]); xx=x&int(a[j]); yy=y&int(b[j])
                if xx.bit_count()+yy.bit_count()>=minimum:
                    walk(ids+[j],xx,yy,t+1)
        walk([i],int(a[i]),int(b[i]),0)
        if i%100==0:progress.progress((i+1)/n)
    progress.progress(1.)
    return pd.DataFrame(results),counts,truncated

upload=st.file_uploader("Çekiliş arşivi (no;tarih saat;sayılar)",type=["txt","csv"])
default=Path(__file__).parent/"veri.txt"
raw=upload.getvalue().decode("utf-8-sig") if upload else default.read_text(encoding="utf-8-sig") if default.exists() else ""
rows=parse(raw)
st.write(f"Geçerli benzersiz çekiliş: {len(rows):,}")
minimum=st.slider("En az ortak sayı",10,20,10)
depth=st.slider("En fazla zincir uzunluğu",3,8,5)
limit=st.number_input("Tabloda saklanacak en fazla zincir",1000,1000000,100000,1000)
days=st.number_input("Son kaç farklı gün",1,10000,70)
dates=list(dict.fromkeys(r[1].split()[0] for r in rows))
chosen=set(dates[-int(days):])
rows=[r for r in rows if r[1].split()[0] in chosen]
st.write(f"Seçili çekiliş: {len(rows):,}; ikili karşılaştırma: {len(rows)*(len(rows)-1)//2:,}")
if st.button("Tam zincir taraması",disabled=len(rows)<3):
    st.session_state["result"]=scan(rows,minimum,depth,int(limit))
if "result" in st.session_state:
    df,counts,truncated=st.session_state["result"]
    st.write("Zincir kombinasyon sayıları",counts)
    if truncated:st.warning("Tablo sınırına ulaşıldı; sayaçlar tam, tablo kısmi.")
    if not df.empty:
        tolerance=st.number_input("En büyük aralık farkı",0,1000000,72)
        st.dataframe(df.sort_values(["sapma","tekrar"],ascending=[True,False]),use_container_width=True)
        st.write("Tolerans içindeki kayıtlar")
        st.dataframe(df[df.sapma<=tolerance].sort_values("sapma"))
        st.download_button("CSV indir",df.to_csv(index=False).encode("utf-8-sig"),"ritimler.csv")
    else:st.info("Zincir bulunamadı.")
st.caption("Tam tarama karesel maliyetlidir. 1000 gün performansı henüz ölçülmedi. Zincir sayıları benzersiz aile değil, çekiliş kombinasyonlarıdır.")
