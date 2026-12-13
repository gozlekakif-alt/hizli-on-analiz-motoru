# -*- coding: utf-8 -*-
"""V255: first-six hour profile, last-six pink/yellow forward-only replay."""
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
import math
import pandas as pd
import streamlit as st
from v11_arastirma import read_draws

st.set_page_config(page_title="V255 | 6 Gözlem 6 Tahmin",layout="wide")
st.title("V255 · İlk 6 gözlem / Son 6 pembe-sarı tahmin")
st.page_link("pages/256_Cekilis_Yukle_1_6_12.py",label="Çekiliş yükle: tek tek / 6 / 12",icon="📥")
if st.button("GitHub verilerini yeniden yükle"):
    st.rerun()
st.caption("72 gerçek çekilişlik V247 havuzu: :02 öncesinde hesaplanır ve 12 çekiliş sabit kalır. Yalnızca :32, :37, :42, :47, :52, :57 için 10'ar sayı seçilir.")
upload=st.file_uploader("TXT arşivini yükle",type=["txt"])
if upload:
    raw=upload.getvalue().decode("utf-8-sig")
else:
    try:
        from github_kalici_kayit import read_remote
        raw,_=read_remote()
    except Exception:
        p=Path(__file__).with_name("veri_yeni.txt")
        raw=p.read_text(encoding="utf-8-sig") if p.exists() else ""
draws,bad=read_draws(raw)
if bad:st.warning(f"{len(bad)} geçersiz kayıt dışarıda bırakıldı.")
if len(draws)<72:st.info("En az 72 gerçek çekiliş yükle.");st.stop()
def when(d):return datetime.fromisoformat(d["dt"])
def hour(d):return when(d).strftime("%Y-%m-%d %H")
def slot(d):return when(d).minute
TARGETS=(32,37,42,47,52,57)
FIRST=(2,7,12,17,22,27)
rolling=Counter()
hist=defaultdict(lambda:[0,0])
hist_pool=defaultdict(lambda:[0,0])
hist_num=defaultdict(lambda:[0,0])
hour_draws=defaultdict(dict)
hour_pools={}
audits=[]
profiles=[]
last_hour=None
last_pool=None
last_completed=None
last_hour_draws=None

def smooth(t,weight=80):
    n,h=t
    return (h+weight*.25)/(n+weight)

def get_features(n,pi,ci,earlier,minute):
    first=[earlier[x] for x in FIRST[:3]]
    second=[earlier[x] for x in FIRST[3:]]
    a=sum(n in x for x in first)
    b=sum(n in x for x in second)
    last_seen=max((x for x in earlier if x<minute and n in earlier[x]),default=-1)
    later=sum(n in earlier[x] for x in TARGETS if x<minute and x in earlier)
    return a,b,last_seen,later

def select(pools,earlier,minute):
    items=[]
    for pi,pool in enumerate(pools,1):
        for ci,n in enumerate(pool,1):
            a,b,last_seen,later=get_features(n,pi,ci,earlier,minute)
            # Historical condition score; low-sample shrinkage toward 25%.
            exact=hist[(pi,a,b,minute)]
            group=hist_pool[(pi,a,b)]
            bynum=hist_num[(n,minute)]
            pink=.55*smooth(exact,120)+.30*smooth(group,240)+.15*smooth(bynum,320)
            # Different predeclared feature weights for yellow; not selected using current target.
            yellow=.20*smooth(exact,180)+.40*smooth(group,220)+.40*smooth(bynum,350)
            items.append(dict(n=n,pi=pi,ci=ci,a=a,b=b,last_seen=last_seen,later=later,
                              pink=pink,yellow=yellow))
    pink=sorted(items,key=lambda x:(-x["pink"],x["n"]))[:10]
    yellow=sorted(items,key=lambda x:(-x["yellow"],x["n"]))[:10]
    return pink,yellow,items

for i,d in enumerate(draws):
    h=hour(d)
    m=slot(d)
    if i>=72 and h!=last_hour:
        rank=sorted(range(1,81),key=lambda n:(-rolling[n],n))
        last_pool=[rank[j:j+16] for j in range(0,80,16)]
        last_hour=h
        hour_pools[h]=last_pool
    earlier=hour_draws[h]
    if i>=72 and last_pool is not None and m in TARGETS and all(x in earlier for x in FIRST):
        pink,yellow,items=select(last_pool,earlier,m)
        actual=set(d["nums"])
        pn=tuple(sorted(x["n"] for x in pink))
        yn=tuple(sorted(x["n"] for x in yellow))
        ph=len(actual.intersection(pn));yh=len(actual.intersection(yn))
        audits.append({"Çekiliş":d["no"],"Zaman":d["dt"],"Hedef":m,
                       "Pembe":",".join(map(str,pn)),"Sarı":",".join(map(str,yn)),
                       "Pembe isabet":ph,"Sarı isabet":yh,
                       "İkisi ≥4":int(ph>=4 and yh>=4),
                       "Ortak sayılar":len(set(pn)&set(yn)),
                       "Önceden hesaplandı":True,
                       "Kayıt türü":"Arşivden kronolojik yeniden oynatma"})
        # Learn AFTER predictions were fixed and target outcome evaluated.
        for x in items:
            y=int(x["n"] in actual)
            for k,v in ((hist,(x["pi"],x["a"],x["b"],m)),
                        (hist_pool,(x["pi"],x["a"],x["b"])),
                        (hist_num,(x["n"],m))):
                k[v][0]+=1;k[v][1]+=y
    if i>=72 and m==27 and all(x in earlier for x in FIRST[:5]):
        first=[earlier[x] for x in FIRST[:3]]
        second=[earlier[x] for x in FIRST[3:5]]+[set(d["nums"])]
        profiles.append({"Saat":h,"Havuzlar":last_pool,
                         "İlk 3":first,"İkinci 3":second})
    earlier[m]=set(d["nums"])
    for n in d["nums"]:rolling[n]+=1
    if i>=72:
        for n in draws[i-72]["nums"]:rolling[n]-=1

st.subheader("Kronolojik arşiv testi")
if audits:
    df=pd.DataFrame(audits)
    c1,c2,c3=st.columns(3)
    c1.metric("Test edilen hedef",len(df))
    c2.metric("Pembe ortalama",f'{df["Pembe isabet"].mean():.3f}/10')
    c3.metric("Sarı ortalama",f'{df["Sarı isabet"].mean():.3f}/10')
    st.caption("Rastgele 10 sayının teorik ortalaması 2,5. Bunlar gerçek zamanda saklanmış kuponlar DEĞİL; dosyadan kronolojik yeniden oluşturulmuş, hedef sonucu önceden kullanılmadan hesaplanmış geriye dönük testlerdir.")
    st.dataframe(df.tail(120).iloc[::-1],hide_index=True,use_container_width=True)
    st.download_button("Kronolojik tahmin ve isabet kayıtlarını indir",df.to_csv(index=False).encode("utf-8-sig"),
                       "v255_kronolojik_test.csv","text/csv")
else:
    st.info("İlk altısı eksiksiz tamamlanmış, son altısı bulunan bir saat henüz yok.")

st.subheader("Son tamamlanan ilk 6 çekilişin saat profili")
if profiles:
    p=profiles[-1]
    st.write("Saat:",p["Saat"])
    st.write("Havuzlar :02 öncesi son 72 çekilişle oluşturulmuştur.")
    rows=[]
    for pi,pool in enumerate(p["Havuzlar"],1):
        for ci,n in enumerate(pool,1):
            a=sum(n in s for s in p["İlk 3"])
            b=sum(n in s for s in p["İkinci 3"])
            rows.append({"Sayı":n,"Havuz":f"H{pi}","Hücre":ci,"İlk 3":f"{a}/3",
                         "İkinci 3":f"{b}/3","Toplam":a+b,"Davranış":f"{a}/3 → {b}/3"})
    prof=pd.DataFrame(rows)
    st.dataframe(prof,hide_index=True,use_container_width=True)
    st.download_button("80 sayının saat profilini indir",prof.to_csv(index=False).encode("utf-8-sig"),
                       "v255_saat_profili.csv","text/csv")
    st.subheader("Havuzların ilk 3 / ikinci 3 davranışı")
    st.dataframe(prof.groupby("Havuz",as_index=False)["Toplam"].sum(),hide_index=True,use_container_width=True)
else:st.info("İlk 6 çekilişi tamamlanmış saat yok.")

st.subheader("Son yüklenen veriden sonraki uygun hedef")
last=draws[-1]
h=hour(last)
earlier=hour_draws[h]
m=slot(last)
next_m=next((x for x in TARGETS if x>m),None)
if next_m is not None and all(x in earlier for x in FIRST) and h in hour_pools:
    pink,yellow,_=select(hour_pools[h],earlier,next_m)
    st.write(f"**{h}:{next_m:02d}** için yalnızca geçmiş verilerle üretilmiş adaylar:")
    c1,c2=st.columns(2)
    c1.markdown("**🩷 Pembe:** "+", ".join(str(x["n"]) for x in sorted(pink,key=lambda x:x["n"])))
    c2.markdown("**💛 Sarı:** "+", ".join(str(x["n"]) for x in sorted(yellow,key=lambda x:x["n"])))
    st.warning("Bu adaylar ekranda hesaplanır; sunucu tarafında kalıcı olarak kilitlenmiş gerçek-zamanlı kupon kaydı DEĞİLDİR. Oynanmadan önce tarih/saat ve sayıların ayrıca kalıcı kaydı gerekir.")
else:
    st.info("Yeni saatin ilk 6 çekilişi tamamlandığında, :32 hedefi için kolon üretilecek. :57 sonrasında kupon yok.")

st.subheader("İstatistik hafızası")
stat=[]
for (pi,a,b,m),(n,s) in sorted(hist.items()):
    stat.append({"Havuz":f"H{pi}","İlk 3":f"{a}/3","İkinci 3":f"{b}/3",
                 "Hedef":m,"Gözlem":n,"İsabet":s,"İsabet %":round(100*s/n,2),
                 "Beklenen %":25,"Fark puan":round(100*s/n-25,2)})
if stat:
    sdf=pd.DataFrame(stat)
    st.dataframe(sdf,hide_index=True,use_container_width=True)
    st.download_button("Öğrenme istatistiklerini indir",sdf.to_csv(index=False).encode("utf-8-sig"),
                       "v255_istatistik_hafizasi.csv","text/csv")
st.caption("Aynı TXT tekrar yüklenirse sayaçlar ikiye katlanmaz: hafıza geçmiş sonuçlardan yeniden kurulur. Ayrı kalıcı tahmin defteri ve ileri dönem kör test entegrasyonu henüz yapılmamıştır. Geçmiş örüntüler gelecekte avantaj garantilemez.")
