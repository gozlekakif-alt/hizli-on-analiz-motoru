# -*- coding: utf-8 -*-
"""V233: 72 cekilislik kayan 5x16 havuz + son hane aile analizi."""
from collections import Counter
from pathlib import Path
import pandas as pd
import streamlit as st
from v11_arastirma import read_draws

POOL_NAMES = ["H1 Sicak", "H2 Ilik", "H3 Notr", "H4 Serin", "H5 Soguk"]
WINDOW = 72

def rank_pools(prior):
    if len(prior) < WINDOW:
        raise ValueError("En az 72 onceki gercek cekilis gerekiyor.")
    freq = Counter(n for d in prior[-WINDOW:] for n in d["nums"])
    # Yuksek frekans once; esitlikte sayi kucukten buyuge.
    ordered = sorted(range(1,81), key=lambda n: (-freq[n],n))
    return [ordered[i*16:(i+1)*16] for i in range(5)],freq

def family_table(pools, drawn=None):
    drawn=set(drawn or [])
    rows=[]
    for family in range(10):
        for hi,pool in enumerate(pools):
            matches=[(j+1,n) for j,n in enumerate(pool) if n%10==family]
            rows.append({"Aile":family,"Havuz":f"H{hi+1}",
                         "Yer sayisi":len(matches),
                         "Hucreler":", ".join(f"{j:02d}:{n:02d}" for j,n in matches),
                         "Cikanlar":", ".join(f"{n:02d}" for _,n in matches if n in drawn),
                         "Isabet":sum(n in drawn for _,n in matches)})
    return pd.DataFrame(rows)

def retrospective(draws, count=100):
    """Her hedef icin sadece oncesindeki 72 cekilisi kullanir."""
    rows=[]
    for i in range(WINDOW,len(draws)):
        prior=draws[:i]
        pools,freq=rank_pools(prior)
        actual=set(draws[i]["nums"])
        fam=Counter(n%10 for n in actual)
        row={"Cekilis":draws[i]["no"],"Tarih":draws[i]["day"]}
        for j,p in enumerate(pools):
            row[f"H{j+1}"]=len(actual.intersection(p))
        for f in range(10):
            row[f"Aile {f}"]=fam[f]
        row["En buyuk aile"]=max(fam.values())
        rows.append(row)
    return pd.DataFrame(rows[-count:])

st.set_page_config(page_title="V233 - 72 Kayan Aile Havuzlari",layout="wide")
st.title("V233 | 72 Cekilislik Kayan 5x16 Havuz")
st.caption("Her hedef icin sadece onceki 72 gercek cekilis kullanilir. 5 havuz x 16 sayi; son hane aileleri 0-9.")
st.info("Bu panel gecmis dagilimlari analiz eder; rastgele cekilislerde tahmin avantajini kanitlamaz.")
default=Path(__file__).with_name("veri.txt")
uploaded=st.file_uploader("Cekilis TXT yukle (veri.txt bicimi: no;GG.AA.YYYY SS:DD;sayi,sayi,...)",type=["txt"])
if uploaded is not None:
    raw=uploaded.getvalue().decode("utf-8-sig")
elif default.exists():
    raw=default.read_text(encoding="utf-8-sig")
else:
    st.error("veri.txt bulunamadi. TXT dosyasi yukle.")
    st.stop()
draws,bad=read_draws(raw)
if bad:
    st.warning(f"{len(bad)} gecersiz satir atlandi.")
if len(draws)<WINDOW:
    st.error("72 cekilis olmadan havuz hesaplanamaz.")
    st.stop()
mode=st.radio("Havuzun hesaplanacagi an",["Sonraki cekilis (son 72 bilinen)","Gecmis hedef (yalnizca hedef oncesi 72)"],horizontal=True)
if mode.startswith("Gecmis"):
    target_idx=st.selectbox("Hedef cekilis",options=list(range(WINDOW,len(draws))),index=max(0,len(draws)-WINDOW-1),
                             format_func=lambda i:f'{draws[i]["no"]} | {draws[i]["day"]} | {draws[i]["dt"]}')
    prior=draws[:target_idx]
    target=draws[target_idx]
    actual=set(target["nums"])
    st.success(f'Hedef {target["no"]} | Gercek cikan 20 yesil renkte')
else:
    prior=draws
    target=None
    actual=set()
    st.success(f'Son kayit: {draws[-1]["no"]} | Sonraki cekilis icin hazir havuz')
pools,freq=rank_pools(prior)
st.caption(f'Havuz hafizasi: {prior[-WINDOW]["no"]} - {prior[-1]["no"]} (72 kayit). Esit frekansta kucuk sayi once.')
for k,pool in enumerate(pools):
    st.subheader(f"{POOL_NAMES[k]} | 16 sayi" + (f" | {len(actual.intersection(pool))} isabet" if target else ""))
    for row in range(4):
        cols=st.columns(4)
        for col,n in zip(cols,pool[row*4:row*4+4]):
            is_hit=n in actual
            with col:
                st.markdown(
                    f'<div style="border:2px solid {"#15803d" if is_hit else "#64748b"};border-radius:9px;'
                    f'padding:8px 3px;text-align:center;background:{"#166534" if is_hit else "transparent"};'
                    f'color:{"white" if is_hit else "inherit"}">'
                    f'<b style="font-size:19px">{n:02d}</b><br>'
                    f'<small>Aile {n%10} | 72C {freq[n]}</small></div>',
                    unsafe_allow_html=True)
st.subheader("10 son hane ailesinin 5 havuzdaki yerleri")
family=family_table(pools,actual)
chosen=st.selectbox("Aile sec",list(range(10)),index=8)
st.dataframe(family[family["Aile"]==chosen],hide_index=True,use_container_width=True)
with st.expander("Butun ailelerin 50 havuz kaydi"):
    st.dataframe(family,hide_index=True,use_container_width=True)
st.download_button("Aile-havuz tablosunu CSV indir",family.to_csv(index=False).encode("utf-8-sig"),
                   file_name="v233_aile_havuz.csv",mime="text/csv")
st.subheader("Kronolojik kor test: gercek gecmis hedefler")
n=st.slider("Son kac hedef",10,min(500,max(10,len(draws)-WINDOW)),min(100,max(10,len(draws)-WINDOW)))
if st.button("72 kayan havuz ile test et",type="primary"):
    result=retrospective(draws,n)
    st.dataframe(result,hide_index=True,use_container_width=True)
    st.download_button("Test CSV indir",result.to_csv(index=False).encode("utf-8-sig"),
                       file_name="v233_kor_test.csv",mime="text/csv")
    st.caption("Havuzlar hedefin kendisi kullanilmadan hesaplandi. Bu tablo bir kupon basarisi iddiasi degildir.")
