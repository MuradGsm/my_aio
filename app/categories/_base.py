"""Общие помощники для файлов категорий (cars.py пока пишет то же самое у себя)."""


def field(key, label, type_, group, **extra):
    """Необязательные ключи поля:
    required, in_title, title_fmt ("{}-комн."), sortable, min, max, values,
    show_if {"ключ": [значения]}: поле действует только при таких значениях другого enum-поля выше,
    lte "ключ": значение не больше другого поля, max_len (для str, по умолчанию 60),
    no_filter: свободный текст, ищется через q, а не фильтром."""
    return {"key": key, "label": label, "type": type_, "group": group, **extra}


def apply_az(fields: list[dict], az: dict, group_az: dict) -> None:
    """Дописывает label_az, group_az, values_az. Значения в базе остаются русскими."""
    for f in fields:
        label, *values = az[f["key"]]
        f["label_az"] = label
        f["group_az"] = group_az[f["group"]]
        if "values" in f:
            assert len(values) == 1 and len(values[0]) == len(f["values"]), f["key"]
            f["values_az"] = values[0]
        else:
            assert not values, f["key"]
    assert set(az) == {f["key"] for f in fields}, set(az) ^ {f["key"] for f in fields}
    assert set(group_az) == {f["group"] for f in fields}
