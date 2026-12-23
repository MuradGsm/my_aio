"""Реестр категорий. Новая категория: файл рядом с cars.py + модуль в MODULES."""
from . import cars, food, goods, jobs, orgs, places, realty, services

MODULES = (cars, realty, goods, services, jobs, orgs, food, places)


# имена, которые уже заняты аргументами tools и общими параметрами API
RESERVED = {
    "q", "city", "sort", "limit", "offset", "category", "price", "price_min", "price_max",
    "price_type", "currency", "description", "title", "status", "photos",
    "metro", "settlement", "landmark", "lat", "lon", "wishes",
    "complex", "complex_id", "bbox",
}


def check_category(category: dict) -> None:
    """Проверка описания полей при импорте: ошибка в файле категории падает сразу, а не в рантайме.
    show_if={"ключ": [значения]}: ключ это enum-поле выше по списку, значения из его values.
    lte="ключ": числовое поле, значение не больше другого числового поля."""
    slug = category["slug"]
    seen: dict[str, dict] = {}
    for f in category["fields"]:
        where = f"{slug}.{f['key']}"
        assert f["key"] not in seen, f"{where}: ключ повторяется"
        if f["type"] in ("enum", "multi"):
            assert f.get("values"), f"{where}: нет values"
        assert f["type"] in ("str", "int", "float", "bool", "enum", "multi", "url", "list"), f"{where}: неизвестный тип"
        if f.get("title_fmt"):
            assert "{}" in f["title_fmt"], f"{where}: в title_fmt нужен {{}}"
        for key, allowed in f.get("show_if", {}).items():
            ctrl = seen.get(key)
            assert ctrl is not None, f"{where}: поле {key} должно стоять выше"
            assert ctrl["type"] == "enum", f"{where}: {key} должно быть enum"
            assert allowed and set(allowed) <= set(ctrl["values"]), f"{where}: значения вне {key}"
        seen[f["key"]] = f
    assert set(category.get("price_types", ["fixed", "negotiable"])) <= {"fixed", "negotiable", "none"}, slug
    names: set[str] = set()
    for f in category["fields"]:  # имена параметров поиска не должны пересекаться друг с другом и с общими
        if f["type"] in ("url", "list") or f.get("no_filter"):
            mine = set() if f["type"] in ("url", "list") else {f["key"]}
        else:
            mine = {f"{f['key']}_min", f"{f['key']}_max"} if f["type"] in ("int", "float") else {f["key"]}
        assert not (mine & (names | RESERVED)), f"{slug}.{f['key']}: имя параметра занято"
        names |= mine
    for f in category["fields"]:
        other = f.get("lte")
        if other:
            assert other in seen, f"{slug}.{f['key']}: lte={other} не найдено"
            assert f["type"] in ("int", "float") and seen[other]["type"] in ("int", "float"), f"{slug}.{f['key']}: lte только для чисел"


check_show_if = check_category  # старое имя

for _m in MODULES:
    check_category(_m.CATEGORY)

CATEGORIES = {m.CATEGORY["slug"]: m.CATEGORY for m in MODULES}
assert len(CATEGORIES) == len(MODULES), "slug категорий повторяются"

# Только для агента. Не пишется в БД и не отдаётся API.
AGENT_HINTS = {
    m.CATEGORY["slug"]: {
        "search_hint": m.SEARCH_HINT,
        "prompt": m.PROMPT,
        "price_label": getattr(m, "PRICE_LABEL", "Цена"),
        "router_hint": getattr(m, "ROUTER_HINT", m.CATEGORY["title"]),
        "price_rules": getattr(m, "PRICE_RULES", {}),
    }
    for m in MODULES
}