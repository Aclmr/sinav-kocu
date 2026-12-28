"""
Sınav Koçu - Streamlit web uygulaması

Çalıştırmak için (proje klasöründe, sanal ortam aktifken):
    streamlit run app/app.py

Streamlit her tıklamada bu dosyayı baştan çalıştırır. Üretilen soru ve sonuçlar kaybolmasın diye
st.session_state içinde saklanır. Bir butona basılmadıkça modele yeni istek gitmez.
"""

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))
from src.gemini import MODEL, KocHatasi  # noqa: E402
from src.koc import (  # noqa: E402
    SORU_PROMPTU, TOPLAM_PUAN, UYGULAMA_SURUMU, degerlendir, geri_bildirim_ver, prompt_oku, soru_uret,
)

EN_AZ_NOT = 200       # bundan kısa nottan anlamlı soru çıkmıyor
EN_COK_NOT = 20_000
EN_COK_CEVAP = 4_000
SORU_TURLERI = ["Karışık", "Kavramı açıklama", "İki kavramı karşılaştırma", "Bir duruma uygulama"]

st.set_page_config(page_title="Sınav Koçu", page_icon="📝", layout="centered")

durum = st.session_state
durum.setdefault("paket", None)        # sorulan soru, ölçütler, örnek cevap
durum.setdefault("paket_notu", "")     # sorunun üretildiği ders notu
durum.setdefault("sonuc", None)        # değerlendirme sonucu
durum.setdefault("geri_bildirim", None)
durum.setdefault("sorulanlar", [])     # aynı soru tekrar gelmesin diye
durum.setdefault("gecmis", [])         # bu oturumdaki puanlar


def ornek_notu_yukle():
    durum.ders_notu = (KOK / "ornekler" / "makine_ogrenmesi.md").read_text(encoding="utf-8")


def yeni_soru(ders_notu: str, soru_turu: str):
    with st.spinner("Notunu okuyup soru hazırlıyorum..."):
        paket = soru_uret(ders_notu, soru_turu, durum.sorulanlar)
    durum.paket, durum.paket_notu = paket, ders_notu
    durum.sonuc = durum.geri_bildirim = None
    durum.sorulanlar.append(paket.soru)
    durum.cevap = ""


def puan_metni(puan: float) -> str:
    return f"{puan:g}".replace(".", ",")


st.title("📝 Sınav Koçu")
st.write("Ders notunu yapıştır, açık uçlu soruyu cevapla, neyi eksik bıraktığını gör.")

calis, nasil = st.tabs(["Çalış", "Nasıl çalışıyor?"])

# ---------------------------------------------------------------------------
# Çalışma ekranı
# ---------------------------------------------------------------------------
with calis:
    st.subheader("1. Ders notun")
    st.button("Örnek notu kullan", on_click=ornek_notu_yukle)
    ders_notu = st.text_area(
        "Ders notu", key="ders_notu", height=220, max_chars=EN_COK_NOT, label_visibility="collapsed",
        placeholder="Çalıştığın konunun notunu buraya yapıştır...",
    )
    st.caption("Notun Google Gemini'ye gönderilir. Kişisel veya gizli bilgi yapıştırma.")
    soru_turu = st.selectbox("Soru türü", SORU_TURLERI)

    if st.button("Soru sor" if durum.paket is None else "Yeni soru sor", type="primary"):
        if len(ders_notu.strip()) < EN_AZ_NOT:
            st.warning(f"İyi bir soru için en az {EN_AZ_NOT} karakterlik not gerekli. "
                       f"Şu an {len(ders_notu.strip())} karakter var.")
        else:
            try:
                yeni_soru(ders_notu, soru_turu)
                st.rerun()
            except KocHatasi as hata:
                st.error(str(hata))

    if durum.paket:
        paket = durum.paket
        st.divider()
        st.subheader("2. Soru")
        st.info(paket.soru)
        cevap = st.text_area("Cevabın", key="cevap", height=180, max_chars=EN_COK_CEVAP,
                             placeholder="Sınavda yazacağın gibi yaz...")

        if st.button("Cevabımı değerlendir", type="primary"):
            if not cevap.strip():
                st.warning("Önce cevabını yaz.")
            else:
                try:
                    with st.spinner("Cevabını ölçütlere göre okuyorum..."):
                        sonuc = degerlendir(paket.soru, paket.olcutler, paket.ornek_cevap, cevap)
                    durum.sonuc, durum.geri_bildirim = sonuc, None
                    durum.degerlendirilen_cevap = cevap
                    durum.gecmis.append({"Soru": paket.soru, "Puan": sonuc.toplam})
                    with st.spinner("Çalışma önerini yazıyorum..."):
                        durum.geri_bildirim = geri_bildirim_ver(durum.paket_notu, paket.soru, cevap, sonuc)
                except KocHatasi as hata:
                    st.error(str(hata))

    if durum.paket and durum.sonuc:
        sonuc = durum.sonuc
        st.divider()
        st.subheader("3. Sonuç")
        st.metric("Puanın", f"{puan_metni(sonuc.toplam)} / {TOPLAM_PUAN}")
        st.progress(sonuc.toplam / TOPLAM_PUAN)

        for p in sonuc.puanlar:
            tam = p.olcut.en_yuksek_puan
            isaret = "✅" if p.puan == tam else ("❌" if p.puan == 0 else "🟡")
            with st.container(border=True):
                st.markdown(f"{isaret} **{p.olcut.ad}**: {puan_metni(p.puan)} / {tam}")
                if p.kanit and not p.kanit_dogrulandi:
                    st.write("⚠️ Modelin gösterdiği alıntı cevabında bulunamadı, bu yüzden puan verilmedi. "
                             "Bunun hata olduğunu düşünüyorsan cevabını yeniden değerlendir.")
                else:
                    st.write(p.gerekce)
                if p.kanit_dogrulandi:
                    st.caption(f"Cevabından: “{p.kanit}”")
                if p.puan < tam:
                    st.caption(f"Tam puan için: {p.olcut.aciklama}")

        gb = durum.geri_bildirim
        if gb:
            st.subheader("4. Ne yapmalısın?")
            st.write(gb.ozet)
            if gb.eksik_kavramlar:
                st.markdown("**Tekrar etmen gerekenler:** " + ", ".join(gb.eksik_kavramlar))
            st.write(gb.calisma_onerisi)
            st.info(f"🤔 {gb.dusunme_sorusu}")

        with st.expander("Örnek cevabı göster"):
            st.write(durum.paket.ornek_cevap)
        st.caption("Puanı bir yapay zekâ modeli veriyor ve yanılabilir. Son kararı ders notunla karşılaştırarak ver.")

    if len(durum.gecmis) > 1:
        with st.expander(f"Bu oturumdaki denemelerin ({len(durum.gecmis)})"):
            st.dataframe(pd.DataFrame(durum.gecmis), hide_index=True)

# ---------------------------------------------------------------------------
# Açıklama ekranı
# ---------------------------------------------------------------------------
with nasil:
    st.markdown(
        f"""
Uygulama **{MODEL}** modelini üç ayrı adımda kullanır. Her adımın çıktısı bir sonrakine girer
(**prompt chaining**).

1. **Soru üretme:** Ders notundan soru, puanlama ölçütleri ve örnek cevap çıkarır.
2. **Değerlendirme:** Cevabını her ölçüt için ayrı ayrı okur, önce cevabından kanıt bulur, sonra puan verir.
3. **Geri bildirim:** Eksik kaldığın ölçütlerden bir çalışma önerisi yazar.

Toplam puanı model değil Python kodu hesaplar. Modelin gösterdiği alıntının cevabında gerçekten geçip geçmediğini de
kod kontrol eder, geçmiyorsa o ölçüte puan vermez.
"""
    )
    st.markdown("#### Sistem promptları")
    for baslik, ad in [(f"1. Soru üretme ({SORU_PROMPTU[-2:]})", SORU_PROMPTU),
                       (f"2. Değerlendirme ({UYGULAMA_SURUMU})", f"degerlendirme_{UYGULAMA_SURUMU}"),
                       ("3. Geri bildirim", "geri_bildirim")]:
        with st.expander(baslik):
            st.code(prompt_oku(ad)[0], language=None, wrap_lines=True)
