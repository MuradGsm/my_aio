"""Марки машин: разные написания одной марки приводятся к одному.

Марки не из списка остаются как ввели. Новое написание: ещё одно слово в строке марки.
"""
MAKES: dict[str, tuple[str, ...]] = {
    "Audi": ("ауди",), "BMW": ("бмв",), "BYD": (), "Chery": ("чери",), "Chevrolet": ("шевроле", "chevy"),
    "Ford": ("форд",), "Haval": ("хавал",), "Honda": ("хонда",), "Hyundai": ("хендай", "хундай", "хёндай"),
    "Kia": ("киа",), "LADA": ("лада", "ваз", "vaz"), "Land Rover": ("landrover", "ленд ровер"),
    "Lexus": ("лексус",), "Mazda": ("мазда",), "Mercedes": ("mercedes-benz", "mercedes benz", "мерседес", "мерс"),
    "Mitsubishi": ("мицубиси", "митсубиси"), "Nissan": ("ниссан",), "Opel": ("опель",),
    "Porsche": ("порше",), "Renault": ("рено",), "Skoda": ("škoda", "шкода"), "Subaru": ("субару",),
    "Toyota": ("тойота",), "Volkswagen": ("vw", "фольксваген"), "Volvo": ("вольво",),
}
_ALIASES = {a: name for name, other in MAKES.items() for a in (name.lower(), *other)}


def normalize_make(value: str) -> str:
    text = " ".join(value.split())
    return _ALIASES.get(text.lower().replace("i̇", "i"), text)
