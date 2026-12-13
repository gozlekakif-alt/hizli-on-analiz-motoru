# -*- coding: utf-8 -*-
"""V254: V247 hourly 72-draw pools + 3/3 pattern statistical memory."""
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
import pandas as pd
import streamlit as st
from v11_arastirma import read_draws

st.set_page_config(page_title="V254 | Üçlü İstatistik Hafızası",layout="wide")
st.title("V254 · 72 çekiliş canlı havuz + 3/3 istatistik hafızası")
st.caption("Havuzlar her saatin :02 çekilişinden ÖNCE son 72 gerçek çekilişe göre kurulur; o saatin 12 çekilişinde sabittir. Sonuçlar ileriye dönük öğrenilir.")
upload=st.file_uploader("TXT arşivi yükle",type=["txt"])
if upload:
    raw=upload.getvalue().decode("utf-8-sig")
else:
    try:
        from github_kalici_kayit import read_remote
        raw,_=read_remote()
    except Exception:
        path=Path(__file__).with_name("veri_yeni.txt")
        raw=path.read_text(encoding="utf-8-sig") if path.exists() else ""
draws,bad=read_draws(raw)
if bad: st.warning(f"{len(bad)} geçersiz kayıt atlandı.")
if len(draws)<84: st.info("En az 84 çekiliş gerekli.");st.stop()
def dt(d): return datetime.fromisoformat(d["dt"])
def hkey(d): return dt(d).strftime("%Y-%m-%d %H")
def minute(d): return dt(d).minute
rolling=Counter()
pools=None
active_hour=None
hour_draws=defaultdict(dict)
# Draw results are processed sequentially; a target result is added only after its prediction is stored.
observations=defaultdict(lambda:[0,0])
hour_groups=defaultdict(lambda:[0,0])
predictions=[]
hour_count=0
for i,d in enumerate(draws):
    if i>=72:
        h=hkey(d)
        if h!=active_hour:
            rank=sorted(range(1,81),key=lambda n:(-rolling[n],n))
            pools=[rank[k:k+16] for k in range(0,80,16)]
            active_hour=h
        m=minute(d)
        earlier=hour_draws[h]
        if m in (32,37,42,47,52,57) and all(x in earlier for x in (2,7,12,17,22,27)):
            first=[earlier[x] for x in (2,7,12)]
            second=[earlier[x] for x in (17,22,27)]
            actual=set(d["nums"])
            for pi,pool in enumerate(pools):
                for ci,n in enumerate(pool):
                    a=sum(n in s for s in first)
                    b=sum(n in s for s in second)
                    key=(pi+1,ci+1,a,b,m)
                    pooled=(pi+1,a,b,m)
                    seen,success=observations[key]
                    # Score is based only on earlier occurrences; prior 25% with strength 100.
                    score=(success+25)/(seen+100)
                    predictions.append({"Çekiliş":d["no"],"Saat":h,"Dakika":m,"Havuz":pi+1,
                        "Hücre":ci+1,"Sayı":n,"İlk 3":a,"İkinci 3":b,
                        "Ön tahmin %":round(score*100,3),"Gerçek isabet":int(n in actual),
                        "Önceki örnek":seen})
                    observations[key][0]+=1
                    observations[key][1]+=int(n in actual)
                    hour_groups[pooled][0]+=1
                    hour_groups[pooled][1]+=int(n in actual)
        hour_draws[h][m]=set(d["nums"])
    for n in d["nums"]:rolling[n]+=1
    if i>=72:
        for n in draws[i-72]["nums"]:rolling[n]-=1
if not predictions: st.warning("İlk altısı tamamlanmış ve hedef çekilişi bulunan saat yok.");st.stop()
df=pd.DataFrame(predictions)
st.metric("Önceden puanlanmış sayı-hedef kaydı",len(df))
st.metric("Test edilmiş hedef çekiliş",df["Çekiliş"].nunique())
st.caption("Her kayıt: çekilişten önceki örnek sayısı ve tahmin; sonuçtan sonra 0/1 isabet. Yeni TXT yüklendiğinde geçmişten yeniden oluşturulur. Kaynak TXT kalıcı saklanmalıdır.")
summary=[]
for (p,a,b,m),(n,s) in sorted(hour_groups.items()):
    summary.append({"Havuz":f"H{p}","İlk üçlü":f"{a}/3","İkinci üçlü":f"{b}/3",
        "Hedef dakika":m,"Gözlem":n,"İsabet":s,"İsabet %":round(100*s/n,2),
        "Beklenen":round(n*.25,2),"Fark (puan)":round(100*s/n-25,2)})
st.subheader("5 havuz × 16 üçlü kombinasyon × 6 hedef dakika")
st.dataframe(pd.DataFrame(summary),hide_index=True,use_container_width=True)
st.download_button("İstatistik hafızasını CSV indir",pd.DataFrame(summary).to_csv(index=False).encode("utf-8-sig"),
                   "v254_uculu_istatistik.csv","text/csv")
with st.expander("Çekiliş öncesi tahminler ve gerçek isabetler"):
    st.dataframe(df.tail(800).iloc[::-1],hide_index=True,use_container_width=True)
    st.download_button("Tüm geçmiş tahmin kayıtlarını indir",df.to_csv(index=False).encode("utf-8-sig"),
                       "v254_onceden_kayitli_tahminler.csv","text/csv")
st.warning("Bu oranlar geçmiş gözlemlerdir, gelecek çekilişlerde avantaj kanıtı değildir. Küçük örneklerde oranlar oynaktır. Dosyayı değiştirmeden aynı çekilişler yeniden hesaplanır; tekrar yüklemek gözlem sayısını ikiye katlamaz.")
