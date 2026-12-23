"""Локация внутри Баку, общая для всех разделов: метро и посёлок. Значения в базе русские, az для показа.
Списки: дополняйте здесь, миграция не нужна."""
import re

from .cities import _fold

BAKU = "Баку"

# (русское, азербайджанское, [другие написания])
METRO: list[tuple[str, str, list[str]]] = [
    ("Ичеришехер", "İçərişəhər", ["icheri sheher"]),
    ("Сахил", "Sahil", []),
    ("28 Мая", "28 May", ["28 мая"]),
    ("Гянджлик", "Gənclik", []),
    ("Нариман Нариманов", "Nəriman Nərimanov", ["Нариманов", "Nərimanov"]),
    ("Бакмил", "Bakmil", []),
    ("Улдуз", "Ulduz", []),
    ("Кёроглу", "Koroğlu", []),
    ("Гара Гараев", "Qara Qarayev", ["Кара Караев"]),
    ("Нефтчиляр", "Neftçilər", []),
    ("Халглар Достлугу", "Xalqlar Dostluğu", []),
    ("Ахмедлы", "Əhmədli", ["Ахмедли"]),
    ("Ази Асланов", "Həzi Aslanov", []),
    ("Дарнагюль", "Dərnəgül", ["Дарнагуль"]),
    ("Азадлыг проспекти", "Azadlıq prospekti", ["Азадлыг", "Azadlıq"]),
    ("Насими", "Nəsimi", []),
    ("Мемар Аджеми", "Memar Əcəmi", ["Аджеми", "Əcəmi"]),
    ("20 Января", "20 Yanvar", ["20 января"]),
    ("Иншаатчылар", "İnşaatçılar", []),
    ("Элмляр Академиясы", "Elmlər Akademiyası", ["Элмляр", "Elmlər"]),
    ("Низами", "Nizami", []),
    ("Джафар Джаббарлы", "Cəfər Cabbarlı", ["Джаббарлы", "Cabbarlı"]),
    ("Хатаи", "Xətai", []),
    ("Ходжасан", "Xocəsən", []),
    ("Автовокзал", "Avtovağzal", []),
    ("8 Ноября", "8 Noyabr", ["8 ноября"]),
]

SETTLEMENTS: list[tuple[str, str, list[str]]] = [
    ("Бинагади", "Binəqədi", []), ("Биладжари", "Biləcəri", []), ("Расулзаде", "Rəsulzadə", ["M.Ə.Rəsulzadə"]),
    ("Сулутепе", "Sulutəpə", []), ("Ходжасан", "Xocəsən", []),
    ("Бакиханов", "Bakıxanov", []), ("Балаханы", "Balaxanı", []), ("Бильгя", "Bilgəh", []),
    ("Забрат", "Zabrat", []), ("Кюрдаханы", "Kürdəxanı", []), ("Маштага", "Maştağa", []),
    ("Нардаран", "Nardaran", []), ("Пиршаги", "Pirşağı", []), ("Рамана", "Ramana", []), ("Сабунчи", "Sabunçu", []),
    ("Сураханы", "Suraxanı", []), ("Ени Сураханы", "Yeni Suraxanı", []), ("Бюльбюля", "Bülbülə", []),
    ("Говсаны", "Hövsan", []), ("Зых", "Zığ", []), ("Амирджаны", "Əmircan", []), ("Гарачухур", "Qaraçuxur", []),
    ("Бина", "Binə", []), ("Бузовна", "Buzovna", []), ("Гала", "Qala", []), ("Зиря", "Zirə", []),
    ("Мардакан", "Mərdəkan", []), ("Шаган", "Şağan", []), ("Шувелян", "Şüvəlan", []), ("Тюркан", "Türkan", []),
    ("Алят", "Ələt", []), ("Гобустан", "Qobustan", []), ("Локбатан", "Lökbatan", []),
    ("Мушфигабад", "Müşfiqabad", []), ("Пута", "Puta", []), ("Сахил", "Sahil", []), ("Шубаны", "Şubanı", []),
    ("Ени Ясамал", "Yeni Yasamal", []), ("Гюнешли", "Günəşli", []), ("8-й километр", "8-ci kilometr", ["8 км", "8-ci km"]),
]

# «м. Нариманов», «Elmlər m.», «метро Гянджлик», «Bakıxanov qəs.», «пос. Бина»
_NOISE = re.compile(
    r"^(?:(?:метро|metro|м\.|пос\.|посёлок|поселок)\s*)|"
    r"(?:\s+(?:metrosu|metro|m\.|m/st|stansiyasi|qesebesi|qes\.|поселок|пос\.))$"
)


def _key(value: str) -> str:
    return _NOISE.sub("", _fold(value)).strip()


def _index(items) -> dict[str, str]:
    return {_key(name): ru for ru, az, alt in items for name in (ru, az, *alt)}


_METRO = _index(METRO)
_SETTLEMENTS = _index(SETTLEMENTS)


def normalize_metro(value: str) -> str:
    if found := _METRO.get(_key(str(value))):
        return found
    raise ValueError(f"Неизвестная станция метро: {value}")


def normalize_settlement(value: str) -> str:
    if found := _SETTLEMENTS.get(_key(str(value))):
        return found
    raise ValueError(f"Неизвестный посёлок: {value}")


NORMALIZERS = {"metro": normalize_metro, "settlement": normalize_settlement}
METRO_NAMES = [ru for ru, _, _ in METRO]
SETTLEMENT_NAMES = [ru for ru, _, _ in SETTLEMENTS]


# соседние станции: по порядку на линиях
_LINES = [
    ["Ичеришехер", "Сахил", "28 Мая", "Гянджлик", "Нариман Нариманов", "Улдуз", "Кёроглу", "Гара Гараев",
     "Нефтчиляр", "Халглар Достлугу", "Ахмедлы", "Ази Асланов"],
    ["Нариман Нариманов", "Бакмил"],
    ["Дарнагюль", "Азадлыг проспекти", "Насими", "Мемар Аджеми", "20 Января", "Иншаатчылар", "Элмляр Академиясы",
     "Низами", "28 Мая"],
    ["Джафар Джаббарлы", "Хатаи"],
    ["Ходжасан", "Автовокзал", "Мемар Аджеми", "8 Ноября"],
]


def neighbors(station: str) -> list[str]:
    out = []
    for line in _LINES:
        if station in line:
            i = line.index(station)
            out += line[max(i - 1, 0):i] + line[i + 1:i + 2]
    return list(dict.fromkeys(out))


def locations_for_api() -> dict:
    return {
        "metro": [{"ru": ru, "az": az} for ru, az, _ in METRO],
        "settlement": [{"ru": ru, "az": az} for ru, az, _ in SETTLEMENTS],
    }
