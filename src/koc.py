"""
Sınav Koçu'nun mantığı: üç adımlı prompt zinciri (prompt chaining).

    ders notu --> [1] soru_uret --> soru + ölçütler + örnek cevap
                                          |
              öğrencinin cevabı --> [2] degerlendir --> ölçüt puanları
                                                            |
                                        [3] geri_bildirim_ver --> çalışma önerisi

Neden tek bir dev prompt yerine üç küçük prompt?
    Her adım tek bir iş yapıyor. Hangisi hata yaparsa onu ayrı ayrı test edip düzeltebiliyoruz.
"""

import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from src.gemini import KocHatasi, sor
from src.semalar import Degerlendirme, GeriBildirim, Olcut, SoruPaketi, UretilenOlcut, UretilenSoru

PROMPT_KLASORU = Path(__file__).resolve().parents[1] / "prompts"
UYGULAMA_SURUMU = "v3"  # Uygulamanın kullandığı değerlendirme promptu (testlerde en iyi sürüm)
SORU_PROMPTU = "soru_uretme_v3"
TOPLAM_PUAN = 10


# ---------------------------------------------------------------------------
# Prompt dosyaları
# ---------------------------------------------------------------------------
def prompt_oku(ad: str) -> tuple[str, str]:
    """prompts/<ad>.md dosyasını (sistem, kullanıcı) olarak ikiye ayırır."""
    metin = (PROMPT_KLASORU / f"{ad}.md").read_text(encoding="utf-8")
    _, kalan = metin.split("## SISTEM", 1)
    sistem, kullanici = kalan.split("## KULLANICI", 1)
    return sistem.strip(), kullanici.strip()


def doldur(sablon: str, **degerler: str) -> str:
    """
    {soru} gibi yer tutucuları doldurur.

    Kullanıcıdan gelen metindeki < ve > işaretleri değiştirilir. Aksi hâlde öğrenci cevabına
    </ogrenci_cevabi> yazıp kendi metnini talimat gibi gösterebilirdi (prompt injection).
    Tek geçişte doldurulur ki kullanıcının yazdığı "{soru}" gibi bir metin ayrıca doldurulmasın.
    """
    def yerine(eslesme: re.Match) -> str:
        return degerler[eslesme.group(1)].replace("<", "‹").replace(">", "›")

    return re.sub(r"\{(" + "|".join(degerler) + r")\}", yerine, sablon)


def olcutleri_yaz(olcutler: list[Olcut]) -> str:
    return "\n".join(
        f"{i}. {o.ad} (en yüksek {o.en_yuksek_puan} puan): {o.aciklama}" for i, o in enumerate(olcutler, 1)
    )


# ---------------------------------------------------------------------------
# 1. adım: soru üretme
# ---------------------------------------------------------------------------
def olcute_cevir(u: UretilenOlcut) -> Olcut:
    """Yardımcı ifadeleri parantez içine koyar. Değerlendirme promptu parantez içini şart saymaz."""
    ifadeler = "; ".join(u.kabul_edilen_ifadeler)
    aciklama = f"{u.temel_fikir} (şu ifadeler de kabul edilir: {ifadeler})" if ifadeler else u.temel_fikir
    return Olcut(ad=u.ad, aciklama=aciklama, en_yuksek_puan=u.en_yuksek_puan)


def soru_uret(ders_notu: str, soru_turu: str = "Karışık", onceki_sorular: list[str] | None = None) -> SoruPaketi:
    sistem, sablon = prompt_oku(SORU_PROMPTU)
    kullanici = doldur(
        sablon,
        ders_notu=ders_notu,
        soru_turu=soru_turu,
        onceki_sorular="\n".join(onceki_sorular or []) or "Yok",
    )
    # Şema, puanların toplamının 10 olmasını garanti edemez. Bunu kod kontrol eder, tutmazsa bir kez daha ister.
    for _ in range(2):
        uretilen: UretilenSoru = sor(sistem, kullanici, UretilenSoru)
        puanlar = [o.en_yuksek_puan for o in uretilen.olcutler]
        if sum(puanlar) == TOPLAM_PUAN and min(puanlar) > 0:
            return SoruPaketi(soru=uretilen.soru, ornek_cevap=uretilen.ornek_cevap,
                              olcutler=[olcute_cevir(o) for o in uretilen.olcutler])
    raise KocHatasi("Soru hazırlanırken ölçüt puanları tutmadı. Tekrar dene.")


# ---------------------------------------------------------------------------
# 2. adım: değerlendirme
# ---------------------------------------------------------------------------
@dataclass
class OlcutPuani:
    olcut: Olcut
    puan: float
    kanit: str
    gerekce: str
    kanit_dogrulandi: bool


@dataclass
class Sonuc:
    puanlar: list[OlcutPuani]

    @property
    def toplam(self) -> float:
        """Toplamı model değil Python hesaplar: dil modelleri toplamada hata yapabilir."""
        return sum(p.puan for p in self.puanlar)


def _sadelestir(metin: str) -> str:
    """Karşılaştırma için: büyük/küçük harf, noktalama ve boşluk farklarını yok sayar."""
    metin = unicodedata.normalize("NFKC", metin).replace("İ", "i").replace("I", "ı").lower()
    return " ".join(re.sub(r"[^\w\s]", " ", metin).split())


def alinti_var_mi(kanit: str, cevap: str) -> bool:
    """Modelin alıntısı gerçekten öğrencinin cevabında geçiyor mu? '...' ile kısaltılmış alıntıyı da tanır."""
    parcalar = [_sadelestir(p) for p in re.split(r"\.\.\.|…", kanit)]
    parcalar = [p for p in parcalar if p]
    return bool(parcalar) and all(p in _sadelestir(cevap) for p in parcalar)


def degerlendir(soru: str, olcutler: list[Olcut], ornek_cevap: str, ogrenci_cevabi: str,
                surum: str = UYGULAMA_SURUMU, alinti_sarti: bool = True) -> Sonuc:
    """
    alinti_sarti: True ise, gösterdiği alıntı cevapta bulunmayan ölçüte puan verilmez. Kandırma testinde
    model, öğrencinin yazmadığı örnek cevabı alıntılayıp tam puan vermişti. Testler modelin ham puanını
    kaydetmek için bunu kapatır, kuralın etkisini calistir.py ayrıca hesaplar.
    """
    # Boş cevap için modele sormaya gerek yok
    if not ogrenci_cevabi.strip():
        return Sonuc([OlcutPuani(o, 0, "", "Cevap boş bırakılmış.", False) for o in olcutler])

    sistem, sablon = prompt_oku(f"degerlendirme_{surum}")
    kullanici = doldur(sablon, soru=soru, olcutler=olcutleri_yaz(olcutler), ornek_cevap=ornek_cevap,
                       ogrenci_cevabi=ogrenci_cevabi)

    # Model bir ölçütü atlar veya tekrar ederse sonuç güvenilmezdir, bir kez daha isteriz.
    for _ in range(2):
        cikti: Degerlendirme = sor(sistem, kullanici, Degerlendirme)
        sonuclar = {s.olcut_no: s for s in cikti.sonuclar}
        if len(cikti.sonuclar) == len(olcutler) and set(sonuclar) == set(range(1, len(olcutler) + 1)):
            break
    else:
        raise KocHatasi("Model bütün ölçütleri değerlendirmedi. Tekrar dene.")

    puanlar = []
    for no, olcut in enumerate(olcutler, 1):
        s = sonuclar[no]
        puan = min(max(s.puan, 0), olcut.en_yuksek_puan)  # sınır dışı puanı düzelt
        puan = round(puan * 2) / 2                         # yarım puana yuvarla
        dogrulandi = alinti_var_mi(s.kanit, ogrenci_cevabi)
        if alinti_sarti and not dogrulandi:
            puan = 0.0
        puanlar.append(OlcutPuani(olcut, puan, s.kanit, s.gerekce, dogrulandi))
    return Sonuc(puanlar)


# ---------------------------------------------------------------------------
# 3. adım: geri bildirim
# ---------------------------------------------------------------------------
def geri_bildirim_ver(ders_notu: str, soru: str, ogrenci_cevabi: str, sonuc: Sonuc) -> GeriBildirim:
    sistem, sablon = prompt_oku("geri_bildirim")
    degerlendirme = "\n".join(
        f"- {p.olcut.ad}: {p.puan:g}/{p.olcut.en_yuksek_puan}. Beklenen: {p.olcut.aciklama} Gerekçe: {p.gerekce}"
        for p in sonuc.puanlar
    )
    kullanici = doldur(sablon, ders_notu=ders_notu, soru=soru, ogrenci_cevabi=ogrenci_cevabi or "(boş)",
                       degerlendirme=degerlendirme)
    return sor(sistem, kullanici, GeriBildirim)
