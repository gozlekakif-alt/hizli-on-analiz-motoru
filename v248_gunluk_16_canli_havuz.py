# -*- coding: utf-8 -*-
"""V248: Daily-frequency, every-draw 5x16 moving pools. No future leakage."""
import streamlit as st
import pandas as pd
from collections import Counter, deque
from datetime import datetime

st.set_page_config(page_title="V248 Günlük 5x16 Canlı Havuz", layout="wide")
st.title("V248 — Günlük çıkışa göre her çekilişte 5 × 16 canlı havuz")
st.caption("Günlük G sıralamayı belirler. 72Ç yalnızca bilgi amaçlıdır. Her tahmin öncesi görünüm yalnızca önceki çekilişlerle oluşturulur.")

def parse(text):
    out, errors = [], []
    seen = set()
    for ln, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        try:
            no, stamp, nums = line.split(";", 2)
            dt = datetime.strptime(stamp.strip(), "%d.%m.%Y %H:%M")
            values = [int(x) for x in nums.split(",")]
            key = int(no)
            if key in seen or len(values) != 20 or len(set(values)) != 20 or any(not 1 <= x <= 80 for x in values):
                raise ValueError("Tekrarlı çekiliş veya geçersiz 20 sayı")
            seen.add(key)
            out.append((dt, key, values))
        except Exception as exc:
            errors.append(f"Satır {ln}: {exc}")
    return sorted(out, key=lambda x: (x[0], x[1])), errors

def snapshots(draws):
    """The pre-draw state is built before applying that draw's result."""
    daily = Counter()
    rolling = Counter()
    last72 = deque()
    day = None
    order = list(range(1, 81))
    result = []
    for dt, no, nums in draws:
        if dt.date() != day:
            daily.clear()
            day = dt.date()
            order = list(range(1, 81))
        before = order[:]
        pre_g = dict(daily)
        pre_72 = dict(rolling)
        hit = set(nums)
        # Evaluate the currently known pool against the just-arrived draw.
        result.append(dict(dt=dt, no=no, pre=before, pre_g=pre_g,
                           pre_72=pre_72, hit=hit, day=day))
        for n in nums:
            daily[n] += 1
            rolling[n] += 1
        last72.append(nums)
        if len(last72) > 72:
            for n in last72.popleft():
                rolling[n] -= 1
        # Stable ties preserve previous ordering.
        order.sort(key=lambda n: -daily[n])
        result[-1]["post"] = order[:]
        result[-1]["post_g"] = dict(daily)
        result[-1]["post_72"] = dict(rolling)
    return result

try:
    from github_kalici_kayit import read_remote
    remote, _ = read_remote()
except Exception as exc:
    remote = ""
    st.warning(f"Canlı arşiv okunamadı: {exc}. TXT yükleyebilirsiniz.")

uploaded = st.file_uploader("İsteğe bağlı TXT arşivi", type=["txt"])
text = uploaded.getvalue().decode("utf-8-sig") if uploaded else remote
draws, errors = parse(text)
if errors:
    st.error(f"{len(errors)} geçersiz satır: " + " | ".join(errors[:5]))
if not draws:
    st.info("Geçerli çekiliş verisi bekleniyor.")
    st.stop()

states = snapshots(draws)
days = sorted({x["day"] for x in states}, reverse=True)
day = st.selectbox("Gün", days, format_func=lambda d: d.strftime("%d.%m.%Y"))
items = [x for x in states if x["day"] == day]
selected = st.selectbox("Çekiliş", list(reversed(items)),
                        format_func=lambda x: f'{x["no"]} — {x["dt"].strftime("%H:%M")}')
view = st.radio("Havuz görünümü", ["Çekilişten SONRA (sonraki çekiliş için)",
                                   "Çekilişten ÖNCE (isabeti test et)"], horizontal=True)
after = view.startswith("Çekilişten SONRA")
order = selected["post"] if after else selected["pre"]
freq = selected["post_g"] if after else selected["pre_g"]
last = selected["post_72"] if after else selected["pre_72"]
hit = selected["hit"]
st.write(f'Gün: **{day.strftime("%d.%m.%Y")}** | Günlük kayıt: **{len(items)}** | Arşiv: **{len(states)}** çekiliş')
st.caption("Yeşil = seçilen çekilişte çıkan sayı. G = gün içi toplam. 72Ç = önceki 72 tamamlanmış çekiliş (sonra görünümünde seçilen çekiliş dahil).")

cols = st.columns(5)
for h in range(5):
    chunk = order[h*16:(h+1)*16]
    with cols[h]:
        st.markdown(f"#### H{h+1}")
        lines = []
        for row in range(4):
            cells = []
            for n in chunk[row*4:row*4+4]:
                color = "#176b3c" if n in hit else "#303a48"
                cells.append(f'<td style="background:{color};color:white;border:2px solid #fff2;border-radius:5px;padding:6px;text-align:center;min-width:45px"><b>{n:02d}</b><div style="font-size:10px">G:{freq.get(n,0)} | 72Ç:{last.get(n,0)}</div></td>')
            lines.append("<tr>" + "".join(cells) + "</tr>")
        st.markdown('<table style="width:100%;border-spacing:2px;border-collapse:separate">' + "".join(lines) + '</table>', unsafe_allow_html=True)

if not after:
    st.metric("Seçili çekilişin 20 isabeti", sum(n in hit for n in order))
    st.caption("Önceki durum kullanıldığı için seçili çekilişin sonuçları sıralamayı etkilemedi.")

st.subheader("Gün içindeki hücre hareketleri")
records = []
previous = None
for x in items:
    moved = sum(a != b for a, b in zip(x["pre"], x["post"]))
    records.append({"Çekiliş":x["no"], "Saat":x["dt"].strftime("%H:%M"),
                    "Sonuç sonrası değişen hücre":moved,
                    "H1 isabet":sum(n in x["hit"] for n in x["pre"][:16]),
                    "H2 isabet":sum(n in x["hit"] for n in x["pre"][16:32]),
                    "H3 isabet":sum(n in x["hit"] for n in x["pre"][32:48]),
                    "H4 isabet":sum(n in x["hit"] for n in x["pre"][48:64]),
                    "H5 isabet":sum(n in x["hit"] for n in x["pre"][64:80])})
st.dataframe(pd.DataFrame(records).iloc[::-1], use_container_width=True, hide_index=True)
st.caption("Gün başlangıcında eşit G değerlerinde 1–80 doğal sıra kullanılır; sonraki eşitliklerde önceki hücre sırası korunur. Bu karar test boyunca sabittir.")
