"""Когда поиск пуст: конкретные изменения условий, при которых объявления есть. Числа считает база."""
from ..core.locations import neighbors

LIMIT = 3


def _candidates(common: dict, filters: dict):
    """(подпись ru, подпись az, новые общие условия, новые фильтры). Порядок: от самой мягкой уступки."""
    if metro := filters.get("metro"):
        for near in neighbors(metro):
            yield f"метро {near}", f"{near} metrosu", common, filters | {"metro": near}
    if price_max := common.get("price_max"):
        higher = int(round(float(price_max) * 1.2, -1))
        yield f"бюджет до {higher} AZN", f"büdcə {higher} AZN-dək", common | {"price_max": higher}, filters
    if (price_min := common.get("price_min")) and "offer_type" in filters:
        lower = int(round(float(price_min) * 0.8, -1))
        yield f"зарплата от {lower} AZN", f"maaş {lower} AZN-dən", common | {"price_min": lower}, filters
    low, high = filters.get("rooms_min"), filters.get("rooms_max")
    if low is not None and low == high:
        for rooms in (low - 1, low + 1):
            if rooms > 0:
                yield f"комнат: {rooms}", f"otaq sayı: {rooms}", common, filters | {"rooms_min": rooms, "rooms_max": rooms}
    for key, ru, az in (("district", "любой район", "istənilən rayon"), ("metro", "любое метро", "istənilən metro"),
                        ("settlement", "любой посёлок", "istənilən qəsəbə"),
                        ("experience", "любой опыт", "istənilən təcrübə"),
                        ("employment", "любая занятость", "istənilən iş rejimi"),
                        ("schedule", "любой график", "istənilən qrafik"),
                        ("complex", "любой жилой комплекс", "istənilən yaşayış kompleksi")):
        if key in filters:
            yield ru, az, common, {k: v for k, v in filters.items() if k != key}


def suggest(service, category: str, common: dict, filters: dict) -> list[dict]:
    out = []
    for ru, az, new_common, new_filters in _candidates(common, filters):
        n = service.count(category=category, filters=new_filters, **new_common)
        if n:
            out.append({"label": ru, "label_az": az, "n": n, "filters": new_filters | new_common})
            if len(out) == LIMIT:
                break
    return out
