# Türkçe karakterlerle ilgili küçük yardımcılar

import re
import unicodedata

_KUCULT = str.maketrans({"I": "ı", "İ": "i"})
_SADELES = str.maketrans("çğıöşüâîû", "cgiosuaiu")
_KONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]")


def temizle(metin: str) -> str:
    # görünmeyen kontrol karakterleri terminali bozuyor, baştan atıyoruz
    return _KONTROL.sub("", unicodedata.normalize("NFC", metin.replace("\r\n", "\n"))).strip()


def kucult(metin: str) -> str:
    # Python'un lower() fonksiyonu I harfini i yapıyor, Türkçede ı olmalı
    return unicodedata.normalize("NFC", metin).translate(_KUCULT).lower()


def sadelestir(metin: str) -> str:
    # "çok GÜZEL" yazan da var "cok guzel" yazan da, ikisi aynı sayılsın
    return kucult(metin).translate(_SADELES)
