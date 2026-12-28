"""Rapordaki grafiği testler/sonuclar/ozet.csv dosyasından çizer. Ek olarak: pip install matplotlib"""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

KOK = Path(__file__).resolve().parents[1]
ozet = pd.read_csv(KOK / "testler" / "sonuclar" / "ozet.csv")
ozet = ozet[ozet.surum.isin(["v1", "v2", "v3"])]  # v3+kod bu iki bölümde v3 ile aynı
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11})

fig, eksenler = plt.subplots(1, 2, figsize=(8.4, 2.5), sharex=True, sharey=True)
for eksen, bolum, baslik in zip(eksenler, ["gelistirme", "son_kontrol"],
                                ["Geliştirme (12 cevap)", "Son kontrol (12 yeni cevap)"]):
    veri = ozet[ozet.bolum == bolum].sort_values("surum", ascending=False)
    eksen.barh(veri.surum, veri.ortalama_fark, height=0.5, color="#257de0")
    for y, deger in enumerate(veri.ortalama_fark):
        eksen.text(deger + 0.03, y, f"{deger:.2f}".replace(".", ","), va="center", color="#191919")
    eksen.set_title(baslik, loc="left", fontsize=11, color="#191919")
    eksen.set_xlim(0, 1.6)
    eksen.set_xticks([])
    eksen.spines[["top", "right", "bottom"]].set_visible(False)
    eksen.spines["left"].set_color("#cccccc")
    eksen.tick_params(length=0, colors="#666666")
fig.supxlabel("Elle verilen puandan ortalama fark (düşük olan iyi)", fontsize=10, color="#666666")
fig.tight_layout()
fig.savefig(KOK / "rapor" / "gorseller" / "ortalama-fark.png", dpi=200)
