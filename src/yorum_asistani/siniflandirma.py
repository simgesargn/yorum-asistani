# Oy ile kategoriyi ayrı tutuyorum.
# "B olsun, yeni bölüm ne zaman?" hem B oyu hem de cevap bekleyen bir soru.

import re
from typing import NamedTuple

from .metin import kucult, sadelestir

KATEGORILER = ("oy", "soru", "ovgu", "elestiri", "spam", "diger")


class Sonuc(NamedTuple):
    kategori: str
    oy: str | None


_EMOJI_HARF = {"🅰️": " A ", "🅰": " A ", "🅱️": " B ", "🅱": " B "}
_EK = r"(?:['’](?:yi|ye|ya|nin|dan|den|ci|dir|e|i|a))?"
_OY_SOZU = (
    r"(?:sikki\w*|secene\w+|olsun|olmali|diyorum|derim|dedim|seciyorum|sectim|secsin|"
    r"istiyorum|kazansin|cunku|kesinlikle|bence|tabii?\s*ki|tarafi\w*|takimi\w*)"
)
_ON_SOZ = r"(?:oyum|bence|kesinlikle|tabii?\s*ki|cevabim|secimim|secenek|sik|ben)"


def oy_bul(metin: str, secenekler: tuple[str, ...] = ("A", "B", "C")) -> str | None:
    for emoji, harf in _EMOJI_HARF.items():
        metin = metin.replace(emoji, harf)
    # sadelestir() ç harfini c yapıyor, tek başına "ç" C oyu sayılmasın
    metin = re.sub(r"(?<!\w)[çÇ](?!\w)", "_", metin)
    sade = sadelestir(metin)
    # "A değil B" yazdıysa oyu B, "C olmasın" yazdıysa oy yok
    olumsuz = rf"(?<!\w)([a-z]){_EK}\s+(?:sikki\s+)?(?:degil|olmasin|istemiyorum)\b"
    for eslesme in re.finditer(olumsuz, sade):
        bas, son = eslesme.span()
        bosluk = " " * (son - bas)
        sade = sade[:bas] + bosluk + sade[son:]
        metin = metin[:bas] + bosluk + metin[son:]

    harfler = "".join(secenekler).lower()
    if re.search(rf"(?<!\w)[{harfler}]\s+(?:ya da|yada|veya|ve|ile)\s+[{harfler}](?!\w)", sade):
        return None

    bulunan = set()
    for secenek in secenekler:
        h = secenek.lower()
        yalniz = rf"(?<!\w){h}{_EK}(?!\w)"
        kaliplar = (
            rf"^\W*{h}(?:\W+{h})*\W*$",  # A / a!!! / A A A
            rf"{yalniz}\s+{_OY_SOZU}",  # B olsun
            rf"\b{_ON_SOZ}\W+{yalniz}(?=\W*$|\s*[.,!\n]|\s+{_OY_SOZU})",  # bence C
        )
        # büyük harfle yazılmış oy, cümlenin başında ya da sonunda
        buyuk_harf = (
            rf"^\W*{secenek}{_EK}\s*[.,!:)\-\n]",
            rf"(?<!\w){secenek}\W*$",
        )
        if any(re.search(k, sade) for k in kaliplar) or any(
            re.search(k, metin) for k in buyuk_harf
        ):
            bulunan.add(secenek)

    # "A mı olacak?" oy değil, soru
    for secenek in list(bulunan):
        if re.search(rf"(?<!\w){secenek.lower()}\s+m[iu]\b", sade):
            bulunan.discard(secenek)
    # hem A hem B yazmışsa hangisi olduğunu bilemeyiz, saymıyoruz
    return bulunan.pop() if len(bulunan) == 1 else None


_SPAM = re.compile(
    r"https?://|www\.|\bt\.me/|\bwa\.me/|whatsapp|telegram|sub4sub|takiplesel\w*|"
    r"karsilikli (?:abone|takip)|kanalim[ai] (?:da |de )?(?:abone|bak|bekle|ugra)|"
    r"abone olana abone|profilime (?:bak|tikla)|kolay para|para kazan\w*|bahis|casino|"
    r"takipci (?:sat|kazan)\w*"
)
_SORU_SOZU = re.compile(
    r"\b(?:ne zaman|neden|nicin|niye|nasil|nerede|nereden|nereye|kac|kim|kimin|hangi\w*|"
    r"acaba|m[iu](?:sin|siniz|yim|yiz|ydi|ydu)?)\b"
)
_OVGU = re.compile(
    r"\b(?:guzel\w*|harika\w*|super\w*|bayil\w+|efsane\w*|muhtesem\w*|mukemmel\w*|"
    r"cok iyi\w*|en iyi\w*|begendim|sevdim|seviyorum|basarili\w*|eline saglik|"
    r"ellerine saglik|emegine saglik|tebrik\w*|kaliteli\w*|bagimlisi\w*)"
)
_OVGU_EMOJI = re.compile("[❤💜💙💚💛🧡🖤💕💖😍🥰👏🔥]")
_ELESTIRI = re.compile(
    r"\b(?:kotu\w*|sikici\w*|sikildim|begenmedim|sevmedim|sacma\w*|berbat\w*|"
    r"ses(?:i|ler)? (?:cok )?(?:kisik|az)|cok (?:kisa|hizli|yavas|uzun)\w*|"
    r"anlasilmiyor|olmamis|yakismamis|hayal kirikligi|gereksiz\w*|kalitesiz\w*|mantiksiz\w*)"
)
_OLUMSUZ_OVGU = re.compile(r"\b(?:guzel|iyi|harika|basarili|kaliteli) (?:degil|olmamis)\w*")
_OLUMLU_ELESTIRI = re.compile(r"\b(?:kotu|sikici|sacma) degil\w*|\bhic sikilmadim\b")


def siniflandir(metin: str, secenekler: tuple[str, ...] = ("A", "B", "C")) -> Sonuc:
    sade = sadelestir(metin)
    if _SPAM.search(sade):
        return Sonuc("spam", None)

    oy = oy_bul(metin, secenekler)
    if "?" in metin or _SORU_SOZU.search(sade):
        return Sonuc("soru", oy)
    if oy:
        return Sonuc("oy", oy)

    if _OLUMSUZ_OVGU.search(sade):
        return Sonuc("elestiri", None)
    olumlu = bool(_OLUMLU_ELESTIRI.search(sade))
    if _ELESTIRI.search(_OLUMLU_ELESTIRI.sub(" ", sade)):
        return Sonuc("elestiri", None)
    if olumlu or _OVGU.search(sade) or _OVGU_EMOJI.search(kucult(metin)):
        return Sonuc("ovgu", None)
    return Sonuc("diger", None)
