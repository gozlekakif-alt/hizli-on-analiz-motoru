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


@st.cache_data(show_spinner=False)
def pair_watch(rows, minimum):
    from itertools import combinations
    families={}
    masks=[sum(1<<(x-1) for x in ns) for _,_,ns in rows]
    a=np.array([x&((1<<64)-1) for x in masks],dtype=np.uint64)
    b=np.array([x>>64 for x in masks],dtype=np.uint64)
    for i in range(len(rows)):
        for j in edges(a,b,i,minimum):
            j=int(j)
            common=masks[i]&masks[j]
            nums=[k+1 for k in range(80) if common>>k&1]
            for family in (f for size in range(minimum,len(nums)+1) for f in combinations(nums,size)):
                if family not in families: families[family]=set()
                families[family].update((i,j))
    records=[]
    triples=[]
    for family,occ in families.items():
        if len(occ)>=3:
            i,j,k=sorted(occ)[:3]
            first=rows[j][0]-rows[i][0]
            second=rows[k][0]-rows[j][0]
            triples.append({"ortak":len(family),"aile":",".join(map(str,family)),"ilk":rows[i][0],"ikinci":rows[j][0],"üçüncü":rows[k][0],"üçüncü tarih":rows[k][1],"ilk aralık":first,"ikinci aralık":second,"sapma":second-first,"oran %":100*second/first,"toplam tekrar":len(occ)})
        if len(occ)!=2: continue
        i,j=sorted(occ)
        records.append({"ortak":len(family),"aile":",".join(map(str,family)),"ilk":rows[i][0],"ikinci":rows[j][0],"ilk tarih":rows[i][1],"ikinci tarih":rows[j][1],"aralık":rows[j][0]-rows[i][0]})
    return pd.DataFrame(records,columns=["ortak","aile","ilk","ikinci","ilk tarih","ikinci tarih","aralık"]), pd.DataFrame(triples,columns=["ortak","aile","ilk","ikinci","üçüncü","üçüncü tarih","ilk aralık","ikinci aralık","sapma","oran %","toplam tekrar"])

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



import urllib.request
import urllib.error
import json
import base64

def github_archive(incoming=None):
    token=st.secrets["GITHUB_TOKEN"]
    url="https://api.github.com/repos/gozlekakif-alt/hizli-on-analiz-motoru/contents/ritim_2026/veri.txt"
    branch="ritim-10plus-lab"
    headers={"Authorization":"Bearer "+token,"Accept":"application/vnd.github+json","X-GitHub-Api-Version":"2022-11-28"}
    def request(url,body=None):
        req=urllib.request.Request(url,data=json.dumps(body).encode() if body is not None else None,headers=headers,method="PUT" if body is not None else "GET")
        with urllib.request.urlopen(req,timeout=30) as response:
            return json.load(response)
    for attempt in range(3):
        meta=request(url+"?ref="+branch)
        if meta.get("encoding")=="base64":
            raw=base64.b64decode(meta["content"]).decode("utf-8-sig")
        else:
            req=urllib.request.Request(url+"?ref="+branch,headers={**headers,"Accept":"application/vnd.github.raw+json"})
            with urllib.request.urlopen(req,timeout=30) as response:
                raw=response.read().decode("utf-8-sig")
        if incoming is None:return raw,0
        merged={r[0]:r for r in parse(raw)}
        added=0
        for row in incoming:
            if row[0] in merged and merged[row[0]]!=row:
                raise ValueError("Çelişkili çekiliş numarası: "+str(row[0]))
            if row[0] not in merged:
                merged[row[0]]=row
                added+=1
        if not added:return raw,0
        updated=serialize(sorted(merged.values()))
        try:
            request(url,{"message":"Append validated 2026 draws","content":base64.b64encode(updated.encode()).decode(),"sha":meta["sha"],"branch":branch})
            return updated,added
        except urllib.error.HTTPError as exc:
            if exc.code not in (409,422) or attempt==2:raise

upload=st.file_uploader("Çekiliş arşivi (no;tarih saat;sayılar)",type=["txt","csv"])
default=Path(__file__).parent/"ritim_2026"/"veri.txt"
raw=upload.getvalue().decode("utf-8-sig") if upload else default.read_text(encoding="utf-8-sig") if default.exists() else ""
try:
    raw,_=github_archive()
except Exception:
    st.error("GitHub arşivine bağlanılamadı. GITHUB_TOKEN ayarını kontrol edin.")
    st.stop()
base=parse(raw)
if upload:
    uploaded=upload.getvalue().decode("utf-8-sig")
    uploaded_rows=parse(uploaded)
    if not uploaded_rows: uploaded_rows,_=parse_pasted(uploaded)
    if st.button("TXT dosyasını GitHub arşivine kaydet"):
        try:
            raw,n=github_archive(uploaded_rows)
            base=parse(raw)
            st.success(f"{n} yeni çekiliş GitHub arşivine kaydedildi.")
        except Exception as exc:
            st.error(f"Kayıt başarısız: {type(exc).__name__}")
if "added_rows" not in st.session_state:
    st.session_state["added_rows"]={}
st.subheader("Yeni çekiliş ekleme")
st.caption("Tek, 6, 12 veya toplu çekilişi Milli Piyango metninden yapıştırın.")
if st.session_state.pop("clear_pasted",False):
    st.session_state["pasted_draws"]=""
notice=st.session_state.pop("save_notice",None)
if notice: st.success(notice)
pasted=st.text_area("Çekiliş metni",height=220,key="pasted_draws")
if st.button("Çekilişleri ekle"):
    incoming,rejected=parse_pasted(pasted)
    try:
        raw,added=github_archive(incoming)
        base=parse(raw)
        st.success(f"{added} yeni çekiliş GitHub arşivine kalıcı kaydedildi.")
        st.write(f"Geçersiz blok: {rejected}")
        if incoming and rejected==0:
            st.session_state["clear_pasted"]=True
            st.session_state["save_notice"]=f"{added} yeni çekiliş GitHub arşivine kalıcı kaydedildi."
            st.rerun()
    except Exception as exc:
        st.error(f"Kayıt başarısız: {type(exc).__name__}")

merged={r[0]:r for r in base}

rows=sorted(merged.values())
if rows:
    st.metric("Hedef çekiliş (son kayıt + 1)",rows[-1][0]+1)
    st.caption("Bu sıradaki çekiliş numarasıdır; ritim tahmini değildir.")
else:
    st.metric("Hedef çekiliş",1)
raw=serialize(rows)
st.download_button("Birleşik arşivi TXT indir",raw.encode("utf-8"),"veri.txt")
st.caption("Kayıtlar GitHub üzerindeki bağımsız ritim_2026 arşivinden okunur.")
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
        st.dataframe(df.sort_values(["sapma","tekrar"],ascending=[True,False]),use_container_width=True,hide_index=True)
        st.write("Tolerans içindeki kayıtlar")
        st.dataframe(df[df.sapma<=tolerance].sort_values("sapma"))
        st.download_button("CSV indir",df.to_csv(index=False).encode("utf-8-sig"),"ritimler.csv")
    else:st.info("Zincir bulunamadı.")
st.caption("Tam tarama karesel maliyetlidir. 1000 gün performansı henüz ölçülmedi. Zincir sayıları benzersiz aile değil, çekiliş kombinasyonlarıdır.")

st.subheader("İki kez birleşen aileler")
st.caption("Tam olarak iki gözlenen birleşmesi olan sabit sayı kümeleri. Tek aralık ritim kanıtı değildir.")
if len(rows)>30000:
    st.warning("Bu tarama çok sayıda aile üretebilir ve bellek sınırına ulaşabilir.")
pair_confirm=st.checkbox("Büyük ikili taramayı kabul ediyorum") if len(rows)>30000 else True
if st.button("İkili aileleri tara",disabled=len(rows)<2 or not pair_confirm):
    with st.spinner("İkili aileler hesaplanıyor..."):
        st.session_state["pair_result"]=pair_watch(rows,minimum)
        st.session_state["pair_signature"]=signature
if st.session_state.get("pair_signature")==signature:
    pairs,triples=st.session_state["pair_result"]
    pairs=pairs.copy()
    pairs["ikinci birleşmeden geçen"]=rows[-1][0]-pairs["ikinci"]
    st.metric("Tam iki kez birleşen 10 ve üzeri (seçili alt sınır) aile",len(pairs))
    st.dataframe(pairs.groupby("ortak").size().rename("ikili aile adedi"),use_container_width=True)
    st.dataframe(pairs,hide_index=True,use_container_width=True)
    st.download_button("İkili aileleri CSV indir",pairs.to_csv(index=False).encode("utf-8-sig"),"ikili_aileler.csv")

    st.subheader("Gerçek üçüncü birleşme analizi")
    st.caption("Her benzersiz 10 ve üzeri (seçili alt sınır) ailenin ilk üç gerçek birleşmesi kullanılır. Negatif sapma erken, pozitif sapma geç birleşmedir.")
    st.metric("En az üç kez birleşen benzersiz aile",len(triples))
    st.dataframe(triples.groupby("ortak").size().rename("en az üç birleşme"),use_container_width=True)
    st.dataframe(triples,hide_index=True,use_container_width=True)
    st.download_button("Üçüncü birleşme CSV indir",triples.to_csv(index=False).encode("utf-8-sig"),"ucuncu_birlesme.csv")
    if not triples.empty:
        st.write("Gerçek aralık dağılımı")
        st.dataframe(triples[["ilk aralık","ikinci aralık","sapma","oran %"]].describe(),use_container_width=True)
        st.write("Mutlak aralık farkı toleransları (betimsel, tahmin testi değil)")
        st.dataframe(pd.DataFrame([{"tolerans":t,"aile":int((triples["sapma"].abs()<=t).sum()),"oran %":100*(triples["sapma"].abs()<=t).mean()} for t in [6,12,24,36,72]]),hide_index=True)
    from math import comb
    q=comb(70,10)/comb(80,20)
    st.caption(f"Bağımsız eşit olasılıklı çekilişte sabit 10 sayının tek çekilişte birleşme olasılığı: {q:.3g}. Gözlenen üçlülerin seçilim yanlılığı ve eksik arşiv nedeniyle bu tablo tek başına rastgelelik testi değildir.")
    missing=rows[-1][0]-rows[0][0]+1-len(rows)
    if missing: st.warning(f"Arşivde {missing} çekiliş numarası eksik; birleşme sayıları ve aralıklar eksik gözlem içerebilir.")
