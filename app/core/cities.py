"""Города и районы. Значения в базе русские; az только для показа. Неизвестный город отклоняется.
Принимает русские и азербайджанские названия, латиницу, падежные окончания («в Гяндже»)."""
import re

# (русское название, азербайджанское, [доп. написания])
CITIES: list[tuple[str, str, list[str]]] = [
    ("Баку", "Bakı", ["baku"]),
    ("Сумгаит", "Sumqayıt", ["sumgait", "sumqait"]),
    ("Хырдалан", "Xırdalan", ["khirdalan", "hirdalan"]),
    ("Гянджа", "Gəncə", ["ganja"]),
    ("Мингечевир", "Mingəçevir", ["mingachevir", "mingechevir"]),
    ("Ширван", "Şirvan", ["shirvan", "али-байрамлы", "alibayramli"]),
    ("Ленкорань", "Lənkəran", ["lankaran"]),
    ("Шеки", "Şəki", ["sheki"]),
    ("Нахчыван", "Naxçıvan", ["nakhchivan", "nakhichevan", "нахичевань"]),
    ("Евлах", "Yevlax", ["yevlakh"]),
    ("Габала", "Qəbələ", ["gabala"]),
    ("Губа", "Quba", ["guba", "куба"]),
    ("Хачмаз", "Xaçmaz", ["khachmaz"]),
    ("Лахыдж", "Lahıc", ["lahij", "лагидж"]),
    ("Шамахы", "Şamaxı", ["shamakhi", "shamaxi", "шемаха"]),
    ("Исмаиллы", "İsmayıllı", ["ismayilli"]),
    ("Гусар", "Qusar", ["gusar"]),
    ("Загатала", "Zaqatala", ["zagatala"]),
    ("Балакен", "Balakən", ["balaken"]),
    ("Огуз", "Oğuz", ["oguz"]),
    ("Гах", "Qax", ["gakh", "qakh"]),
    ("Товуз", "Tovuz", ["tovuz"]),
    ("Шамкир", "Şəmkir", ["shamkir"]),
    ("Газах", "Qazax", ["gazakh", "qazakh"]),
    ("Агстафа", "Ağstafa", ["agstafa"]),
    ("Барда", "Bərdə", ["barda"]),
    ("Агдам", "Ağdam", ["agdam"]),
    ("Агджабеди", "Ağcabədi", ["agjabedi"]),
    ("Агдаш", "Ağdaş", ["agdash"]),
    ("Геокчай", "Göyçay", ["goychay"]),
    ("Кюрдамир", "Kürdəmir", ["kurdamir"]),
    ("Имишли", "İmişli", ["imishli"]),
    ("Сальян", "Salyan", ["salyan"]),
    ("Нефтчала", "Neftçala", ["neftchala"]),
    ("Масаллы", "Masallı", ["masalli"]),
    ("Астара", "Astara", ["astara"]),
    ("Лерик", "Lerik", ["lerik"]),
    ("Джалилабад", "Cəlilabad", ["jalilabad"]),
    ("Сабирабад", "Sabirabad", ["sabirabad"]),
    ("Гобустан", "Qobustan", ["gobustan"]),
    ("Сиязань", "Siyəzən", ["siyazan"]),
    ("Шабран", "Şabran", ["shabran"]),
    ("Гедабек", "Gədəbəy", ["gadabay", "gedebek"]),
    ("Дашкесан", "Daşkəsən", ["dashkasan"]),
    ("Тертер", "Tərtər", ["terter"]),
    ("Физули", "Füzuli", ["fuzuli"]),
    ("Зангилан", "Zəngilan", ["zangilan"]),
    ("Шуша", "Şuşa", ["shusha"]),
    ("Ханкенди", "Xankəndi", ["khankendi"]),
    ("Лачин", "Laçın", ["lachin"]),
    ("Кельбаджар", "Kəlbəcər", ["kalbajar"]),
]

_FOLD = str.maketrans({"ı": "i", "ə": "e", "ö": "o", "ü": "u", "ç": "c", "ş": "s", "ğ": "g", "ё": "е", "й": "и"})
_STRIP = re.compile(r"^(г\.?|город|şəhər|sh\.?)\s+", re.IGNORECASE)


def _fold(s: str) -> str:
    return _STRIP.sub("", s.strip().lower().replace("i̇", "i")).translate(_FOLD).replace("'", "")


_EXACT: dict[str, str] = {}
for _ru, _az, _alt in CITIES:
    for _name in (_ru, _az, *_alt):
        _EXACT[_fold(_name)] = _ru
assert len(_EXACT) >= len(CITIES), "повтор названия города"
_STEMS = [(_fold(ru)[:-1], ru) for ru, _, _ in CITIES if len(ru) >= 4]
NAMES = [ru for ru, _, _ in CITIES]


def normalize_city(value: str) -> str:
    """'гяндже' -> 'Гянджа', 'Bakı' -> 'Баку'. ValueError, если города нет в списке."""
    text = _fold(str(value))
    if text in _EXACT:
        return _EXACT[text]
    matches = {ru for stem, ru in _STEMS if text.startswith(stem) and len(text) <= len(stem) + 3}
    if len(matches) == 1:
        return matches.pop()
    raise ValueError(f"Неизвестный город: {value}")


def cities_for_api() -> list[dict]:
    return [{"ru": ru, "az": az} for ru, az, _ in CITIES]
