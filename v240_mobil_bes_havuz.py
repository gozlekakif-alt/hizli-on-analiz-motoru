# -*- coding: utf-8 -*-
"""V240: mobile-friendly fixed 4x4 grids, side-by-side draws, 72-draw pools."""
from collections import Counter
from pathlib import Path
import streamlit as st
import streamlit.components.v1 as components
from v11_arastirma import read_draws
from github_kalici_kayit import read_remote, save_draws

st.set_page_config(page_title="V240 Bes Havuz",layout="wide",initial_sidebar_state="collapsed")
st.title("V240 | 5 x 16 havuz - yan yana")
st.caption("H1 cok sicak → H5 cok soguk. Her havuz 4x4. G: gun icinde; 72C: son 72 cekilis. Her iki sayac ekrandaki sonucu icerir.")
up=st.file_uploader("Yeni veri TXT yukle (istege bagli)",type=["txt"])
p=Path(__file__).with_name("veri.txt")
if up: raw=up.getvalue().decode("utf-8-sig")
elif st.secrets.get("GITHUB_TOKEN", ""):
    try: raw,_=read_remote()
    except Exception as exc:
        st.error(f"GitHub verisi okunamadı: {exc}");st.stop()
else: raw=""


import re
from datetime import datetime

def parse_pasted(text):
    pattern=r"Çekiliş\s*no\s*:\s*(\d+)\s*\n\s*(\d{2}\.\d{2}\.\d{4})\s*[-–]\s*(\d{2}:\d{2})"
    matches=list(re.finditer(pattern,text,re.I))
    if not matches:
        return [],["Çekiliş no: ve tarih/saat bulunamadı."]
    parsed=[];errors=[]
    for k,m in enumerate(matches):
        segment=text[m.end():matches[k+1].start() if k+1<len(matches) else len(text)]
        segment=re.sub(r"(?im)^\s*Detaylar\s*$","",segment)
        tokens=re.findall(r"\d+",segment)
        no=m.group(1);when=m.group(2)+" "+m.group(3)
        if len(tokens)!=20:
            errors.append(f"{no}: 20 yerine {len(tokens)} sayı bulundu.")
            continue
        nums=[int(t) for t in tokens]
        if len(set(nums))!=20 or not all(1<=n<=80 for n in nums):
            errors.append(f"{no}: Sayılar benzersiz ve 1–80 arasında olmalı.")
            continue
        try: datetime.strptime(when,"%d.%m.%Y %H:%M")
        except ValueError:
            errors.append(f"{no}: Geçersiz tarih.")
            continue
        parsed.append(f"{no};{when};"+",".join(map(str,sorted(nums))))
    return parsed,errors

st.subheader("Yeni çekiliş ekleme")
st.caption("İki bölümden birine Milli Piyango metnini aynen yapıştır. 'Detaylar' satırları otomatik temizlenir.")
if "added_draw_lines" not in st.session_state:
    st.session_state.added_draw_lines={}
# Clear the relevant input before widgets are created on the next rerun.
if st.session_state.pop("_clear_single_after_save",False):
    st.session_state["single_input"]=""
if st.session_state.pop("_clear_bulk_after_save",False):
    st.session_state["bulk_input"]=""
tab_one,tab_twelve=st.tabs(["Tek çekiliş yükle","12 çekiliş / toplu yükle"])
with tab_one:
    single_text=st.text_area("Tek çekilişi yapıştır",height=210,key="single_input",
        placeholder="Çekiliş no:74700\n11.12.2026-10:12\n1\n3\n...")
    single_add=st.button("Tek çekilişi kontrol et ve ekle",type="primary",key="single_add")
with tab_twelve:
    bulk_text=st.text_area("12 çekilişi yapıştır (en yeniden en eskiye olabilir)",height=290,key="bulk_input",
        placeholder="Çekiliş no:74697\n11.12.2026-09:57\n1\n...\nDetaylar\nÇekiliş no:74696...")
    bulk_add=st.button("12 çekilişi kontrol et ve ekle",type="primary",key="bulk_add")
if single_add or bulk_add:
    parsed,errors=parse_pasted(single_text if single_add else bulk_text)
    if single_add and len(parsed)!=1:errors.append("Tek çekiliş bölümüne tam bir çekiliş gir.")
    if bulk_add and len(parsed)!=12:errors.append("Toplu bölümde tam 12 geçerli çekiliş olmalı.")
    if errors:
        for e in errors:st.error(e)
    else:
        old=st.session_state.added_draw_lines
        for line in parsed:old[line.split(";")[0]]=line
        try:
            raw=save_draws({line.split(";")[0]:line for line in parsed})
            st.session_state.added_draw_lines={}
            st.session_state["_save_notice"]=f"{len(parsed)} çekiliş GitHub'a kalıcı kaydedildi."
            st.session_state["_clear_single_after_save" if single_add else "_clear_bulk_after_save"]=True
            st.rerun()
        except Exception as exc:
            st.error(f"GitHub kaydı yapılamadı: {exc}")
if st.session_state.pop("_save_notice",None):
    st.success("Çekilişler GitHub'a kaydedildi. Giriş kutusu temizlendi; yeni kayıt yapıştırabilirsin.")
if st.session_state.added_draw_lines:
    st.warning(f"GitHub kaydı bekleyen, bu oturumda eklenen: {len(st.session_state.added_draw_lines)} çekiliş. Uygulama yenilenirse kayıtlar kaybolabilir; birleşik TXT'yi indir.")
    if st.button("Bu oturumdaki ek kayıtları temizle"):
        st.session_state.added_draw_lines={}
        st.rerun()

base_draws,base_bad=read_draws(raw)
combined={str(d["no"]):f'{d["no"]};'+datetime.fromisoformat(d["dt"]).strftime("%d.%m.%Y %H:%M")+';'+",".join(map(str,d["nums"])) for d in base_draws}
combined.update(st.session_state.added_draw_lines)
raw="\n".join(combined.values())
draws,bad=read_draws(raw)
if st.session_state.added_draw_lines:
    st.download_button("Birleşik tüm çekilişleri TXT indir",raw.encode("utf-8-sig"),
        "veri_guncel.txt",mime="text/plain")

if bad:st.warning(f"Hatali satir sayisi: {len(bad)}")
st.metric("Yeni arşivde kayıtlı çekiliş",len(draws))

def live_brain(history):
    """Walk-forward adaptive pool and number model; no future-draw leakage."""
    if not history:
        return
    st.divider()
    st.subheader("Canlı Analiz Beyni · uyarlamalı havuz modeli")
    st.caption("Sonraki çekiliş için yalnızca geçmiş kullanılır. Model her yeni çekilişte havuz ağırlıklarını yeniden öğrenir.")
    def forecast(past,variant=0):
        from math import exp
        last=past[-72:]
        counts=Counter(n for d in last for n in d["nums"])
        order=sorted(range(1,81),key=lambda n:(-counts[n],n))
        pools=[order[k:k+16] for k in range(0,80,16)]
        loc={n:i for i,p in enumerate(pools) for n in p}
        hour=Counter(n for d in past[-12:] for n in d["nums"])
        short=Counter(n for d in past[-3:] for n in d["nums"])
        prev=set(past[-1]["nums"])
        # For each historical target, form pools from data available BEFORE it.
        # Weight recent observations more; shrink to expected 4 per pool.
        totals=[0.0]*5
        weights=0.0
        for k in range(max(1,len(past)-48),len(past)):
            if k<1:continue
            earlier=past[max(0,k-72):k]
            f=Counter(n for d in earlier for n in d["nums"])
            r=sorted(range(1,81),key=lambda n:(-f[n],n))
            membership={n:i for i in range(5) for n in r[i*16:(i+1)*16]}
            w=0.95**(len(past)-1-k)
            # Learn pool behaviour using pools defined before the target.
            for n in past[k]["nums"]:
                totals[membership[n]]+=w
            weights+=w
        observed=[x/weights if weights else 4.0 for x in totals]
        strength=min(0.65,weights/(weights+25.0))
        expected=[4.0+strength*(x-4.0) for x in observed]
        # Convert expected 20-number distribution to 10-column quotas.
        rawquota=[x/2 for x in expected]
        quota=[max(1,int(x)) for x in rawquota]
        while sum(quota)<10:
            i=max(range(5),key=lambda h:(rawquota[h]-quota[h],-h))
            quota[i]+=1
        while sum(quota)>10:
            i=max((h for h in range(5) if quota[h]>1),key=lambda h:(quota[h]-rawquota[h],-h))
            quota[i]-=1
        # Within-pool selection: 72, 12, 3, day and last-draw continuity.
        day=past[-1]["day"]
        daydraws=[d for d in past if d["day"]==day]
        daily=Counter(n for d in daydraws for n in d["nums"])
        scores={}
        for n in range(1,81):
            long=(counts[n]+2)/(len(last)+8)
            h=(hour[n]+2)/(min(len(past),12)+8)
            s=(short[n]+1)/(min(len(past),3)+4)
            g=(daily[n]+2)/(len(daydraws)+8)
            repeat=(1 if n in prev else 0)
            scores[n]=.35*long+.32*h+.20*s+.13*g + (.006 if variant==1 else -.006)*repeat
        chosen=[]
        for i,pool in enumerate(pools):
            ranked=sorted(pool,key=lambda n:(-scores[n],n))
            if variant==1:
                ranked=sorted(pool,key=lambda n:(-scores[n]+(.009 if n%2 else 0),n))
            chosen+=ranked[:quota[i]]
        return sorted(chosen),quota,expected,pools,loc,scores
    pink,quotas,expect,pools,loc,scores=forecast(history,0)
    yellow,_,_,_,_,_=forecast(history,1)
    latest=history[-1]
    st.write("**Son kayıt:**",latest["no"],latest["dt"]," · **Veri:**",len(history),"çekiliş")
    st.write("**Öğrenilen havuz beklentisi (20 sayı):**"," · ".join(f"H{i+1}: {expect[i]:.2f}" for i in range(5)))
    st.write("**10'lu kolon havuz dağılımı:**"," · ".join(f"H{i+1}: {quotas[i]}" for i in range(5)))
    st.write("**Pembe:**"," · ".join(f"{n:02d}" for n in pink))
    st.write("**Sarı:**"," · ".join(f"{n:02d}" for n in yellow))
    if len(history)>1:
        previous,_,_,_,_,_=forecast(history[:-1],0)
        previous_y,_,_,_,_,_=forecast(history[:-1],1)
        actual=set(latest["nums"])
        st.markdown("### Önceki kolonların gerçek isabetleri")
        st.caption(f"Önceki {history[-2]['no']} numaralı çekilişten sonra hesaplanan kolonlar → {latest['no']} numaralı çekiliş sonucu. Yeşil = isabet, kırmızı = çıkmadı.")
        def show_hits(label, numbers):
            hits=set(numbers)&actual
            st.markdown(f"**{label}: {len(hits)}/10 isabet**")
            html="".join(
                f'<span style="display:inline-block;min-width:38px;text-align:center;margin:3px;padding:8px 5px;border-radius:8px;border:2px solid {"#16a34a" if n in hits else "#b91c1c"};background:{"#14532d" if n in hits else "#3f1717"};color:white;font-weight:700">{n:02d}{" ✓" if n in hits else ""}</span>'
                for n in numbers
            )
            st.markdown(html,unsafe_allow_html=True)
            st.caption("İsabet edenler: "+(", ".join(f"{n:02d}" for n in sorted(hits)) if hits else "Yok"))
        show_hits("🩷 Pembe",previous)
        show_hits("💛 Sarı",previous_y)
        st.caption("Üstteki güncel pembe/sarı kolonlar ise BİR SONRAKİ çekiliş içindir; henüz isabetleri bilinmez.")
    if len(history)>=15:
        tests=[]
        start=max(1,len(history)-60)
        for k in range(start,len(history)):
            p,_,_,_,_,_=forecast(history[:k],0)
            y,_,_,_,_,_=forecast(history[:k],1)
            actual=set(history[k]["nums"])
            tests.append((len(set(p)&actual),len(set(y)&actual)))
        avp=sum(x for x,_ in tests)/len(tests)
        avy=sum(y for _,y in tests)/len(tests)
        st.write(f"**İleri yürüyen test ({len(tests)} çekiliş):** Pembe {avp:.2f}/10 · Sarı {avy:.2f}/10")
        st.caption("Rastgele 10 sayının beklenen isabeti 2,50/10. Üstünde olmak tek başına istatistiksel avantaj kanıtı değildir.")
    with st.expander("80 sayı · makro/mikro puanlar"):
        last72=Counter(n for d in history[-72:] for n in d["nums"])
        last12=Counter(n for d in history[-12:] for n in d["nums"])
        last3=Counter(n for d in history[-3:] for n in d["nums"])
        day=latest["day"]
        daily=Counter(n for d in history if d["day"]==day for n in d["nums"])
        st.dataframe([{"Sayı":n,"Havuz":loc[n]+1,"G":daily[n],"72Ç":last72[n],"Son 12":last12[n],"Son 3":last3[n],"Aile":n%10,"Puan":round(scores[n],4)} for n in sorted(scores,key=scores.get,reverse=True)],hide_index=True,use_container_width=True)
    st.warning("Bu model geçmişten örüntü arar; bağımsız ve rastgele çekilişlerde havuz hareketleri geleceği güvenilir biçimde haber vermeyebilir.")

live_brain(draws)

if len(draws)<74:
    st.info(f"Arşivde {len(draws)} çekiliş var. 72 çekiliş tamamlanana kadar havuzlar mevcut verilerin frekansına göre sıralanır; 72Ç geçici sayımdır. Tam iki çekiliş karşılaştırması için {74-len(draws)} çekiliş daha gerekir.")
    if draws:
        latest=draws[-1]
        daily=Counter(n for d in draws if d["day"]==latest["day"] for n in d["nums"])
        recent=Counter(n for d in draws[-72:] for n in d["nums"])
        rank=sorted(range(1,81),key=lambda n:(-recent[n],n))
        pools=[rank[k:k+16] for k in range(0,80,16)]
        actual=set(latest["nums"])
        st.write("**Son çekiliş:**",latest["no"],latest["dt"])
        st.caption("80 sayının tamamı 5 havuz × 16 kare olarak gösterilir. Her karenin altında G/72Ç bulunur. Yeşil: son çekilişte çıkan.")
        parts=['<style>*{box-sizing:border-box}body{background:#0e1117;color:#fafafa;font-family:system-ui,Arial,sans-serif;margin:0}.pool{margin:0 0 15px}.title{font-weight:700;font-size:15px;margin:5px 0 7px}.grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:5px}.cell{min-width:0;min-height:65px;border-radius:8px;background:#282c34;border:2px solid #424753;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:5px}.hit{background:#137d48;border-color:#32bb78}.num{font-size:19px;font-weight:750}.freq{font-size:12px;color:#e5e7eb}</style>']
        for h,pool in enumerate(pools,1):
            parts.append(f'<div class="pool"><div class="title">H{h} · {["Çok sıcak","Sıcak","Ilık","Soğuk","Çok soğuk"][h-1]} · 16 sayı</div><div class="grid">')
            for n in pool:
                parts.append(f'<div class="cell{" hit" if n in actual else ""}"><div class="num">{n:02d}</div><div class="freq">{daily[n]}/{recent[n]}</div></div>')
            parts.append('</div></div>')
        components.html("".join(parts),height=1900,scrolling=False)
    st.stop()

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
                       f'<small>{g[n]}/{f[n]}</small></div>')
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
