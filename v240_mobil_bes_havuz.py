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
st.caption("Tek, 6 veya 12 çekilişi Milli Piyango metninden yapıştır. Detaylar satırları temizlenir.")
if "added_draw_lines" not in st.session_state:
    st.session_state.added_draw_lines={}
# Clear the relevant input before widgets are created on the next rerun.
if st.session_state.pop("_clear_single_after_save",False):
    st.session_state["single_input"]=""
if st.session_state.pop("_clear_six_after_save",False):
    st.session_state["six_input"]=""
if st.session_state.pop("_clear_bulk_after_save",False):
    st.session_state["bulk_input"]=""
tab_one,tab_six,tab_twelve=st.tabs(["Tek çekiliş yükle","6 çekiliş yükle","12 çekiliş / toplu yükle"])
with tab_one:
    single_text=st.text_area("Tek çekilişi yapıştır",height=210,key="single_input",
        placeholder="Çekiliş no:74700\n11.12.2026-10:12\n1\n3\n...")
    single_add=st.button("Tek çekilişi kontrol et ve ekle",type="primary",key="single_add")
with tab_six:
    six_text=st.text_area("6 çekilişi yapıştır (en yeniden en eskiye olabilir)",height=290,key="six_input",
        placeholder="Çekiliş no:74697\\n11.12.2026-09:57\\n1\\n...\\nDetaylar\\nÇekiliş no:74696...")
    six_add=st.button("6 çekilişi kontrol et ve ekle",type="primary",key="six_add")
with tab_twelve:
    bulk_text=st.text_area("12 çekilişi yapıştır (en yeniden en eskiye olabilir)",height=290,key="bulk_input",
        placeholder="Çekiliş no:74697\n11.12.2026-09:57\n1\n...\nDetaylar\nÇekiliş no:74696...")
    bulk_add=st.button("12 çekilişi kontrol et ve ekle",type="primary",key="bulk_add")
if single_add or six_add or bulk_add:
    parsed,errors=parse_pasted(single_text if single_add else six_text if six_add else bulk_text)
    if single_add and len(parsed)!=1:errors.append("Tek çekiliş bölümüne tam bir çekiliş gir.")
    if six_add and len(parsed)!=6:errors.append("6 çekiliş bölümünde tam 6 geçerli çekiliş olmalı.")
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
            # Run the chronological test after archive/memory writes have succeeded.
            # A failed test must never roll back a successfully saved draw.
            if bulk_add or six_add or single_add:
                st.session_state["_auto_batch_targets"]=targets
            st.session_state.added_draw_lines={}
            st.session_state["_save_notice"]=f"{len(parsed)} çekiliş GitHub'a kalıcı kaydedildi."
            st.session_state["_clear_single_after_save" if single_add else "_clear_six_after_save" if six_add else "_clear_bulk_after_save"]=True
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

# The batch test is independent of saving the 12 real draws.
# If interrupted, completed targets remain in GitHub and can be resumed.
if st.session_state.get("_auto_batch_targets"):
    targets=st.session_state["_auto_batch_targets"]
    st.subheader("💙 V243 + V258 · Çekiliş bazında öğrenme")
    st.caption("Her hedef yalnızca önceki çekilişlerle tahmin edilir. Bunlar geçmişe dönük simülasyonlardır, önceden kaydedilmiş kupon değildir.")
    try:
        from v243_toplu_ogrenme import test_batch,blue_evidence
        from v258_saatlik_ogrenme import save_hourly
        source,_=read_remote()
        chronological,_=read_draws(source)
        with st.spinner("12 çekiliş sırayla test ediliyor; ilk işlem uzun sürebilir..."):
            bar=st.progress(0.0)
            trials=test_batch(chronological,targets,progress=bar.progress)
            hourly=save_hourly(chronological,targets)
        st.success("V258 saatlik hafıza: {} yeni, {} mevcut; {} uygun hedef çekiliş.".format(len(hourly["created"]),len(hourly["existing"]),hourly["eligible"]))
        if trials:
            st.success(f"{len(trials)} çekilişin kronolojik testi kaydedildi.")
            st.write(f"🩷 Pembe: {sum(x['pink_hits'] for x in trials)/len(trials):.2f}/10 · 💛 Sarı: {sum(x['yellow_hits'] for x in trials)/len(trials):.2f}/10 · Rastgele beklenti: 2.50/10")
            st.dataframe([{"Çekiliş":x["target_no"],"Pembe":x["pink_hits"],"Sarı":x["yellow_hits"],"Tür":"Geçmiş testi"} for x in trials],hide_index=True,use_container_width=True)
            st.caption(f"Mavi özellik hafızasında {len(blue_evidence(trials))} ayrı havuz/konum/önceki çekiliş örüntüsü karşılaştırıldı. Mavi kolon henüz otomatik üretilmiyor.")
        st.session_state.pop("_auto_batch_targets",None)
    except Exception as exc:
        st.error(f"Arşiv kayıtlı; sıralı test tamamlanamadı: {exc}")
        st.warning("Yeniden denemek için aşağıdaki düğmeyi kullan. Tamamlanan testler GitHub'da korunur.")
        if st.button("Çekiliş öğrenmesini yeniden dene"):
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

st.divider()
st.subheader("İlk 3 ve ilk 6 çekiliş: gelenler / gelmeyenler")
by_hour={}
for d in draws:
    dt=datetime.fromisoformat(d["dt"])
    if dt.minute in (2,7,12,17,22,27):
        by_hour.setdefault(dt.strftime("%Y-%m-%d %H"),{})[dt.minute]=set(d["nums"])
if by_hour:
    hours=sorted(by_hour,reverse=True)
    chosen_hour=st.selectbox("Gözlem yapılacak saat",hours[:72],key="v240_six_hour")
    observed=by_hour[chosen_hour]
    for label,slots in (("İlk 3 çekiliş",(2,7,12)),("İlk 6 çekiliş",(2,7,12,17,22,27))):
        st.markdown("### "+label)
        available=[m for m in slots if m in observed]
        if len(available)!=len(slots):
            st.info(f"{len(available)}/{len(slots)} kayıt var; eksik çekilişler sıfır sayılmadı.")
        counts={n:sum(n in observed[m] for m in available) for n in range(1,81)}
        arrived=[n for n in range(1,81) if counts[n]>0]
        absent=[n for n in range(1,81) if counts[n]==0]
        c1,c2=st.columns(2)
        c1.metric("Gelen farklı sayı",len(arrived))
        c2.metric("Henüz gelmeyen sayı",len(absent))
        st.write("**Gelen:**",", ".join(map(str,arrived)) if arrived else "Yok")
        st.write("**Gelmeyen:**",", ".join(map(str,absent)) if absent else "Yok")
        st.dataframe([{"Sayı":n,"Geliş":counts[n],
                       "İlk 3":sum(n in observed[m] for m in (2,7,12) if m in observed),
                       "İkinci 3":sum(n in observed[m] for m in (17,22,27) if m in observed),
                       "Durum":"Geldi" if counts[n] else "Gelmedi"} for n in range(1,81)],
                     hide_index=True,use_container_width=True,height=280)
        for k in range(len(available)+1):
            group=[n for n in range(1,81) if counts[n]==k]
            if group:
                with st.expander(f"{k} kez gelen {len(group)} sayı",expanded=(k==0)):
                    st.write(", ".join(map(str,group)))
else:
    st.info("İlk altılı saat çekilişleri henüz arşivde yok.")



# V257: First-six -> last-six behaviour, exact first arrival, frozen pool and cell.
st.divider()
st.subheader("V257 · İlk 6 çekilişten son 6 çekilişe sayı yolculuğu")
st.caption("İlk yarı :02–:27, ikinci yarı :32–:57. Her sayı için hangi çekilişte geldiği, ilk geri dönüş zamanı ve saat başında dondurulmuş H1–H5 / hücre konumu.")
OBS=(2,7,12,17,22,27)
LATE=(32,37,42,47,52,57)
chron=sorted(draws,key=lambda d:datetime.fromisoformat(d["dt"]))
by_hour_v257={}
for idx,draw in enumerate(chron):
    when_v=datetime.fromisoformat(draw["dt"])
    hk=when_v.strftime("%Y-%m-%d %H")
    by_hour_v257.setdefault(hk,{})[when_v.minute]=(idx,draw)
candidate_hours=[h for h,records in by_hour_v257.items() if any(m in records for m in OBS)]
if candidate_hours:
    selected_v257=st.selectbox("İncelenecek saat (V257)",sorted(candidate_hours,reverse=True)[:120],key="v257_hour")
    records=by_hour_v257[selected_v257]
    first_available=[m for m in OBS if m in records]
    late_available=[m for m in LATE if m in records]
    if len(first_available)!=6:
        st.warning("İlk altı çekiliş tamamlanmadı: "+", ".join(f":{m:02d}" for m in OBS if m not in records))
    if len(late_available)!=6:
        st.info("İkinci altı çekilişte henüz bulunmayanlar: "+", ".join(f":{m:02d}" for m in LATE if m not in records))
    # Only create a pool if :02 exists and 72 actual draws precede it.
    pools_v=None
    if 2 in records:
        first_idx=records[2][0]
        if first_idx>=72:
            previous=chron[first_idx-72:first_idx]
            # Avoid building 72-draw pool across missing draw numbers.
            prev_ids=[int(d["no"]) for d in previous]
            current_id=int(records[2][1]["no"])
            if all(prev_ids[j]+1==prev_ids[j+1] for j in range(71)) and prev_ids[-1]+1==current_id:
                freq=Counter(n for d in previous for n in d["nums"])
                ranked=sorted(range(1,81),key=lambda n:(-freq[n],n))
                pools_v=[ranked[j:j+16] for j in range(0,80,16)]
            else:
                st.warning("Önceki 72 çekilişte numara boşluğu var; havuz konumu doğrulanmadan gösterilmeyecek.")
        else:
            st.warning("Saat başında havuz oluşturmak için en az 72 önceki çekiliş gerekli.")
    else:
        st.warning(":02 çekilişi bulunmadığı için saatlik sabit havuz belirlenemedi.")
    cell_map={n:(pi+1,ci+1) for pi,pool in enumerate(pools_v or []) for ci,n in enumerate(pool)}
    hitsets={m:set(records[m][1]["nums"]) for m in records}
    rows_v=[]
    for n in range(1,81):
        first_hits=[m for m in OBS if m in hitsets and n in hitsets[m]]
        late_hits=[m for m in LATE if m in hitsets and n in hitsets[m]]
        pool,cell=cell_map.get(n,(None,None))
        rows_v.append({
            "Sayı":n,"İlk 6 geliş":len(first_hits),"İlk 6 dakikalar":", ".join(f":{m:02d}" for m in first_hits) or "—",
            "İlk 3":sum(m in first_hits for m in OBS[:3]),
            "İkinci 3":sum(m in first_hits for m in OBS[3:]),
            "Son 6 geliş":len(late_hits),"Son 6 dakikalar":", ".join(f":{m:02d}" for m in late_hits) or "—",
            "Son 6 ilk görünme":f":{late_hits[0]:02d}" if late_hits else "Henüz yok",
            "Havuz":f"H{pool}" if pool else "Belirsiz",
            "Hücre":cell if cell else "—",
            "Durum":"İlk 6'da yok → son 6'da geldi" if not first_hits and late_hits else
                    "İlk 6'da yok → henüz gelmedi" if not first_hits else
                    "İlk 6'dan devam" if late_hits else "İlk 6'da var → son 6'da henüz yok"
        })
    import pandas as pd
    frame_v=pd.DataFrame(rows_v)
    no_first=[x for x in rows_v if x["İlk 6 geliş"]==0]
    came_later=[x for x in no_first if x["Son 6 geliş"]>0]
    c1,c2,c3=st.columns(3)
    c1.metric("İlk 6'da hiç çıkmayan",len(no_first))
    c2.metric("Son 6'da görünen (ilk 6'da yoktu)",len(came_later))
    c3.metric("Henüz görünmeyen",len(no_first)-len(came_later))
    st.markdown("#### İlk 6'da hiç çıkmayanların ilk geliş zamanı")
    arrival=[]
    for m in LATE:
        members=[x for x in came_later if x["Son 6 ilk görünme"]==f":{m:02d}"]
        arrival.append({"Çekiliş":f":{m:02d}","İlk kez görünen":len(members),
                        "Sayılar":", ".join(str(x["Sayı"]) for x in members) or "—",
                        "Havuz/hücre":", ".join(f'{x["Sayı"]}: {x["Havuz"]}/{x["Hücre"]}' for x in members) or "—",
                        "Kayıt":"Var" if m in records else "Henüz yüklenmedi"})
    st.dataframe(pd.DataFrame(arrival),hide_index=True,use_container_width=True)
    st.markdown("#### 1–6. çekilişin her birindeki sayıların ikinci yarıya devamı")
    continued=[]
    for m in OBS:
        if m not in hitsets:
            continued.append({"İlk çekiliş":f":{m:02d}","İlk 20 sayı":"Yüklenmedi","Son 6'da görünen":"—","Son 6'da görünmeyen":"—","Görünme havuzları":"—"})
            continue
        start=hitsets[m]
        carried=sorted(n for n in start if any(n in hitsets[x] for x in late_available))
        notyet=sorted(start-set(carried))
        continued.append({"İlk çekiliş":f":{m:02d}",
                          "İlk 20 sayı":", ".join(map(str,sorted(start))),
                          "Son 6'da görünen":", ".join(map(str,carried)) or "—",
                          "Son 6'da görünmeyen":", ".join(map(str,notyet)) or "—",
                          "Görünme havuzları":", ".join(f'{n}:H{cell_map[n][0]}/{cell_map[n][1]}' for n in carried if n in cell_map) or "—"})
    st.dataframe(pd.DataFrame(continued),hide_index=True,use_container_width=True)
    st.markdown("#### 80 sayının tam hareket kaydı")
    st.dataframe(frame_v,hide_index=True,use_container_width=True,height=460)
    st.download_button("V257 saat hareket kaydını indir",frame_v.to_csv(index=False).encode("utf-8-sig"),
                       "v257_saat_hareket.csv","text/csv",key="v257_export")
    st.markdown("#### Son altı çekilişte hangi havuz ve hücreler isabet aldı?")
    pool_rows=[]
    for m in LATE:
        if m not in hitsets:continue
        for pi in range(1,6):
            members=[n for n in hitsets[m] if n in cell_map and cell_map[n][0]==pi]
            pool_rows.append({"Çekiliş":f":{m:02d}","Havuz":f"H{pi}","İsabet":len(members),
                              "Sayı / hücre":", ".join(f'{n} ({cell_map[n][1]})' for n in sorted(members)) or "—",
                              "İlk 6'da hiç çıkmamış":", ".join(map(str,sorted(n for n in members if n in {x["Sayı"] for x in no_first}))) or "—"})
    if pool_rows:
        st.dataframe(pd.DataFrame(pool_rows),hide_index=True,use_container_width=True)
    st.caption("Gözlemler yalnızca yüklenmiş gerçek çekilişlere dayanır. Eksik son-altılı sonuçlar 'gelmedi' sayılmaz. Geçmiş devam davranışı tahmin üstünlüğü kanıtlamaz.")
else:
    st.info("Saat bazlı çekiliş verisi bulunamadı.")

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
        st.write("**🩷 Pembe:**"," · ".join(f"{n:02d}" for n in result["pink"]))
        st.write("**💛 Sarı:**"," · ".join(f"{n:02d}" for n in result["yellow"]))
        # Blue is trained exclusively on historical completed tests.
        try:
            from v243_toplu_ogrenme import _read as read_batch_tests
            from v244_mavi_kolon import blue_forecast
            completed_tests,_=read_batch_tests()
            blue=blue_forecast(history,result,completed_tests)
            if blue:
                st.markdown("**💙 Mavi (V244 deneysel):** "+" · ".join(f"{n:02d}" for n in blue["blue"]))
                st.caption(f"Mavi: {blue['training_tests']} önceki geçmiş testi · Havuz seçimi: "+", ".join(f"H{k}: {v}" for k,v in sorted(blue["pool_counts"].items()))+". Başarı avantajı henüz doğrulanmadı.")
                result["blue"]=blue["blue"]
                result["blue_training_tests"]=blue["training_tests"]
        except Exception as exc:
            st.warning(f"Mavi kolon geçmiş hafızası okunamadı: {exc}")
        try:
            from v245_kirmizi_kolon import red_forecast
            red=red_forecast(history,result)
            if red:
                st.markdown("**❤️ Kırmızı (V245 · gerçek 20 sayı hafızası):** "+" · ".join(f"{n:02d}" for n in red["red"]))
                st.caption(f"Kırmızı: {red['red_training_draws']} önceki gerçek çekilişin 80 sayı sonucu · Havuz: "+", ".join(f"H{k}: {v}" for k,v in sorted(red["red_pool_counts"].items()))+". Geçmiş öğrenme tahmin üstünlüğü kanıtlamaz.")
                result["red"]=red["red"]
                result["red_training_draws"]=red["red_training_draws"]
        except Exception as exc:
            st.warning(f"Kırmızı kolon oluşturulamadı: {exc}")
        try:
            from v246_mega_kolon import mega_forecast
            mega=mega_forecast(history,result)
            if mega:
                st.markdown("**🌟 MEGA (V246 · hedef 20 anatomisi):** "+" · ".join(f"{n:02d}" for n in mega["mega"]))
                st.caption(f"MEGA: arşivde erişilebilir {mega['mega_training_draws']} gerçek çekiliş · ardışık çekilişlerde gözlenen en yüksek ortaklık {mega['mega_observed_consecutive_max']}/20 · 190 ikili ve 1140 üçlü/çekiliş · Havuz: "+", ".join(f"H{k}: {v}" for k,v in sorted(mega["mega_pool_counts"].items()))+". Tahmin üstünlüğü henüz doğrulanmadı.")
                result["mega"]=mega["mega"]
                result["mega_training_draws"]=mega["mega_training_draws"]
        except Exception as exc:
            st.warning(f"MEGA kolon oluşturulamadı: {exc}")
        # Four-colour scoreboard: ONLY forecasts saved before the actual draw.
        try:
            from tahmin_kayit_v241 import read_journal
            scored4,_=read_journal()
            scored4=[e for e in scored4 if e.get("status")=="scored"]
            st.markdown("### 🎯 Beş kolon · gerçek çekiliş isabetleri")
            if scored4:
                rows4=[]
                for e in reversed(scored4[-40:]):
                    def shown(colour):
                        return f"{e[colour+'_hits']}/10" if e.get(colour) and colour+"_hits" in e else "—"
                    rows4.append({"Çekiliş":e["target_no"],"🩷 Pembe":shown("pink"),
                                  "💛 Sarı":shown("yellow"),"💙 Mavi":shown("blue"),
                                  "❤️ Kırmızı":shown("red"),"🌟 MEGA":shown("mega")})
                st.dataframe(rows4,hide_index=True,use_container_width=True)
                for colour,label in (("pink","🩷 Pembe"),("yellow","💛 Sarı"),
                                     ("blue","💙 Mavi"),("red","❤️ Kırmızı"),("mega","🌟 MEGA")):
                    eligible=[e[colour+"_hits"] for e in scored4 if e.get(colour) and colour+"_hits" in e]
                    if eligible:
                        st.caption(f"{label}: {len(eligible)} önceden kayıtlı sonuç · Ortalama {sum(eligible)/len(eligible):.2f}/10")
                st.caption("—: O çekiliş için önceden kayıtlı kolon yok. Geçmiş simülasyon gerçek tahmin sayılmaz.")
            else:
                st.info("Henüz sonuçlanmış önceden kayıtlı tahmin yok.")
        except Exception as exc:
            st.warning(f"Dört kolonun isabet tablosu okunamadı: {exc}")
        st.caption(f"Model: V243 · Önceki {result['tested']} çekiliş üzerinden uyarlama · 10 uzman.")
        st.dataframe([{"Uzman":k,"Ağırlık":round(v,4),"Geçmiş performans farkı":round(result["skill"][k],4)}
                      for k,v in result["weights"].items()],hide_index=True,use_container_width=True)
        st.caption("Hızlı mod: otomatik geçmiş testi kapalı; yalnızca düğmeyle çalışır.")
        if len(history)>=26 and st.button("Son 12 çekilişi test et",key="v243_last12_test"):
            with st.spinner("12 çekilişin geçmiş testi hesaplanıyor..."):
                trials=ai_backtest(history,window=12)
            if trials:
                st.write(f"**V243 geçmişe dönük test ({len(trials)} hedef):** Pembe {sum(x['pink_hits'] for x in trials)/len(trials):.2f}/10 · Sarı {sum(x['yellow_hits'] for x in trials)/len(trials):.2f}/10")
                st.caption("Geriye dönük simülasyon; önceden kaydedilmiş kupon değil. Rastgele beklenti 2,50/10.")
        with st.expander("V243 · En baştan tüm arşiv testi"):
            st.caption("Arşivdeki ilk çekiliş başlangıç verisidir. İkinci çekilişten itibaren her hedef, yalnızca kendisinden önceki sonuçlarla tahmin edilir. Bunlar GERİYE DÖNÜK SİMÜLASYONLARDIR; önceden kaydedilmiş kupon değildir. Uzun arşivlerde zaman alabilir.")
            if st.button("En baştan tüm çekilişleri test et",key="v243_full_test"):
                with st.spinner("İkinci çekilişten başlayarak bütün geçmiş sırayla sınanıyor..."):
                    all_trials=ai_backtest(history,window=len(history),min_train=1)
                if all_trials:
                    st.success(f"{len(all_trials)} hedef çekiliş sınandı; ilk çekiliş yalnızca başlangıç verisidir.")
                    st.write(f"Pembe: {sum(t['pink_hits'] for t in all_trials)/len(all_trials):.3f}/10 · Sarı: {sum(t['yellow_hits'] for t in all_trials)/len(all_trials):.3f}/10 · Rastgele beklenen: 2.500/10")
                    st.write(f"İki kolonun aynı çekilişte en az bir isabeti: {sum(bool(t['pink_hits']) and bool(t['yellow_hits']) for t in all_trials)}/{len(all_trials)}")
                    import pandas as pd
                    st.dataframe(pd.DataFrame(all_trials)[["target_no","training_draws","pink_hits","yellow_hits"]].tail(30),hide_index=True,use_container_width=True)
                    st.download_button("En baştan tam test ve sayı kimliklerini CSV indir",
                        pd.DataFrame(all_trials).to_csv(index=False).encode("utf-8-sig"),
                        "v243_en_bastan_kronolojik_test.csv",mime="text/csv")
        try:
            from tahmin_kayit_v241 import sync_journal
            journal=sync_journal(history,result)
            st.success(f"V243 hedef {int(history[-1]['no'])+1} için tahmin günlüğü kontrol edildi; {len(journal)} toplam kayıt.")
        except Exception as exc:
            st.error(f"V243 tahmini kalıcı kaydedilemedi: {exc}")
        return
    result=forecast(history)
    pink=result["pink"];yellow=result["yellow"]
    latest=history[-1]
    # Persist the next forecast BEFORE its result exists; never fabricate historical logs.
    try:
        from tahmin_kayit_v241 import sync_journal
        journal=sync_journal(history,result)
        scored=[e for e in journal if e.get("status")=="scored"]
        pending=[e for e in journal if e.get("status")=="pending"]
        st.success(f"Kalıcı tahmin günlüğü: {len(scored)} gerçek sonuçla puanlandı · {len(pending)} bekliyor.")
        if pending:
            e=pending[-1]
            st.caption(f"Çekiliş {e['target_no']} için iki kolon GitHub'a sonuçtan önce kaydedildi.")
        if scored:
            recent=scored[-30:]
            avgp=sum(e["pink_hits"] for e in recent)/len(recent)
            avgy=sum(e["yellow_hits"] for e in recent)/len(recent)
            st.write(f"**Gerçekten önceden kaydedilmiş son {len(recent)} tahmin:** Pembe {avgp:.2f}/10 · Sarı {avgy:.2f}/10")
            with st.expander("Kalıcı gerçek tahmin sonuçları"):
                st.dataframe([{"Hedef çekiliş":e["target_no"],"Pembe":e["pink_hits"],
                               "Sarı":e["yellow_hits"],"Tahmin kaydı (UTC)":e["created_utc"]}
                              for e in reversed(scored[-50:])],hide_index=True,use_container_width=True)
    except Exception as exc:
        st.error(f"Kalıcı tahmin günlüğü kaydedilemedi: {exc}")
        st.caption("Bu durumda ekrandaki tahmin kalıcı olarak kayıt altına alınmış sayılmaz.")
    st.write("**Son kayıt:**",latest["no"],latest["dt"]," · **Veri:**",len(history),"çekiliş")
    st.write("**Pembe havuz dağılımı:**"," · ".join(f"H{i+1}: {result['quota'][i]}" for i in range(5)))
    st.markdown("**🩷 Pembe:** "+" · ".join(f"{n:02d}" for n in pink))
    st.markdown("**💛 Sarı:** "+" · ".join(f"{n:02d}" for n in yellow))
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
    from tahmin_kayit_v241 import read_journal
    entries,_=read_journal()
    for e in entries:
        # Pending entries are genuine saved-before-result forecasts too.
        # Display their stored coupons; calculate hits against selected actual
        # without changing their official persisted status.
        if e.get("status") in ("scored","pending") and e.get("pink") and e.get("yellow"):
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
# Quick four-colour result strip immediately above the draw diagrams.
st.markdown("### 🎯 Seçilen iki çekiliş · beş kolon isabeti")
quick_rows=[]
for idx in (j-1,j):
    d=draws[idx]
    record=saved_coupons.get(int(d["no"]),{})
    actual=set(d["nums"])
    def value(colour):
        nums=record.get(colour,[])
        return f"{len(set(nums)&actual)}/10" if nums else "—"
    quick_rows.append({"Çekiliş":d["no"],
                       "Kayıt":"Geçmiş testi" if record.get("simulated") else ("Önceden kayıtlı" if record else "Yok"),
                       "🩷 Pembe":value("pink"),"💛 Sarı":value("yellow"),
                       "💙 Mavi":value("blue"),"❤️ Kırmızı":value("red"),"🌟 MEGA":value("mega")})
st.dataframe(quick_rows,hide_index=True,use_container_width=True)
st.caption("— = Bu çekiliş için kolon kaydı yok; 0/10 demek değildir.")
st.caption("Çerçeveler her çekilişte gösterilir. Önceden kaydedilmemiş kolonlar 'GERİYE DÖNÜK TEST' olarak işaretlenir; gerçek önceden yapılmış tahmin sayılmaz.")
names=["Cok sicak","Sicak","Ilik","Soguk","Cok soguk"]
def render(idx,other):
    d=draws[idx];actual=set(d["nums"]);otheractual=set(draws[other]["nums"])
    pools,loc=pools_by_index[idx];otherloc=pools_by_index[other][1]
    g,f=daycounters[idx]
    saved=saved_coupons.get(int(d["no"]))
    pink=set(saved.get("pink",[])) if saved else set()
    yellow=set(saved.get("yellow",[])) if saved else set()
    blue=set(saved.get("blue",[])) if saved else set()
    red=set(saved.get("red",[])) if saved else set()
    mega=set(saved.get("mega",[])) if saved else set()
    out=[f'<div class="panel"><h3>{d["no"]} · {d["dt"][11:16]}</h3><p class="date">{d["day"]}</p>']
    if saved:
        kind="GERİYE DÖNÜK TEST" if saved.get("simulated") else "ÖNCEDEN KAYITLI"
        scores_text=f"{kind} · 🩷 Pembe {len(pink & actual)}/10 · 💛 Sarı {len(yellow & actual)}/10"
        scores_text+=f" · 💙 Mavi {len(blue & actual)}/10" if blue else " · 💙 Mavi —"
        scores_text+=f" · ❤️ Kırmızı {len(red & actual)}/10" if red else " · ❤️ Kırmızı —"
        scores_text+=f" · 🌟 MEGA {len(mega & actual)}/10" if mega else " · 🌟 MEGA —"
        out.append(f'<p class="scores">{scores_text}</p>')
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


# V260: independent H0-H5 research (not the legacy 16-number H1-H5 pools).
st.divider()
st.subheader("🔬 V260 · H0 hedef / H1–H5 önceki 5 çekiliş")
st.caption("Buradaki H1–H5, eski 16'lık havuzlar DEĞİL; hedefin hemen öncesindeki 5 gerçek 20 sayılık çekiliştir.")
try:
    from v260_h0_h5_arastirma import ordered_valid, backtest, next_predictions
    import pandas as pd
    research_draws=ordered_valid(draws)
    report=backtest(research_draws,min_train=120,limit=120)
    st.write("Kronolojik uygun hedef:",report["total"],"· Kör geçmiş testi:",report["tested"])
    if report["tested"]:
        st.dataframe(pd.DataFrame(report["summary"]),hide_index=True,use_container_width=True)
        st.caption("20 sayılık rastgele tahmin beklentisi: 5/20. Bu geçmişe dönük ileri-yürüyüş testidir; canlı ön-kayıt değildir.")
        st.dataframe(pd.DataFrame(report["rows"]).tail(24),hide_index=True,use_container_width=True)
        st.download_button("H0–H5 tüm testleri CSV indir",
            pd.DataFrame(report["rows"]).to_csv(index=False).encode("utf-8-sig"),
            "v260_h0_h5_geriye_donuk_test.csv",mime="text/csv")
    else:
        st.info("En az 121 kesintisiz değerlendirilebilir hedef gerekli.")
    proposed=next_predictions(research_draws,min_train=120)
    if proposed:
        st.write("**Bir sonraki H0 adayı:**",proposed["next_no"],
                 "· Arşivdeki son çekiliş:",proposed["after"])
        st.warning("Bu tahminler sayfa açıldığında hesaplanır; henüz çekiliş öncesi GitHub'a mühürlenmiş canlı tahmin değildir. Arşiv güncel değilse gerçek sıradaki çekiliş olmayabilir.")
        for model,numbers in proposed["models"].items():
            st.write("**"+model+"**",", ".join(map(str,sorted(numbers))))
except Exception as exc:
    st.error("V260 araştırma paneli çalıştırılamadı: "+str(exc))


# V261: 72-draw hourly frozen pools + last six actual draws.
st.divider()
st.subheader("🧪 V261 · 72Ç sıcaklık havuzları + son 6 çekiliş seyri")
st.caption("Her saat başlangıcında önceki 72 çekilişle 5×16 havuz sabitlenir. Son 6 çekilişin sayısal seyri kupon adaylarına katılır.")
try:
    from v261_72havuz_6seyir import evaluation as v261_evaluation, current as v261_current
    import pandas as pd
    v261_rows,v261_summary=v261_evaluation(draws,last_n=120)
    if v261_summary:
        st.dataframe(pd.DataFrame(v261_summary),hide_index=True,use_container_width=True)
        st.caption("Rastgele 10 sayılık kuponun beklenen isabeti 2,50/10. Sonuçlar geçmişe dönük kronolojik testtir; canlı ön kayıt değildir.")
        st.dataframe(pd.DataFrame(v261_rows).tail(24),hide_index=True,use_container_width=True)
        st.download_button("V261 kronolojik test CSV indir",
            pd.DataFrame(v261_rows).to_csv(index=False).encode("utf-8-sig"),
            "v261_72havuz_6seyir_test.csv",mime="text/csv")
    v261_now=v261_current(draws)
    if v261_now:
        st.write("**Son kaynak çekiliş:**",v261_now["source_no"])
        st.write("**Son 6 çekilişte havuzlara düşen toplam geliş:**",
                 " · ".join(f"H{i+1}: {n}" for i,n in enumerate(v261_now["pool6"])))
        for i,pool in enumerate(v261_now["pools"]):
            with st.expander(f"H{i+1} · 16 sayı"):
                st.write(", ".join(map(str,pool)))
        for method,numbers in v261_now["coupons"].items():
            st.write("**"+method+"**",", ".join(map(str,numbers)))
        st.warning("Bu adaylar arşivdeki son altı çekilişe göre hesaplanır; önceden mühürlenmiş canlı kupon değildir. Oyun avantajı kanıtlanmamıştır.")
except Exception as exc:
    st.error("V261 paneli çalıştırılamadı: "+str(exc))
