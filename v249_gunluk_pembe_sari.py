# -*- coding: utf-8 -*-
"""V249: Daily G moving pools, pre-draw pink/yellow ten-number columns."""
import streamlit as st
import pandas as pd
from collections import Counter, deque
from datetime import datetime

st.set_page_config(page_title="V249 Pembe Sarı Günlük Kupon", layout="wide")
st.title("V249 — Günlük 5×16 havuzdan pembe ve sarı kolon")
st.caption("Her kolon 10 sayı. Havuzlar her çekilişten sonra gün içi G sayacına göre değişir. Gelecek sonuçlar kullanılmaz.")

def parse(text):
    result, bad, seen = [], [], set()
    for line_no, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        try:
            a, b, c = line.split(";", 2)
            no = int(a)
            dt = datetime.strptime(b.strip(), "%d.%m.%Y %H:%M")
            nums = [int(v) for v in c.split(",")]
            if no in seen or len(nums) != 20 or len(set(nums)) != 20 or any(n < 1 or n > 80 for n in nums):
                raise ValueError("Geçersiz veya tekrarlı sonuç")
            seen.add(no)
            result.append((dt, no, nums))
        except Exception as exc:
            bad.append(f"Satır {line_no}: {exc}")
    return sorted(result, key=lambda x: (x[0], x[1])), bad

def columns(order, daily, recent):
    pink, yellow = [], []
    for k in range(5):
        pool = order[k*16:(k+1)*16]
        # Pink: high daily G; Yellow: last-six momentum; both with 2 per pool.
        pink.extend(sorted(pool, key=lambda n: (-daily[n], -recent[n], n))[:2])
        yellow.extend(sorted(pool, key=lambda n: (-recent[n], daily[n], -n))[:2])
    return sorted(pink), sorted(yellow)

def calculate(draws):
    daily, rolling, recent = Counter(), Counter(), Counter()
    last72, last6 = deque(), deque()
    order = list(range(1, 81))
    day = None
    records = []
    for dt, no, nums in draws:
        if day != dt.date():
            daily.clear()
            recent.clear()
            last6.clear()
            order = list(range(1, 81))
            day = dt.date()
        pink, yellow = columns(order, daily, recent)
        hits = set(nums)
        record = dict(day=day, dt=dt, no=no, pre=order[:],
                      pink=pink, yellow=yellow,
                      pink_hit=len(set(pink)&hits), yellow_hit=len(set(yellow)&hits),
                      hits=hits)
        for n in nums:
            daily[n] += 1
            rolling[n] += 1
            recent[n] += 1
        last72.append(nums)
        if len(last72) > 72:
            for n in last72.popleft():
                rolling[n] -= 1
        last6.append(nums)
        if len(last6) > 6:
            for n in last6.popleft():
                recent[n] -= 1
        order.sort(key=lambda n: -daily[n])  # Stable ties retain previous position.
        record.update(post=order[:], g=dict(daily), freq72=dict(rolling),
                      next_pink=columns(order, daily, recent)[0],
                      next_yellow=columns(order, daily, recent)[1])
        records.append(record)
    return records

try:
    from github_kalici_kayit import read_remote
    remote, _ = read_remote()
except Exception as exc:
    remote = ""
    st.warning(f"GitHub arşivi okunamadı: {exc}")
upload = st.file_uploader("İsteğe bağlı TXT arşivi", type=["txt"])
data = upload.getvalue().decode("utf-8-sig") if upload else remote
draws, errors = parse(data)
if errors:
    st.error(f"{len(errors)} hatalı satır: " + " | ".join(errors[:5]))
if not draws:
    st.info("Henüz geçerli çekiliş kaydı yok.")
    st.stop()
records = calculate(draws)
days = sorted({r["day"] for r in records}, reverse=True)
day = st.selectbox("Gün seç", days, format_func=lambda d: d.strftime("%d.%m.%Y"))
daily_records = [r for r in records if r["day"] == day]
latest = daily_records[-1]
selected = st.selectbox("Sonuç kontrolü için çekiliş seç", list(reversed(daily_records)),
                        format_func=lambda r: f'{r["no"]} — {r["dt"].strftime("%H:%M")}')
st.subheader("Seçili çekilişten SONRA hazırlanan kolonlar")
st.caption(f'Son işlenen çekiliş: {selected["no"]}. Aşağıdaki kolonlar bu sonuçtan sonra oluşturulmuştur; seçili çekilişin sonucu bunların isabetini ölçmek için kullanılamaz.')
left, right = st.columns(2)
with left:
    st.markdown("#### 🩷 Pembe — 10 sayı")
    st.markdown("### " + " · ".join(f"{n:02d}" for n in selected["next_pink"]))
with right:
    st.markdown("#### 💛 Sarı — 10 sayı")
    st.markdown("### " + " · ".join(f"{n:02d}" for n in selected["next_yellow"]))
if selected is latest:
    st.info("Bunlar arşivdeki son kayıt sonrasında hazırlanmış aday kolonlardır. Sonraki çekiliş henüz arşivde yoksa isabetleri bilinmez.")
st.subheader("Seçili çekilişten ÖNCE kaydedilebilecek kolonların sonucu")
a, b = st.columns(2)
a.metric("🩷 Pembe isabet", f'{selected["pink_hit"]}/10')
b.metric("💛 Sarı isabet", f'{selected["yellow_hit"]}/10')
st.caption("Bu puanlama seçili çekilişin sonuçları eklenmeden önce üretilen kolonları kullanır.")
st.subheader("Günlük canlı 5×16 havuz")
cols = st.columns(5)
for h in range(5):
    with cols[h]:
        st.markdown(f"**H{h+1}**")
        pool = selected["post"][h*16:(h+1)*16]
        cells = []
        for n in pool:
            bg = "#176b3c" if n in selected["hits"] else "#303a48"
            border = "#f59ac4" if n in selected["next_pink"] else ("#ffd34f" if n in selected["next_yellow"] else "#ffffff33")
            cells.append(f'<td style="background:{bg};border:3px solid {border};color:white;text-align:center;padding:5px"><b>{n:02d}</b><div style="font-size:10px">G:{selected["g"].get(n,0)} 72Ç:{selected["freq72"].get(n,0)}</div></td>')
        html = "".join("<tr>" + "".join(cells[k:k+4]) + "</tr>" for k in range(0,16,4))
        st.markdown('<table style="width:100%;border-collapse:separate;border-spacing:2px">' + html + '</table>', unsafe_allow_html=True)
st.subheader("Gün boyunca çekiliş öncesi kolon isabetleri")
df = pd.DataFrame([{"Çekiliş":r["no"],"Saat":r["dt"].strftime("%H:%M"),
                    "Pembe":r["pink_hit"],"Sarı":r["yellow_hit"],
                    "İki kolon ortak sayı":len(set(r["pink"])&set(r["yellow"]))}
                   for r in daily_records])
st.dataframe(df.iloc[::-1], use_container_width=True, hide_index=True)
if len(df):
    st.write(f'Pembe ortalama: **{df["Pembe"].mean():.2f}/10** | Sarı ortalama: **{df["Sarı"].mean():.2f}/10** | Adil çekilişte beklenti: **2.50/10**')
st.caption("Deneysel seçim: Pembe her havuzdan günlük G'si en yüksek 2 sayıyı; Sarı her havuzdan son 6 çekiliş çıkışı en yüksek 2 sayıyı seçer. Eşitlik kuralları sabittir. Bunlar doğrulanmış tahmin avantajı değildir.")
