"""Пожелания покупателя («тихо», «рядом школа»).

Это не фильтр: объявления не отсеиваются, а те, где пожелание упомянуто, показываются выше.
Совпадение ищется только в тексте самого объявления (название, описание, ориентир).
Одни и те же выражения работают в Python (пометки на карточке) и в Postgres (порядок выдачи),
поэтому без \\b и других различающихся конструкций.
"""
import re

_END = "($|[^а-яёa-zəğışçöü])"
_START = "(^|[^а-яёa-zəğışçöü])"

# ключ (значение в API и у агента): (подпись az, выражение)
WISHES: dict[str, tuple[str, str]] = {
    "тихо": ("sakit", f"(тих(о|ий|ая|ое|ом|ой|ие)|спокойн[а-я]*|sakit){_END}"),
    "для семьи": ("ailə üçün", "(семейн|семьи|семье|семей|ailə)"),
    "школа": ("məktəb", "(школ|məktəb)"),
    "детский сад": ("uşaq bağçası", "(детсад|детск(ий|ого|им) сад|uşaq bağça)"),
    "парк": ("park", f"(парк(а|у|ом|е|и|ов)?|park(ı|ın|a|ı var)?){_END}"),
    "море": ("dəniz", "(у моря|на море|моря|морю|морем|dəniz)"),
    "парковка": ("parkinq", "(парковк|гараж|parkinq|qaraj)"),
    "студентам": ("tələbələr üçün", "(студент|tələbə)"),
    "гибкий график": ("çevik qrafik", "(гибк(ий|ого|им) график|свободн(ый|ого|ым) график|çevik qrafik|sərbəst qrafik)"),
    "ежедневная оплата": ("gündəlik ödəniş", "(ежедневн(ая|ой|ую) (оплат|выплат)|оплата каждый день|gündəlik ödəniş)"),
}
# в вакансиях «без опыта студентам» это не отрицание
_KEEP_WITHOUT = {"студентам", "гибкий график", "ежедневная оплата"}


def _patterns(name: str) -> tuple[str, str]:
    """(упоминание, отрицание): «не тихо», «школы рядом нет» совпадением не считаются."""
    word = WISHES[name][1]
    positive = _START + word
    deny = "не|нет" if name in _KEEP_WITHOUT else "не|нет|без|далеко от"
    negative = (
        f"{_START}({deny}) +([а-яё]+ +)?{word}"
        f"|{_START}{word}[а-яёa-zəğışçöü]*( +[а-яёa-zəğışçöü]+)? *(нет|далеко|yoxdur|deyil|uzaq)"
    )
    if name in _KEEP_WITHOUT:  # «студентов не берём»
        negative += f"|{_START}{word}[а-яёa-zəğışçöü]* +не "
    return positive, negative


def sql_patterns(name: str) -> tuple[str, str]:
    return _patterns(name)


def parse_wishes(raw: str | list[str] | None) -> list[str]:
    items = raw.split(",") if isinstance(raw, str) else raw or []
    names = list(dict.fromkeys(x.strip().lower() for x in items if x and x.strip()))
    if unknown := [x for x in names if x not in WISHES]:
        raise ValueError(f"Неизвестное пожелание: {', '.join(unknown)}. Есть: {', '.join(WISHES)}")
    return names


def matched(names: list[str], *texts: str | None) -> list[str]:
    text = " . ".join(t for t in texts if t).lower().replace("i̇", "i")
    out = []
    for name in names:
        positive, negative = _patterns(name)
        if re.search(positive, text) and not re.search(negative, text):
            out.append(name)
    return out
