import streamlit as st
import numpy as np
import pandas as pd
from numba import njit
from pathlib import Path
import re
import heapq
import hashlib

st.set_page_config(page_title="10+ Ritim Laboratuvarı",layout="wide")
st.title("10+ Ritim Laboratuvarı")
st.caption("Araştırma amaçlıdır. Geçmiş ritimler gelecekte kazanç garantisi değildir.")

@njit
def pop(x):
    x=x-((x>>np.uint64(1))&np.uint64(0x5555555555555555))
    x=(x&np.uint64(0x3333333333333333))+((x>>np.uint64(2))&np.uint64(0x3333333333333333))
    x=(x+(x>>np.uint64(4)))&np.uint64(0x0f0f0f0f0f0f0f0f)
    return int((x*np.uint64(0x0101010101010101))>>np.uint64(56))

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
            try:
                original=list(map(int,m[3].split(",")))
            except ValueError:
                continue
            ns=sorted(set(original))
            if len(original)!=20: continue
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
    serial=0
    counts={k:0 for k in range(3,maxdepth+1)}
    progress=st.progress(0)
    truncated=False
    for i in range(n):
        neighbors=edges(a,b,i,minimum)
        def walk(ids,x,y,start):
            nonlocal truncated, serial
            if len(ids)>=3:
                counts[len(ids)]+=1
                gaps=np.diff([rows[j][0] for j in ids])
                score=(-int(max(gaps)-min(gaps)),len(ids),x.bit_count()+y.bit_count())
                if len(results)<limit or score>results[0][0]:
                    nums=[k+1 for k in range(64) if x>>k&1]+[k+65 for k in range(16) if y>>k&1]
                    record=dict(ortak=len(nums),tekrar=len(ids),aile=",".join(map(str,nums)),cekilisler=",".join(str(rows[j][0]) for j in ids),tarihler=" | ".join(rows[j][1] for j in ids),araliklar=",".join(map(str,gaps)),sapma=int(max(gaps)-min(gaps)))
                    serial+=1
                    item=(score,serial,record)
                    if len(results)<limit: heapq.heappush(results,item)
                    else:
                        heapq.heapreplace(results,item)
                        truncated=True
                else:truncated=True
            if len(ids)==maxdepth:return
            for t in range(start,len(neighbors)):
                j=int(neighbors[t]); xx=x&int(a[j]); yy=y&int(b[j])
                if xx.bit_count()+yy.bit_count()>=minimum:
                    walk(ids+[j],xx,yy,t+1)
        walk([i],int(a[i]),int(b[i]),0)
        if i%100==0:progress.progress((i+1)/n)
    progress.progress(1.)
    return pd.DataFrame([r[2] for r in results]),counts,truncated


def parse_pasted(raw):
    records=[]
    rejected=0
    blocks=re.split(r"(?im)^\s*(?:#{1,6}\s*)?Çekiliş\s*no\s*:\s*",raw)
    for block in blocks[1:]:
        lines=[re.sub(r"^#{1,6}\s*","",x.strip()) for x in block.splitlines() if x.strip()]
        if len(lines)<2 or not lines[0].isdigit():
            rejected+=1
            continue
        date=re.fullmatch(r"(\d{2}\.\d{2}\.\d{4})[- ](\d{2}:\d{2})",lines[1])
        nums=[int(x) for x in lines[2:] if x.isdigit()]
        if not date or len(nums)!=20 or len(set(nums))!=20 or not all(1<=x<=80 for x in nums):
            rejected+=1
            continue
        records.append((int(lines[0]),date[1]+" "+date[2],sorted(nums)))
    return records,rejected

def serialize(rows):
    return "\n".join(f"{i};{d};{','.join(map(str,ns))}" for i,d,ns in rows)+"\n"


upload=st.file_uploader("Çekiliş arşivi (no;tarih saat;sayılar)",type=["txt","csv"])
default=Path(__file__).parent/"ritim_2026"/"veri.txt"
raw=upload.getvalue().decode("utf-8-sig") if upload else default.read_text(encoding="utf-8-sig") if default.exists() else ""
base=parse(raw)
if "added_rows" not in st.session_state:
    st.session_state["added_rows"]={}
st.subheader("Yeni çekiliş ekleme")
st.caption("Tek, 6, 12 veya toplu çekilişi Milli Piyango metninden yapıştırın.")
pasted=st.text_area("Çekiliş metni",height=220)
if st.button("Çekilişleri ekle"):
    incoming,rejected=parse_pasted(pasted)
    existing={r[0]:r for r in base}
    existing.update(st.session_state["added_rows"])
    added=0
    conflicts=0
    for row in incoming:
        if row[0] in existing:
            if existing[row[0]]!=row: conflicts+=1
            continue
        st.session_state["added_rows"][row[0]]=row
        existing[row[0]]=row
        added+=1
    st.success(f"{added} yeni çekiliş eklendi.")
    st.write(f"Geçersiz blok: {rejected}; çelişkili kayıt: {conflicts}")
merged={r[0]:r for r in base}
merged.update(st.session_state["added_rows"])
rows=sorted(merged.values())
raw=serialize(rows)
st.download_button("Birleşik arşivi TXT indir",raw.encode("utf-8"),"veri.txt")
st.caption("Eklenen kayıtlar bu oturumda tutulur. Kalıcı saklamak için TXT dosyasını indirip GitHub arşivine yükleyin.")
st.write(f"Geçerli benzersiz çekiliş: {len(rows):,}")
minimum=st.slider("En az ortak sayı",10,20,10)
depth=st.slider("En fazla zincir uzunluğu",3,8,5)
limit=st.number_input("Tabloda saklanacak en fazla zincir",1000,1000000,100000,1000)
st.info("Arşivdeki tüm geçerli çekilişler taranır; gün sınırı yoktur.")
st.write(f"Seçili çekiliş: {len(rows):,}; ikili karşılaştırma: {len(rows)*(len(rows)-1)//2:,}")
signature=(hashlib.sha256(raw.encode()).hexdigest(),minimum,depth,int(limit))
if len(rows)>30000:
    st.warning("Büyük arşiv: tam tarama çok uzun sürebilir. Önce küçük bir dönem seçin.")
confirm=st.checkbox("Uzun taramayı kabul ediyorum") if len(rows)>30000 else True
if st.button("Tam zincir taraması",disabled=len(rows)<3 or not confirm):
    st.session_state["result"]=scan(rows,minimum,depth,int(limit))
    st.session_state["signature"]=signature
if "result" in st.session_state and st.session_state.get("signature")==signature:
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
