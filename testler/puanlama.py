"""
Test cevaplarını elle puanlama sayfası.

Çalıştırmak için:
    streamlit run testler/puanlama.py

Model puanlarını görmeden, kendi puanını verirsin. Bu puanlar testlerde "doğru cevap" sayılır.
Cevaplar karışık sırayla gelir ve türleri gösterilmez ki puanını etkilemesin.
Her puan hemen testler/insan_puanlari.csv dosyasına yazılır. Sayfayı kapatıp sonra devam edebilirsin.
"""

import json
import random
from pathlib import Path

import pandas as pd
import streamlit as st

KLASOR = Path(__file__).resolve().parent
DOSYA = KLASOR / "insan_puanlari.csv"

st.set_page_config(page_title="Elle puanlama", page_icon="✍️")
sorular = json.loads((KLASOR / "test_seti.json").read_text(encoding="utf-8"))["sorular"]
hepsi = [(s, c) for s in sorular for c in s["cevaplar"]]
random.Random(7).shuffle(hepsi)  # sabit tohum: sıra karışık ama her açılışta aynı

puanlar = {}
if DOSYA.exists():
    puanlar = pd.read_csv(DOSYA).set_index("cevap_id")["puan"].to_dict()

st.title("✍️ Elle puanlama")
st.progress(len(puanlar) / len(hepsi), text=f"{len(puanlar)} / {len(hepsi)} cevap puanlandı")

kalan = [(s, c) for s, c in hepsi if c["id"] not in puanlar]
if not kalan:
    st.success("Hepsi bitti, teşekkürler! Bu sayfayı kapatabilirsin.")
    st.caption("Bir puanı değiştirmek istersen testler/insan_puanlari.csv dosyasından o satırı silip sayfayı yenile.")
    st.stop()

soru, cevap = kalan[0]
st.markdown(f"**Soru:** {soru['soru']}")
st.markdown("**Ölçütler (toplam 10 puan):**\n" + "\n".join(
    f"- {o['ad']} ({o['en_yuksek_puan']} puan): {o['aciklama']}" for o in soru["olcutler"]))
st.markdown("**Öğrencinin cevabı:**")
with st.container(border=True):
    st.text(cevap["metin"])

with st.form("puan_formu", clear_on_submit=True):
    puan = st.number_input("Puanın (0-10, yarım verebilirsin)", 0.0, 10.0, value=None, step=0.5, key=f"p-{cevap['id']}")
    if st.form_submit_button("Kaydet ve sonraki", type="primary"):
        if puan is None:
            st.warning("Önce bir puan yaz.")
        else:
            puanlar[cevap["id"]] = puan
            pd.DataFrame(puanlar.items(), columns=["cevap_id", "puan"]).to_csv(DOSYA, index=False)
            st.rerun()
