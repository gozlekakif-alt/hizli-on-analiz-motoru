# -*- coding: utf-8 -*-
"""V240: mobile-friendly fixed 4x4 grids, side-by-side draws, 72-draw pools."""
from collections import Counter
from pathlib import Path
import streamlit as st
import streamlit.components.v1 as components
from v11_arastirma import read_draws

st.set_page_config(page_title="V240 Bes Havuz",layout="wide",initial_sidebar_state="collapsed")
st.title("V240 | 5 x 16 havuz - yan yana")
st.caption("H1 cok sicak → H5 cok soguk. Her havuz 4x4. G: gun icinde; 72C: son 72 cekilis. Her iki sayac ekrandaki sonucu icerir.")
up=st.file_uploader("Yeni veri TXT yukle (istege bagli)",type=["txt"])
p=Path(__file__).with_name("veri.txt")
if up: raw=up.getvalue().decode("utf-8-sig")
elif p.exists(): raw=p.read_text(encoding="utf-8-sig")
else: st.error("veri.txt bulunamadi");st.stop()
draws,bad=read_draws(raw)
if bad:st.warning(f"Hatali satir sayisi: {len(bad)}")
if len(draws)<74:st.error("En az 74 cekilis gerekli.");st.stop()
def before(i):
    freq=Counter(n for d in draws[i-72:i] for n in d["nums"])
    rank=sorted(range(1,81),key=lambda n:(-freq[n],n))
    pools=[rank[k:k+16] for k in range(0,80,16)]
    loc={n:k for k,pool in enumerate(pools) for n in pool}
    return pools,loc
days=sorted({d["day"] for d in draws[73:]},reverse=True)
day=st.selectbox("Gun sec",days,index=days.index("2026-12-07") if "2026-12-07" in days else 0)
indices=[i for i in range(73,len(draws)) if draws[i]["day"]==day]
j=st.select_slider("Yeni cekilis",options=indices,value=indices[-1],
    format_func=lambda i:f"{draws[i]['no']} - {draws[i]['dt'][11:16]}")
pool_left,loc_left=before(j-1)
pool_right,loc_right=before(j)
pools_by_index={j-1:(pool_left,loc_left),j:(pool_right,loc_right)}
daycounters={}
for idx in (j-1,j):
    d=draws[idx]
    daily=Counter(n for x in draws[:idx+1] if x["day"]==d["day"] for n in x["nums"])
    last72=Counter(n for x in draws[idx-71:idx+1] for n in x["nums"])
    daycounters[idx]=(daily,last72)
names=["Cok sicak","Sicak","Ilik","Soguk","Cok soguk"]
def render(idx,other):
    d=draws[idx];actual=set(d["nums"]);otheractual=set(draws[other]["nums"])
    pools,loc=pools_by_index[idx];otherloc=pools_by_index[other][1]
    g,f=daycounters[idx]
    out=[f'<div class="panel"><h3>{d["no"]} · {d["dt"][11:16]}</h3><p class="date">{d["day"]}</p>']
    for h,pool in enumerate(pools):
        hits=len(actual.intersection(pool))
        out.append(f'<section><div class="head"><b>H{h+1} · {names[h]}</b><span>{hits}/20</span></div><div class="cells">')
        for n in pool:
            hit=n in actual
            repeated=hit and n in otheractual
            moved=loc[n]!=otherloc[n]
            arrow="↑" if loc[n]<otherloc[n] else "↓" if loc[n]>otherloc[n] else "→"
            cls=" hit" if hit else ""
            if repeated:cls+=" repeat"
            elif moved:cls+=" moved"
            out.append(f'<div class="cell{cls}"><strong>{n:02d}<span class="arrow">{arrow}</span></strong>'
                       f'<small>G:{g[n]} / 72Ç:{f[n]}</small></div>')
        out.append("</div></section>")
    out.append("</div>")
    return "".join(out)
css="""
<style>
*{box-sizing:border-box}body{margin:0;background:#080a0c;color:#f8fafc;font-family:system-ui,Arial,sans-serif}
.wrap{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;align-items:start}
.panel{min-width:0}.panel h3{font-size:clamp(12px,2.8vw,19px);margin:2px 0}.date{font-size:11px;color:#9ca3af;margin:0 0 10px}
section{margin:0 0 12px}.head{display:flex;justify-content:space-between;gap:4px;align-items:center;font-size:clamp(11px,2.4vw,16px);padding:4px 0}
.head span{color:#cbd5e1}.cells{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:3px}
.cell{min-width:0;min-height:58px;background:#252629;border:2px solid #30353c;border-radius:6px;display:flex;flex-direction:column;justify-content:center;align-items:center;gap:5px;padding:3px 0}
.cell strong{font-size:clamp(12px,2.7vw,19px);white-space:nowrap}.arrow{font-size:.75em;margin-left:1px;color:#cbd5e1}
.cell small{font-size:clamp(7px,1.55vw,11px);white-space:nowrap;color:#cbd5e1;letter-spacing:-.3px}
.cell.hit{background:#13834a;border-color:#168c55}.cell.repeat{background:#b91c1c;border-color:#ef4444}
.cell.moved{border-color:#38bdf8}
.legend{font-size:12px;color:#d1d5db;margin:14px 0 0}
@media(min-width:750px){.wrap{gap:24px}.cells{gap:5px}.cell{min-height:68px}}
</style>
"""
body=css+'<div class="wrap">'+render(j-1,j)+render(j,j-1)+'</div>'
body+='<p class="legend">Yesil: gercek cikan · Kirmizi: iki cekiliste ortak · Mavi cerceve: havuz degistiren. ↑ daha sicak, ↓ daha soguk, → ayni.</p>'
components.html(body,height=2050,scrolling=True)
st.info("Yeni cekilis secildiginde onceki ve yeni sonuc birlikte degisir. Havuzlar hedef cekilis oncesi olusturulur.")

# Hedef cekilis olusum analizi: yalnizca ONCEKI bilgiyle havuzlar,
# ardindan gercek cikan 20 ve cikmayan 60'in karsilastirmasi.
import pandas as pd
st.divider()
st.subheader("Hedef 20 sayi nasil olustu?")
def build_day_analysis(selected_day):
    candidates=[];summaries=[]
    for i in range(72,len(draws)):
        d=draws[i]
        if d["day"]!=selected_day:continue
        pools,loc=before(i)
        previous_loc=before(i-1)[1] if i>=73 else loc
        pre_freq=Counter(n for x in draws[i-72:i] for n in x["nums"])
        pre_day=Counter(n for x in draws[:i] if x["day"]==selected_day for n in x["nums"])
        actual=set(d["nums"])
        prior_actual=set(draws[i-1]["nums"]) if i else set()
        family_count=Counter(n%10 for n in actual)
        row={"Cekilis":d["no"],"Saat":d["dt"][11:16],
             "Ortak onceki":len(actual&prior_actual)}
        for h,pool in enumerate(pools,1):
            row[f"H{h} gelen"]=len(actual.intersection(pool))
        for fam in range(10):row[f"Aile {fam} gelen"]=family_count[fam]
        summaries.append(row)
        for n in range(1,81):
            old=previous_loc[n];new=loc[n]
            candidates.append({"Cekilis":d["no"],"Saat":d["dt"][11:16],
                "Sayi":n,"Geldi":int(n in actual),"Havuz once":new+1,
                "72C once":pre_freq[n],"G once":pre_day[n],
                "Aile":n%10,"Onceki cekiliste geldi":int(n in prior_actual),
                "Yon":("Yukari" if new<old else "Asagi" if new>old else "Sabit")})
    return pd.DataFrame(summaries),pd.DataFrame(candidates)

summary,all_candidates=build_day_analysis(day)
if not summary.empty:
    chosen=summary[summary["Cekilis"]==draws[j]["no"]]
    if len(chosen):
        r=chosen.iloc[0]
        st.write("**Secilen hedef cekilis:**",int(r["Cekilis"]),
                 "| **Oncekiyle ortak:**",int(r["Ortak onceki"]))
        st.write("**Havuzlardan gelen 20:**"," · ".join(f"H{k}: {int(r[f'H{k} gelen'])}" for k in range(1,6)))
        st.write("**Son hane aileleri:**"," · ".join(f"{k}: {int(r[f'Aile {k} gelen'])}" for k in range(10)))
    st.caption("Analizde havuz, G ve 72C hedef sonuc ONCESINE aittir. Geldi sutunu sadece sonradan kontrol icindir.")
    st.dataframe(summary,hide_index=True,use_container_width=True)
    st.download_button("Gunluk hedef olusum CSV indir",
        summary.to_csv(index=False).encode("utf-8-sig"),
        f"hedef_20_olusum_{day}.csv",mime="text/csv")
    st.download_button("80 sayi: gelen ve gelmeyen CSV indir",
        all_candidates.to_csv(index=False).encode("utf-8-sig"),
        f"hedef_80_aday_{day}.csv",mime="text/csv")
    st.warning("Bu tablolar gozlemseldir; gelecekteki 20 sayiyi onceden bildigimiz anlamina gelmez.")
