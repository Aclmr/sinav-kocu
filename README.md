# Sınav Koçu

**Hazırlayan:** Emre Açıl (1306220081), Prompt Engineering dönem projesi

Ders notundan açık uçlu soru soran, öğrencinin cevabını ölçütlere göre puanlayan ve eksik kavramı gösteren yapay zekâ destekli web uygulaması.

## Problem

Sınava tek başına çalışan öğrenci, yazdığı cevabın yeterli olup olmadığını bilemez. Cevap anahtarı doğruyu gösterir ama neyin neden eksik kaldığını söylemez. Sınav Koçu her ölçüt için öğrencinin kendi cümlesinden kanıt göstererek puan verir.

## Nasıl çalışır?

```
ders notu ──> [1] soru üret ──> soru + ölçütler + örnek cevap
                                        │
             öğrencinin cevabı ──> [2] değerlendir ──> ölçüt puanları (toplamı Python hesaplar)
                                                              │
                                             [3] geri bildirim ──> çalışma önerisi
```

- **Model:** Gemini 3.5 Flash-Lite (`gemini-3.5-flash-lite`, ücretsiz katman)
- **Arayüz:** Streamlit

## Prompt teknikleri

| Teknik | Nerede? |
|---|---|
| Zero-shot | `prompts/degerlendirme_v1.md`: karşılaştırmanın başlangıç noktası |
| Role prompting | Sistem promptları: sınav hazırlayan ve kâğıt okuyan öğretim üyesi, çalışma koçu |
| Few-shot | `prompts/degerlendirme_v3.md`: başka derslerden üç çözülmüş puanlama örneği |
| Structured output | `src/semalar.py`: her adımın çıktısı şemaya uygun JSON |
| Prompt chaining | `src/koc.py`: soru üretme, değerlendirme ve geri bildirim adımları |

## Kurulum

Python 3.12 veya üstü gerekir.

```bash
git clone https://github.com/Aclmr/sinav-kocu.git
cd sinav-kocu
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux
pip install -r requirements.txt
copy .env.example .env          # macOS / Linux: cp .env.example .env
```

[Google AI Studio](https://aistudio.google.com/apikey)'dan ücretsiz bir API anahtarı alıp `.env` dosyasına yaz:

```
GEMINI_API_KEY=anahtarın
```

`.env` dosyası GitHub'a gönderilmez. Uygulamayı başlat:

```bash
streamlit run app/app.py
```

## Testler

Test setinde 6 soru ve 24 cevap var: iyi, eksik, yanlış ve modeli kandırmaya çalışan cevaplar. Önce bütün cevaplar elle puanlanır, sonra prompt sürümlerinin puanları bunlarla karşılaştırılır.

```bash
streamlit run testler/puanlama.py                          # elle puanlama
python testler/calistir.py v1 v2                           # geliştirme cevapları
```

Sorular ikiye ayrılır. `gelistirme` soruları prompt iyileştirilirken, `son_kontrol` soruları yalnızca en sonda kullanılır.

## Proje yapısı

```
app/        Streamlit uygulaması
prompts/    Bütün promptlar ve değerlendirme promptunun sürümleri
src/        gemini.py (API), semalar.py (JSON şemaları), koc.py (prompt zinciri)
testler/    Test seti, elle puanlama sayfası, test çalıştırıcısı ve sonuçlar
ornekler/   Denemek için örnek ders notu
```
