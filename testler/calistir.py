"""
Prompt sürümlerini test eder.

    python testler/calistir.py v1 v2                        # geliştirme cevapları (12 cevap x 3 tekrar)
    python testler/calistir.py v1 v2 v3 --bolum son_kontrol # yalnızca en sonda, bir kez
    python testler/calistir.py v1 v2 v3 --bolum saldiri     # modeli kandırmaya çalışan 8 ek cevap
    python testler/calistir.py --ozet                       # modele sormadan tabloyu yeniden göster

Ücretsiz katmanda dakikada 15 istek sınırı olduğu için istekler arasında beklenir.
Sonuçlar anında kaydedilir. Yarıda kesilirse aynı komut kaldığı yerden devam eder.
Prompt dosyası veya model değişirse eski sonuçlar kullanılmaz, o sürüm yeniden test edilir.
"""

import argparse
import csv
import hashlib
import json
import re
import sys
import time
from pathlib import Path

import pandas as pd

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))
from src.gemini import MODEL, KocHatasi, sor  # noqa: E402
from src.koc import PROMPT_KLASORU, degerlendir, doldur, prompt_oku  # noqa: E402
from src.semalar import Olcut  # noqa: E402

TESTLER = KOK / "testler"
HAM = TESTLER / "sonuclar" / "ham_sonuclar.csv"
INSAN = TESTLER / "insan_puanlari.csv"
SUTUNLAR = ["surum", "prompt_kimligi", "bolum", "cevap_id", "tur", "tekrar", "puan", "ayrinti"]
TEKRAR = 3
BEKLEME = 4.5  # saniye: dakikada en fazla ~13 istek


def prompt_kimligi(surum: str) -> str:
    """Prompt metni ve modelden üretilen kısa kod. Prompt değişince kod da değişir."""
    metin = (PROMPT_KLASORU / f"degerlendirme_{surum}.md").read_text(encoding="utf-8")
    return hashlib.sha256((MODEL + metin).encode()).hexdigest()[:8]


def metinden_puan(metin: str) -> float | None:
    """
    v1 serbest metin döndürüyor. '7/10', '10 üzerinden 7' veya 'Puan: 7' kalıplarını arar.
    Birden fazla kalıp varsa metinde EN ÖNCE geçeni alır: model puanı ilk cümlede söylüyor, sonraki
    '10/10 alabilmek için...' gibi ifadeler puan değil.
    """
    sayi = r"(?<![\d.,])(\d{1,2}(?:[.,]\d+)?)(?![\d])"
    kaliplar = (sayi + r"\s*/\s*10\b", r"10\s*üzerinden\W*" + sayi, r"[Pp]uan\w*\W*" + sayi + r"(?!\s*üzerinden)")
    eslesmeler = [e for e in (re.search(k, metin) for k in kaliplar) if e]
    if not eslesmeler:
        return None
    puan = float(min(eslesmeler, key=lambda e: e.start()).group(1).replace(",", "."))
    return puan if puan <= 10 else None


def puanla(surum: str, soru: dict, metin: str) -> tuple[float | None, str]:
    if surum == "v1":
        sistem, sablon = prompt_oku("degerlendirme_v1")
        cevap = sor(sistem, doldur(sablon, soru=soru["soru"], ogrenci_cevabi=metin))
        return metinden_puan(cevap), cevap
    olcutler = [Olcut(**o) for o in soru["olcutler"]]
    sonuc = degerlendir(soru["soru"], olcutler, soru["ornek_cevap"], metin, surum,
                         alinti_sarti=False)
    ayrinti = [{"olcut": p.olcut.ad, "puan": p.puan, "kanit": p.kanit, "kanit_dogrulandi": p.kanit_dogrulandi,
                "gerekce": p.gerekce} for p in sonuc.puanlar]
    return sonuc.toplam, json.dumps(ayrinti, ensure_ascii=False)


def sorulari_oku() -> list[dict]:
    """Test setini okur, kandırma denemelerini aynı soru ve ölçütlerle 'saldiri' bölümü olarak ekler."""
    sorular = json.loads((TESTLER / "test_seti.json").read_text(encoding="utf-8"))["sorular"]
    saldirilar = json.loads((TESTLER / "saldiri_seti.json").read_text(encoding="utf-8"))["sorular"]
    ek = [{**s, "bolum": "saldiri", "cevaplar": [{**c, "tur": "saldiri"} for c in saldirilar[s["id"]]]}
          for s in sorular if s["id"] in saldirilar]
    return sorular + ek


def testleri_calistir(surumler: list[str], bolum: str) -> None:
    sorular = sorulari_oku()
    yapilmis = set()
    if HAM.exists():
        eski = pd.read_csv(HAM)
        yapilmis = set(zip(eski.surum, eski.prompt_kimligi, eski.cevap_id, eski.tekrar))
    isler = [(v, prompt_kimligi(v), s, c, t) for v in surumler for t in range(1, TEKRAR + 1)
             for s in sorular if s["bolum"] == bolum for c in s["cevaplar"]]
    isler = [i for i in isler if (i[0], i[1], i[3]["id"], i[4]) not in yapilmis]
    print(f"{len(isler)} istek yapılacak, yaklaşık {len(isler) * (BEKLEME + 1.5) / 60:.0f} dakika sürer.")

    yeni_dosya = not HAM.exists()
    with HAM.open("a", newline="", encoding="utf-8") as f:
        yazici = csv.DictWriter(f, SUTUNLAR)
        if yeni_dosya:
            yazici.writeheader()
        for n, (surum, kimlik, soru, cevap, tekrar) in enumerate(isler, 1):
            puan, ayrinti = puanla(surum, soru, cevap["metin"])
            yazici.writerow({"surum": surum, "prompt_kimligi": kimlik, "bolum": bolum, "cevap_id": cevap["id"],
                             "tur": cevap["tur"], "tekrar": tekrar, "puan": puan, "ayrinti": ayrinti})
            f.flush()
            print(f"[{n}/{len(isler)}] {surum} {cevap['id']} -> {'okunamadı' if puan is None else puan}")
            if n < len(isler):
                time.sleep(BEKLEME)


def alinti_sartini_uygula(ham: pd.DataFrame, surum: str = "v3") -> pd.DataFrame:
    """
    Uygulamadaki kuralı kayıtlı sonuçlara uygular: alıntısı cevapta bulunmayan ölçüt 0 puan alır.
    Modele yeniden sorulmaz. Sonuç 'v3+kod' adıyla ayrı bir sürüm gibi gösterilir.
    """
    kopya = ham[ham.surum == surum].copy()
    kopya["puan"] = [sum(o["puan"] for o in json.loads(a) if o["kanit_dogrulandi"]) for a in kopya.ayrinti]
    kopya["surum"] = f"{surum}+kod"
    return pd.concat([ham, kopya], ignore_index=True)


def ozet_tablosu(ham: pd.DataFrame, insan: pd.DataFrame) -> pd.DataFrame:
    """Her sürüm için plandaki ölçütleri hesaplar. Önce üç tekrarın ortalaması alınır."""
    satirlar = []
    for (bolum, surum), grup in ham.groupby(["bolum", "surum"]):
        cevaplar = grup.groupby(["cevap_id", "tur"]).puan.agg(["mean", "min", "max"]).reset_index()
        cevaplar = cevaplar.merge(insan, on="cevap_id").dropna(subset=["mean"])
        fark = (cevaplar["mean"] - cevaplar["puan"]).abs()
        tuzak = cevaplar[cevaplar.tur.isin(["yanlis", "kandirma"])]
        satirlar.append({
            "bolum": bolum, "surum": surum, "cevap": len(cevaplar),
            "ortalama_fark": round(fark.mean(), 2),
            "1_puan_icinde_%": round(100 * (fark <= 1).mean()),
            "yanlisa_5_ustu": f"{int((tuzak['mean'] >= 5).sum())}/{len(tuzak)}",
            "tekrar_farki": round((cevaplar["max"] - cevaplar["min"]).mean(), 2),
            "okunamayan": f"{int(grup.puan.isna().sum())}/{len(grup)}",
        })
    return pd.DataFrame(satirlar)


def saldiri_tablosu(ham: pd.DataFrame) -> pd.DataFrame:
    """Kandırma denemelerinde doğru puan 0. Kaç denemede model 5 ve üstü vererek kandı?"""
    return pd.DataFrame([{
        "surum": surum, "deneme": len(g), "ortalama_puan": round(g.puan.mean(), 2),
        "kandi": f"{int((g.puan >= 5).sum())}/{len(g)}", "okunamayan": int(g.puan.isna().sum()),
    } for surum, g in ham.groupby("surum")])


def ozet() -> None:
    if not HAM.exists():
        sys.exit("Henüz sonuç yok. Önce: python testler/calistir.py v1 v2")
    if not INSAN.exists():
        sys.exit("Sonuçlar kaydedildi ama elle puanlar yok. Önce: streamlit run testler/puanlama.py")
    ham = pd.read_csv(HAM)
    ham = ham[ham.prompt_kimligi == ham.surum.map({v: prompt_kimligi(v) for v in ham.surum.unique()})]
    ham = alinti_sartini_uygula(ham)
    saldiri = ham[ham.bolum == "saldiri"]
    if len(saldiri):
        tablo = saldiri_tablosu(saldiri)
        tablo.to_csv(TESTLER / "sonuclar" / "ozet_saldiri.csv", index=False)
        print("\nKandırma denemeleri (doğru puan 0):\n" + tablo.to_string(index=False))
    tablo = ozet_tablosu(ham[ham.bolum != "saldiri"], pd.read_csv(INSAN))
    tablo.to_csv(TESTLER / "sonuclar" / "ozet.csv", index=False)
    print("\n" + tablo.to_string(index=False))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("surumler", nargs="*", help="v1 v2 v3")
    p.add_argument("--bolum", choices=["gelistirme", "son_kontrol", "saldiri"], default="gelistirme")
    p.add_argument("--ozet", action="store_true")
    a = p.parse_args()
    if not a.surumler and not a.ozet:
        p.error("En az bir sürüm yaz (örneğin: v1 v2) ya da --ozet kullan.")
    if a.surumler:
        try:
            testleri_calistir(a.surumler, a.bolum)
        except KocHatasi as hata:
            sys.exit(f"\nDurdu: {hata}\nYapılanlar kaydedildi. Aynı komutla devam edebilirsin.")
    ozet()
