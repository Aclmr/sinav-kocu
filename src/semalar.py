"""
Modelin döndüreceği JSON'un şekli (structured output).

Neden gerekli?
    Dil modeli normalde serbest metin yazar: "Bence 7 verirdim, çünkü..." Program bu metinden puanı
    güvenle okuyamaz. Aşağıdaki sınıfları Gemini'ye "cevabını bu şekilde ver" diye gönderiyoruz.
    Gelen JSON'u da Pydantic kontrol ediyor: alan eksikse veya tipi yanlışsa hata alıyoruz.

Alan sırası önemli:
    Model metni soldan sağa üretir. Değerlendirmede önce kanıt ve gerekçe, EN SON puan yazdırıyoruz.
    Böylece puan, yazılmış gerekçeye dayanıyor. Tersi olsaydı model puanı önce atıp sonra savunurdu.
"""

from pydantic import BaseModel, Field


class Olcut(BaseModel):
    ad: str = Field(description="Ölçütün kısa adı")
    aciklama: str = Field(description="Tam puan için cevapta ne bulunması gerektiği")
    en_yuksek_puan: int = Field(description="Bu ölçütten alınabilecek en yüksek puan")


class SoruPaketi(BaseModel):
    """Uygulamanın kullandığı son hâl: soru, ölçütler ve örnek cevap."""
    soru: str
    olcutler: list[Olcut]
    ornek_cevap: str


# Soru üretme adımında modelin dolduracağı ölçüt. Şart olan fikir ile yardımcı ifadeler ayrı alanlarda
# istenir ki model bütün ayrıntıları tek şartta toplamasın.
# Not: Alan adları, description metinleri ve sınıfın docstring'i de modele gider, yani promptun
# parçasıdır. Bu açıklama modele gitmesin diye docstring değil, yorum satırı olarak yazıldı.
class UretilenOlcut(BaseModel):
    ad: str = Field(description="Ölçütün kısa adı")
    temel_fikir: str = Field(description="Tam puan için yeterli olan tek fikir, tek kısa cümle")
    kabul_edilen_ifadeler: list[str] = Field(
        description="Aynı fikri anlatan 2-4 başka söyleyiş veya örnek. Bunlar şart değildir")
    en_yuksek_puan: int = Field(description="Bu ölçütten alınabilecek en yüksek puan")


class UretilenSoru(BaseModel):
    soru: str = Field(description="Açık uçlu sınav sorusu")
    olcutler: list[UretilenOlcut] = Field(description="3-5 ölçüt, puanlarının toplamı 10")
    ornek_cevap: str = Field(description="Bütün ölçütleri karşılayan örnek cevap")


class OlcutSonucu(BaseModel):
    olcut_no: int = Field(description="Ölçütün verilen listedeki numarası")
    kanit: str = Field(description="Öğrencinin cevabından birebir alıntı, yoksa boş metin")
    gerekce: str = Field(description="Puanın bir cümlelik gerekçesi")
    puan: float = Field(description="Bu ölçüt için verilen puan")


class Degerlendirme(BaseModel):
    sonuclar: list[OlcutSonucu] = Field(description="Her ölçüt için bir sonuç, ölçüt sırasıyla")


class GeriBildirim(BaseModel):
    ozet: str
    eksik_kavramlar: list[str]
    calisma_onerisi: str
    dusunme_sorusu: str
