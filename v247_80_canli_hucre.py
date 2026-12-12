# -*- coding: utf-8 -*-
"""V247: 80 independent cell memories, hourly frozen 5x16 pools, chronological blind test."""
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
import math
import streamlit as st
from v11_arastirma import read_draws

st.set_page_config(page_title="V247 | 80 Canli Hucre", layout="wide")
st.title("V247 | 5 havuz × 16 canlı hafıza hücresi")
st.caption("Her sayı ve hücre geçmişini ayrı tutar. Havuzlar saat başındaki :02 çekilişinden ÖNCE, son 72 gerçek çekilişle kurulur; saatin diğer 11 çekilişinde sabittir.")
upload=st.file_uploader("İsteğe bağlı TXT arşivi",type=["txt"])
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
if bad:st.warning(f"{len(bad)} geçersiz kayıt dışarıda bırakıldı.")
if len(draws)<100:st.error("En az 100 çekiliş gerekli.");st.stop()

def slot(d):
    return datetime.fromisoformat(d["dt"]).strftime("%Y-%m-%d %H:%M")

def hour_key(d):
    dt=datetime.fromisoformat(d["dt"])
    return (dt.date().isoformat(),dt.hour)

# A new hour uses strictly earlier draws. Missing hours/draws are never invented.
def snapshots(draws):
    rolling=Counter()
    memory=defaultdict(lambda:{"occupancy":0,"hit":0,"next_seen":0,"next_hit":0,"hours":Counter(),"numbers":Counter()})
    number_memory=defaultdict(lambda:{"in_pool":Counter(),"hit":Counter(),"hours":Counter()})
    states=[];pools=None;hour=None
    for i,d in enumerate(draws):
        if i>=72:
            h=hour_key(d)
            if h!=hour:
                rank=sorted(range(1,81),key=lambda n:(-rolling[n],n))
                pools=[rank[j:j+16] for j in range(0,80,16)]
                hour=h
            hit=set(d["nums"])
            cell_hits=[]
            for pi,pool in enumerate(pools):
                cell_hits.append([])
                for ci,n in enumerate(pool):
                    m=memory[(pi,ci)]
                    m["occupancy"]+=1
                    m["numbers"][n]+=1
                    m["hours"][h[1]]+=1
                    number_memory[n]["in_pool"][pi]+=1
                    if n in hit:
                        m["hit"]+=1
                        cell_hits[-1].append(n)
                        number_memory[n]["hit"][pi]+=1
                        number_memory[n]["hours"][h[1]]+=1
            states.append({"i":i,"draw":d,"pools":[list(p) for p in pools],"hits":cell_hits})
        for n in d["nums"]:rolling[n]+=1
        if i>=72:
            for n in draws[i-72]["nums"]:rolling[n]-=1
    return states,memory,number_memory

states,cells,numbers=snapshots(draws)
last=states[-1]
st.metric("Canlı çekiliş",len(draws))
st.write(f"Son kayıt: **{last['draw']['no']} · {slot(last['draw'])}**")
st.caption("Her hücrenin Gözlem/İsabet değeri arşivdeki tüm gözlemlerden hesaplanır; aşağıdaki ileri yürüyen test ise yalnızca geçmiş bilgiyle çalışır.")
for pi,pool in enumerate(last["pools"]):
    st.markdown(f"### H{pi+1} · {len(last['hits'][pi])}/20 geldi")
    cols=st.columns(4)
    for ci,n in enumerate(pool):
        m=cells[(pi,ci)]
        rate=100*m["hit"]/m["occupancy"] if m["occupancy"] else 0
        label=f"{n:02d} {'✓' if n in last['hits'][pi] else '·'}"
        with cols[ci%4]:
            st.markdown(f"**{label}**  \\n<small>Hücre {ci+1:02d} · {m['hit']}/{m['occupancy']} (%{rate:.1f})</small>",unsafe_allow_html=True)
with st.expander("80 hücrenin hafıza tablosu",expanded=False):
    table=[]
    for pi,pool in enumerate(last["pools"]):
        for ci,n in enumerate(pool):
            m=cells[(pi,ci)]
            table.append({"Havuz":f"H{pi+1}","Hücre":ci+1,"Şimdiki sayı":n,
                "Hücre gözlem":m["occupancy"],"Hücre isabet":m["hit"],
                "Hücre isabet %":round(100*m["hit"]/max(1,m["occupancy"]),2),
                "Bu hücreye gelen farklı sayı":len(m["numbers"]),
                "En sık yerleşen":m["numbers"].most_common(1)[0][0]})
    st.dataframe(table,hide_index=True,use_container_width=True)
    import pandas as pd
    st.download_button("80 hücre CSV",pd.DataFrame(table).to_csv(index=False).encode("utf-8-sig"),"v247_80_hucre.csv","text/csv")

st.subheader("Saat / çekiliş geçişleri")
recent=[]
for state in states[-60:]:
    d=state["draw"]
    recent.append({"Çekiliş":d["no"],"Zaman":slot(d),**{f"H{k+1}":len(state["hits"][k]) for k in range(5)},
        "H4+H5":len(state["hits"][3])+len(state["hits"][4])})
st.dataframe(list(reversed(recent)),hide_index=True,use_container_width=True)

st.subheader("Önceden görmeden kronolojik test")
st.caption("Her hedefte 80 hücre/sayı ilişkisi yalnızca önceki çekilişlerle öğrenilir. Saat başında havuz üyeleri sıfırdan belirlenir. Sonucun kendisi öğrenmeye ancak puanlamadan sonra katılır.")
# Estimate conditional hit probabilities using only previous outcomes at same hour slot and pool position.
# Shrinkage towards the fair-draw 0.25 prior prevents sparse cells dominating.
train=defaultdict(lambda:[0,0])
pernumber=defaultdict(lambda:[0,0])
outcomes=[]
previous=None
for s in states:
    d=s["draw"];now=datetime.fromisoformat(d["dt"])
    hour=now.hour
    if previous is not None:
        scores=[]
        for pi,pool in enumerate(s["pools"]):
            for ci,n in enumerate(pool):
                a,b=train[(pi,ci,hour)]
                c,e=pernumber[(n,pi)]
                p=(a+e+25*.25)/(b+c+25) if (b+c+25) else .25
                scores.append((p,n,pi,ci))
        scores.sort(key=lambda z:(-z[0],z[1]))
        chosen={n for _,n,_,_ in scores[:10]}
        baseline={n for pool in s["pools"] for n in pool[:2]}
        actual=set(d["nums"])
        outcomes.append({"No":d["no"],"Saat":slot(d),"Model":len(chosen&actual),
                         "İlk 2/havuz":len(baseline&actual),
                         "H1":len(s["hits"][0]),"H2":len(s["hits"][1]),
                         "H3":len(s["hits"][2]),"H4":len(s["hits"][3]),"H5":len(s["hits"][4])})
    for pi,pool in enumerate(s["pools"]):
        for ci,n in enumerate(pool):
            h=int(n in d["nums"])
            a,b=train[(pi,ci,hour)];train[(pi,ci,hour)]=[a+h,b+1]
            c,e=pernumber[(n,pi)];pernumber[(n,pi)]=[c+h,e+1]
    previous=s
# Report only last 25% as out-of-sample chronology; training updates online before each target.
test=outcomes[max(1,int(len(outcomes)*.75)):]
if test:
    model=sum(x["Model"] for x in test)/len(test)
    base=sum(x["İlk 2/havuz"] for x in test)/len(test)
    a,b,c=st.columns(3)
    a.metric("Hedef çekiliş",len(test))
    b.metric("Hücre modeli /10",f"{model:.3f}")
    c.metric("Sabit 2/havuz /10",f"{base:.3f}")
    st.caption("Adil çekilişte rastgele 10 sayının beklenen isabeti 2,50/10. Modelin bu değeri aşması tek başına kanıt değildir; zaman, hücre ve sayı etkileri ayrıca doğrulanmalıdır.")
    st.dataframe(list(reversed(test[-30:])),hide_index=True,use_container_width=True)
    import pandas as pd
    st.download_button("Kör test sonuçları CSV",pd.DataFrame(test).to_csv(index=False).encode("utf-8-sig"),"v247_kronolojik_test.csv","text/csv")
st.info("Hücreler konum hafızasıdır; sayıların fiziksel olarak o hücreden çekildiği anlamına gelmez. Saat etkisi bulunursa bunun bağımsız testlerde sürmesi gerekir.")
