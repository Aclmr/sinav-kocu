"""
Gemini API ile konuşan tek yer. Projenin geri kalanı modele yalnızca `sor` fonksiyonuyla ulaşır.

Neden temperature (rastgelelik) ayarı yok?
    Google, Gemini 3.5 Flash-Lite'ta temperature, top_p ve top_k ayarlarını kullanımdan kaldırdı:
    gönderilse de yok sayılıyor. Yani aynı cevaba her seferinde aynı puanı garanti edemiyoruz.
    Bu yüzden testlerde her cevabı üç kez puanlatıp tutarlılığı ayrıca ölçüyoruz.
"""

import os
import random
import time
from functools import lru_cache
from pathlib import Path

import httpx2
from dotenv import load_dotenv
from google import genai
from google.genai import errors, types
from pydantic import BaseModel, ValidationError

KOK = Path(__file__).resolve().parents[1]
MODEL = "gemini-3.5-flash-lite"

# 429: istek sınırı doldu. 500/503/504: Google tarafında geçici sorun. Bunlarda beklemek işe yarar.
GECICI_HATALAR = {429, 500, 503, 504}


class KocHatasi(Exception):
    """Kullanıcıya olduğu gibi gösterilebilecek, Türkçe açıklamalı hata."""


@lru_cache(maxsize=1)
def _istemci() -> genai.Client:
    load_dotenv(KOK / ".env")
    anahtar = os.getenv("GEMINI_API_KEY", "").strip()
    if not anahtar:
        raise KocHatasi(
            "API anahtarı bulunamadı. Proje klasöründeki .env dosyasına GEMINI_API_KEY=... satırını ekle."
        )
    return genai.Client(api_key=anahtar)


def _hata_mesaji(hata: errors.APIError) -> str:
    if hata.code == 429:
        return "Gemini istek sınırı doldu. Bir dakika bekleyip tekrar dene. Sürerse günlük sınır dolmuş olabilir."
    if hata.code in (400, 401, 403) and "api key" in str(hata.message).lower():
        return "API anahtarı geçersiz görünüyor. .env dosyasındaki anahtarı kontrol et."
    return f"Gemini hata döndürdü ({hata.code}): {hata.message}"


def sor(sistem: str, kullanici: str, sema: type[BaseModel] | None = None, deneme: int = 4):
    """
    Modele bir istek gönderir.

    sistem     : sistem promptu (modelin rolü ve kalıcı kuralları)
    kullanici  : bu isteğe özel içerik (soru, cevap, ders notu...)
    sema       : verilirse cevap bu Pydantic sınıfına uygun JSON olarak istenir ve nesne döner,
                 verilmezse düz metin döner
    """
    ayar = types.GenerateContentConfig(system_instruction=sistem or None)
    if sema is not None:
        ayar.response_mime_type = "application/json"
        ayar.response_schema = sema

    for i in range(deneme):
        son_deneme = i == deneme - 1
        try:
            cevap = _istemci().models.generate_content(model=MODEL, contents=kullanici, config=ayar)
            metin = cevap.text
            if not metin:
                raise ValueError("boş cevap")
            return sema.model_validate_json(metin) if sema else metin
        except errors.APIError as hata:
            if hata.code not in GECICI_HATALAR or son_deneme:
                raise KocHatasi(_hata_mesaji(hata)) from hata
            # Her denemede daha uzun bekle: ~5, 10, 20 saniye (exponential backoff)
            time.sleep(5 * 2**i + random.random())
        except (ValidationError, ValueError) as hata:
            if son_deneme:
                raise KocHatasi("Model beklenen formatta cevap vermedi. Tekrar dene.") from hata
        except httpx2.HTTPError as hata:
            if son_deneme:
                raise KocHatasi("Gemini'ye bağlanılamadı. İnternet bağlantını kontrol et.") from hata
            time.sleep(2)
