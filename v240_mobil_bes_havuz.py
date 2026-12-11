# -*- coding: utf-8 -*-
"""V240: mobile-friendly fixed 4x4 grids, side-by-side draws, 72-draw pools."""
from collections import Counter
from pathlib import Path
import streamlit as st
import streamlit.components.v1 as components
from v11_arastirma import read_draws
from github_kalici_kayit import read_remote, save_draws

st.set_page_config(page_title="V240 Bes Havuz",layout="wide",initial_sidebar_state="collapsed")
st.title("V243 TEST | 5 x 16 havuz")
st.info("Test dalı: kayıtlar yalnızca test dalına gider. Bu pano para yatırmadan ölçüm içindir.")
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
            from v242_kalici_tecrube import save_experiences
            saved_draws,saved_bad=read_draws(raw)
            if saved_bad:
                raise ValueError(f"Arşivde {len(saved_bad)} hatalı satır var.")
            targets=[int(line.split(";")[0]) for line in parsed]
            result=save_experiences(saved_draws,targets)
            st.session_state["_memory_notice"]=(len(result["created"]),len(result["existing"]))
            st.session_state.added_draw_lines={}
            st.session_state["_save_notice"]=f"{len(parsed)} çekiliş GitHub'a kalıcı kaydedildi."
            st.session_state["_clear_single_after_save" if single_add else "_clear_bulk_after_save"]=True
            st.rerun()
        except Exception as exc:
            st.error(f"Çekiliş arşivi veya V242 tecrübe kaydı tamamlanamadı: {exc}")
            st.warning("Çekiliş arşive yazılmış olabilir. Eksik tecrübeleri tamamla düğmesiyle yeniden dene.")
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
if st.session_state.pop("_memory_notice",None) is not None:
    st.success("V242: Her çekilişin 80 sayı, 190 ikili ve 1140 üçlü tecrübesi ayrı GitHub dosyasına kaydedildi.")
if draws and st.button("Son 12 çekilişin eksik V242 hafıza kayıtlarını tamamla"):
    try:
        from v242_kalici_tecrube import save_experiences
        result=save_experiences(draws,[int(d["no"]) for d in draws[-12:] if d!=draws[0]])
        st.success(f"V242 hafıza: {len(result['created'])} yeni, {len(result['existing'])} zaten kayıtlı.")
    except Exception as exc:
        st.error(f"V242 hafıza tamamlama başarısız: {exc}")
st.metric("Yeni arşivde kayıtlı çekiliş",len(draws))

def test_journal_panel(history, prediction):
    from datetime import timezone
    from tahmin_kayit_v241 import journal_label, live_scored, next_draw_time, sync_journal
    journal = sync_journal(history, prediction)
    model = prediction.get("model", "V241")
    latest = history[-1]
    target = int(latest["no"]) + 1
    deadline = next_draw_time(latest)
    active = next((e for e in journal if e["target_no"] == target), None)
    now = datetime.now(timezone.utc)
    if active:
        st.caption(f"Hedef {target}: {journal_label(active, now)}")
        if active.get("model") == model:
            for key, label in (("pink", "🩷 Pembe"), ("yellow", "💛 Sarı"), ("random", "Rastgele")):
                st.write(f"**{label}:** " + " · ".join(f"{n:02d}" for n in active[key]))
        else:
            st.caption(f"Bu hedef daha önce {active.get('model')} ile kilitlenmiş. Üzerine yazılmaz.")
    elif deadline is None or now >= deadline:
        st.warning(f"Hedef {target}: SONUÇ EKSİK. Çekiliş saati geçtiyse yeni kolon kilitlenmez.")
    else:
        st.warning(f"Hedef {target}: doğrulanmış kayıt yok.")
    scored = live_scored(journal, model)
    st.write(f"**Canlı test: {len(scored)} puanlı, doğrulanmış kayıt.** Rastgele beklenen: 2,50/10.")
    if scored:
        means = [sum(e[f"{key}_hits"] for e in scored) / len(scored) for key in ("pink","yellow","random")]
        st.write(f"Pembe {means[0]:.2f}/10 · Sarı {means[1]:.2f}/10 · Rastgele {means[2]:.2f}/10")
    if scored:
        from collections import Counter
        usable = [e for e in scored if "selection_context" in e]
        details = []
        for color, label in (("pink", "Pembe"), ("yellow", "Sarı")):
            hits = Counter(x["band"] for e in usable for x in e.get(f"{color}_hit_features", []))
            selected = Counter(e["selection_context"][str(n)]["band"] for e in usable for n in e[color])
            for band in range(1, 9):
                details.append({"Kolon":label, "Bant":f"{10*band-9}–{10*band}",
                                "Seçim":selected[band], "İsabet":hits[band]})
        with st.expander("Pembe ve sarı isabet hafızası"):
            st.caption("Yalnız doğrulanmış testler. İsabet sayısı, o banttan kaç sayı seçildiğiyle birlikte gösterilir.")
            st.dataframe(details,hide_index=True,use_container_width=True)
            recent = usable[-1] if usable else None
            if recent:
                st.caption(f"Son doğrulanmış hedef: {recent['target_no']}. Özellikler çekiliş öncesinden.")
                st.dataframe([dict(x, kolon=label) for key,label in (("pink","Pembe"),("yellow","Sarı"))
                              for x in recent.get(f"{key}_hit_features",[])],hide_index=True,use_container_width=True)
    if journal:
        with st.expander("Test günlüğü"):
            st.dataframe([{"Hedef":e["target_no"], "Model":e["model"], "Durum":journal_label(e, now),
                           "Pembe":e.get("pink_hits"), "Sarı":e.get("yellow_hits"),
                           "Rastgele":e.get("random_hits")} for e in reversed(journal[-50:])],
                         hide_index=True, use_container_width=True)


def live_brain(history):
    """V242: experience-informed coupons; strictly past-only predictions."""
    from v242_kolon_motoru import forecast, backtest, EXPERTS
    if not history:
        return
    st.divider()
    st.subheader("🧠 V242 · Gerçek 20 sayıdan öğrenen kolon motoru")
    st.caption("V241 sekiz stratejisi ile V242 son 3/6/12/36/72 çekiliş ve ikili/üçlü ilişkileri birleştirilir. Sonuç bilinmeden kolon üretilir; başarı garantisi yoktur.")
    model_choice=st.radio("Kolon motoru",["V243 · Uyarlanabilir yapay zekâ","V242 · Önceki motor"],horizontal=True)
    if model_choice.startswith("V243"):
        from v243_yapay_zeka_beyni import forecast as ai_forecast, backtest as ai_backtest
        result=ai_forecast(history)
        st.caption(f"Model: V243 · Önceki {result['tested']} çekiliş üzerinden uyarlama · 8 uzman.")
        st.dataframe([{"Uzman":k,"Ağırlık":round(v,4),"Geçmiş performans farkı":round(result["skill"][k],4)}
                      for k,v in result["weights"].items()],hide_index=True,use_container_width=True)
        if len(history)>=26:
            trials=ai_backtest(history,window=12)
            if trials:
                st.write(f"**V243 geçmişe dönük test ({len(trials)} hedef):** Pembe {sum(x['pink_hits'] for x in trials)/len(trials):.2f}/10 · Sarı {sum(x['yellow_hits'] for x in trials)/len(trials):.2f}/10")
                st.caption("Bunlar sonradan hesaplanmış simülasyonlardır; önceden oynanmış kupon değildir. Rastgele beklenti 2,50/10.")
        with st.expander("V243 · Tüm arşivi sırayla sınama"):
            st.caption("İlk 24 çekiliş eğitim başlangıcıdır. Sonraki tüm hedefler geçmiş verilerle ayrı ayrı test edilir. Uzun arşivlerde işlem zaman alabilir.")
            if st.button("Tüm geçmiş için kronolojik testi başlat",key="v243_full_test"):
                with st.spinner("Geçmiş çekilişler sırayla değerlendiriliyor..."):
                    all_trials=ai_backtest(history,window=len(history))
                if all_trials:
                    st.success(f"{len(all_trials)} çekiliş sınandı.")
                    st.write(f"Pembe: {sum(t['pink_hits'] for t in all_trials)/len(all_trials):.3f}/10 · Sarı: {sum(t['yellow_hits'] for t in all_trials)/len(all_trials):.3f}/10 · Rastgele beklenen: 2.500/10")
                    import pandas as pd
                    st.download_button("V243 tam test sonuçlarını CSV indir",
                        pd.DataFrame(all_trials).to_csv(index=False).encode("utf-8-sig"),
                        "v243_tam_kronolojik_test.csv",mime="text/csv")
        try:
            test_journal_panel(history, result)
        except Exception as exc:
            st.error(f"V243 tahmini kalıcı kaydedilemedi: {exc}")
        return
    result=forecast(history)
    pink=result["pink"];yellow=result["yellow"]
    latest=history[-1]
    # Persist the next forecast BEFORE its result exists; never fabricate historical logs.
    try:
        test_journal_panel(history, result)
    except Exception as exc:
        st.error(f"Kalıcı tahmin günlüğü kaydedilemedi: {exc}")
        st.caption("Bu durumda ekrandaki tahmin kalıcı olarak kayıt altına alınmış sayılmaz.")
    st.write("**Son kayıt:**",latest["no"],latest["dt"]," · **Veri:**",len(history),"çekiliş")
    st.write("**Pembe havuz dağılımı:**"," · ".join(f"H{i+1}: {result['quota'][i]}" for i in range(5)))
    st.markdown("**🩷 Pembe (hesaplanan, kayıt değil):** "+" · ".join(f"{n:02d}" for n in pink))
    st.markdown("**💛 Sarı (hesaplanan, kayıt değil):** "+" · ".join(f"{n:02d}" for n in yellow))
    st.caption(f"İki kolonun ortak sayısı: {len(set(pink)&set(yellow))}/10 · İki farklı strateji.")
    if len(history)>1:
        previous=forecast(history[:-1])
        actual=set(latest["nums"])
        st.markdown("### Önceki kolonların gerçek isabetleri")
        st.caption(f"{history[-2]['no']} sonrası tahmin → {latest['no']} sonucu. Yeşil = isabet, kırmızı = çıkmadı.")
        for label,numbers in (("🩷 Pembe",previous["pink"]),("💛 Sarı",previous["yellow"])):
            hits=set(numbers)&actual
            st.markdown(f"**{label}: {len(hits)}/10 isabet**")
            html="".join(
                f'<span style="display:inline-block;min-width:38px;text-align:center;margin:3px;padding:8px 5px;border-radius:8px;border:2px solid {"#16a34a" if n in hits else "#b91c1c"};background:{"#14532d" if n in hits else "#3f1717"};color:white;font-weight:700">{n:02d}{" ✓" if n in hits else ""}</span>'
                for n in numbers
            )
            st.markdown(html,unsafe_allow_html=True)
        st.caption("Bu geçmiş kolonlar yeni V242 algoritmasıyla yeniden hesaplanmıştır; çekilişten önce kaydedilmiş gerçek kuponlar olarak sunulmaz.")
    if len(history)>=15:
        tests=backtest(history,60)
        if tests:
            avp=sum(x for x,_ in tests)/len(tests)
            avy=sum(y for _,y in tests)/len(tests)
            st.write(f"**İleri yürüyen geriye dönük test ({len(tests)} çekiliş):** Pembe {avp:.2f}/10 · Sarı {avy:.2f}/10")
            st.caption("Rastgele beklenen isabet 2,50/10. Bu geçmiş simülasyondur, gelecekteki üstünlüğün kanıtı değildir.")
    with st.expander("Beynin öğrendiği strateji ağırlıkları"):
        st.dataframe([{"Strateji":name,"Geçmiş ortalama":round(result["means"][i],3),
                       "Öğrenilen ağırlık":round(result["weights"][i],3)}
                      for i,name in enumerate(EXPERTS)],hide_index=True,use_container_width=True)
    with st.expander("80 sayı · makro/mikro puanlar"):
        st.dataframe([{"Sayı":n,"Havuz":result["loc"][n]+1,
                       "G":result["daily"][n],"72Ç":result["c72"][n],
                       "Son 12":result["c12"][n],"Son 3":result["c3"][n],
                       "Aile":n%10,"Puan":round(result["score"][n],4)}
                      for n in sorted(result["score"],key=result["score"].get,reverse=True)],
                     hide_index=True,use_container_width=True)
    st.warning("Öğrenme geçmiş performansı ölçer; bağımsız rastgele çekilişlerde kalıcı tahmin avantajı oluşmayabilir.")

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
    # Rebuild only at the first draw of each hour; hold the same pools for all 12.
    hour=draws[i]["dt"][:13]
    first=i
    while first>0 and draws[first-1]["dt"][:13]==hour:
        first-=1
    freq=Counter(n for d in draws[max(0,first-72):first] for n in d["nums"])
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
# Only truly pre-saved coupons are shown as actual predictions.
saved_coupons={}
try:
    from tahmin_kayit_v241 import read_display_journal
    entries=read_display_journal()
    for e in entries:
        if e.get("status")=="scored":
            saved_coupons[int(e["target_no"])]=e
except Exception as exc:
    st.warning(f"Kaydedilmiş kolonlar okunamadı: {exc}")
# For missing journal entries, reconstruct a clearly labelled historical simulation.
# Never present these as predictions saved before the actual draw.
from v243_yapay_zeka_beyni import forecast as historical_forecast
for idx in (j-1,j):
    target=int(draws[idx]["no"])
    if target not in saved_coupons and idx>=1:
        try:
            reconstructed=historical_forecast(draws[:idx])
            saved_coupons[target]=dict(pink=reconstructed["pink"],
                                      yellow=reconstructed["yellow"],
                                      simulated=True)
        except Exception as exc:
            st.warning(f"{target} için geçmiş simülasyon hesaplanamadı: {exc}")
st.caption("Çerçeveler her çekilişte gösterilir. Kilit zamanı doğrulanmayan veya yeniden üretilen kolonlar canlı başarıya dahil edilmez; gerçek önceden yapılmış tahmin sayılmaz.")
names=["Cok sicak","Sicak","Ilik","Soguk","Cok soguk"]
from tahmin_kayit_v241 import real_transition
transition = real_transition(draws[j-1], draws[j])
if transition is None:
    st.caption("İki sonuç ardışık doğrulanmadığı için geçiş özeti yok.")
else:
    st.caption(f"Gerçek 20 sayı · {draws[j-1]['no']} → {draws[j]['no']} · "
               f"{len(transition['retained'])} tekrar, {len(transition['arrived'])} yeni.")
    with st.expander("Gerçek 20 sayı: kalan, çıkan ve yeni gelen"):
        for key, label in (("retained","Kalan"),("departed","Çıkan"),("arrived","Yeni gelen")):
            st.write(f"**{label}:** " + " · ".join(f"{n:02d}" for n in transition[key]))
def render(idx,other):
    d=draws[idx];actual=set(d["nums"]);otheractual=set(draws[other]["nums"])
    pools,loc=pools_by_index[idx];otherloc=pools_by_index[other][1]
    g,f=daycounters[idx]
    saved=saved_coupons.get(int(d["no"]))
    pink=set(saved.get("pink",[])) if saved else set()
    yellow=set(saved.get("yellow",[])) if saved else set()
    out=[f'<div class="panel"><h3>{d["no"]} · {d["dt"][11:16]}</h3><p class="date">{d["day"]}</p>']
    if saved:
        from tahmin_kayit_v241 import journal_label
        kind="GERİYE DÖNÜK TEST" if saved.get("simulated") else journal_label(saved)
        out.append(f'<p class="scores">{kind} · 🩷 Pembe {len(pink & actual)}/10 · 💛 Sarı {len(yellow & actual)}/10</p>')
    else:
        out.append('<p class="scores">Kolon verisi bulunamadı.</p>')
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
            if n in pink:cls+=" pink"
            if n in yellow:cls+=" yellow"
            if n in pink and n in yellow:cls+=" both"
            check=" ✓" if hit and (n in pink or n in yellow) else ""
            out.append(f'<div class="cell{cls}"><strong>{n:02d}{check}<span class="arrow">{arrow}</span></strong>'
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
.cell.pink{border:5px solid #ff66b8}
.cell.yellow{border:5px solid #ffd21f}
.cell.both{border:5px solid #ff66b8;outline:3px solid #ffd21f;outline-offset:-9px}
.scores{font-size:12px;font-weight:700;margin:3px 0 8px;color:#e5e7eb}
.legend{font-size:12px;color:#d1d5db;margin:14px 0 0}
@media(min-width:750px){.wrap{gap:24px}.cells{gap:5px}.cell{min-height:68px}}
</style>
"""
body=css+'<div class="wrap">'+render(j-1,j)+render(j,j-1)+'</div>'
body+='<p class="legend">Yeşil: çıkan 20 · Pembe çerçeve: pembe kolon · Sarı çerçeve: sarı kolon · ✓: isabet · Kırmızı: iki çekilişte ortak · Mavi: havuz değişimi.</p>'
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
