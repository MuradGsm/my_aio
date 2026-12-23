"""Просьба заплатить за трудоустройство в тексте вакансии: частый признак обмана.

Только предупреждение, объявление не блокируется. Фразы с отрицанием («без взносов») не считаются.
"""
import re

_ASK = re.compile(
    r"(вступительн|регистрационн)\w* +(взнос|плат|сбор)|предоплат|(внести|внесите|нужен|оставить) +залог|залог за "
    r"|(оплатить|оплатите|заплатить|заплатите) |платн\w+ +(обучени|регистраци|оформлени)|(обучение|регистрация) +платн"
    r"|(переведите|перевести) +(деньги|\d)|qeydiyyat haqq|ilkin ödəniş|ödəniş etməli|pul köçür|\bbeh\b|depozit"
)
_DENY = re.compile(r"\b(без|не|нет)\b|yoxdur|tələb olunmur|deyil|ödənişsiz")


def asks_money(*texts: str | None) -> bool:
    text = ". ".join(t for t in texts if t).lower().replace("i̇", "i")
    return any(_ASK.search(part) and not _DENY.search(part) for part in re.split(r"[.!?;,\n]+", text))
