"""Оценка рыночной цены по активным объявлениям.

Все цифры считает база (медиана и квартили), LLM их только пересказывает: выдумать цену она не может.
"""
from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from ..categories import AGENT_HINTS
from ..core import cache
from ..repositories.listing_repo import ListingRepo
from .listing_service import CategoryNotFound, parse_filters

MIN_SAMPLE = 5  # меньше объявлений в выборке: оценка ненадёжна, цифры не показываем
NEAR_PCT = 10  # в пределах ±10% от медианы цена считается рыночной
CACHE_TTL = 300

SCOPE_NOTES = {
    "exact": "",
    "any_city": "Взяты объявления по всему Азербайджану: в указанном городе их слишком мало.",
    "broad": (
        "Сравнение приблизительное: точных совпадений мало, поэтому часть числовых условий (пробег и т.п.) "
        "и город не учтены. Скажи об этом пользователю."
    ),
}
VERDICTS = {"below": "ниже рынка", "near": "около рынка", "above": "выше рынка"}


def _money(x: int | None) -> str:
    return f"{x:,}".replace(",", " ") if x is not None else "?"


@dataclass
class PriceEstimate:
    category: str
    n: int = 0
    scope: str = "none"  # exact | any_city | broad | none
    median: int | None = None
    p25: int | None = None
    p75: int | None = None
    low: int | None = None
    high: int | None = None
    my_price: int | None = None
    diff_pct: int | None = None  # на сколько процентов цена пользователя отличается от медианы
    verdict: str | None = None  # below | near | above
    missing: list[str] = field(default_factory=list)  # каких обязательных условий не хватает
    unit: str | None = None  # м² | сот.
    unit_median: int | None = None
    unit_p25: int | None = None
    unit_p75: int | None = None

    def to_text(self) -> str:
        if self.missing:
            return (
                f"Для оценки не хватает: {', '.join(self.missing)}. Спроси об этом пользователя. "
                "Никаких цифр от себя не называй."
            )
        if self.scope == "none":
            return (
                f"Для оценки мало данных: подходящих объявлений {self.n}, нужно хотя бы {MIN_SAMPLE}. "
                "Скажи об этом и предложи убрать часть условий. Никаких цифр от себя не называй."
            )
        lines = [
            f"Зарплаты по {self.n} активным вакансиям (AZN в месяц, это предложения из объявлений): "
            if self.category == "jobs" else
            f"Рынок по {self.n} активным объявлениям (цены в AZN, это цены продавцов, а не итоговых сделок): "
            f"медиана {_money(self.median)}, типичный диапазон {_money(self.p25)} до {_money(self.p75)}, "
            f"минимум {_money(self.low)}, максимум {_money(self.high)}."
        ]
        if self.scope in SCOPE_NOTES and SCOPE_NOTES[self.scope]:
            lines.append(SCOPE_NOTES[self.scope])
        if self.unit_median is not None:
            lines.append(
                f"Цена за {self.unit}: медиана {_money(self.unit_median)}, типичный диапазон "
                f"{_money(self.unit_p25)} до {_money(self.unit_p75)}."
            )
        if self.verdict and self.diff_pct is not None:
            if self.diff_pct == 0:
                rel = "равна медиане"
            else:
                rel = f"на {abs(self.diff_pct)}% {'ниже' if self.diff_pct < 0 else 'выше'} медианы"
            lines.append(f"Цена пользователя {_money(self.my_price)} {rel}: {VERDICTS[self.verdict]}.")
        lines.append("Назови пользователю эти числа коротко, других цифр не добавляй.")
        return " ".join(lines)


def _artifact(self) -> dict | None:
    """Данные для карточки в чате. Нет оценки: карточки нет, агент просто скажет, что данных мало."""
    if self.scope == "none":
        return None
    keys = ("n", "scope", "median", "p25", "p75", "low", "high", "my_price", "diff_pct", "verdict",
            "unit", "unit_median", "unit_p25", "unit_p75")
    return {"type": "price", "category": self.category, **{k: getattr(self, k) for k in keys}}


PriceEstimate.to_artifact = _artifact


def _widen(parsed: list, tolerance: dict, tolerance_abs: dict | None = None) -> list:
    """Точное значение (min == max) превращает в диапазон.
    tolerance в долях (area=60 -> 51..69), tolerance_abs в единицах поля (year=2018 -> 2016..2020)."""
    by = {(k, op): v for k, op, v in parsed}
    out = []
    for k, op, v in parsed:
        pct, step = tolerance.get(k), (tolerance_abs or {}).get(k)
        if (pct or step) and by.get((k, "min")) == by.get((k, "max")):
            sign = -1 if op == "min" else 1
            v = v + sign * step if step else round(v * (1 + sign * pct), 2)
        out.append((k, op, v))
    return out


class PriceService:
    def __init__(self, db: Session):
        self.repo = ListingRepo(db)

    def estimate(
        self,
        category: str,
        city: str | None = None,
        q: str | None = None,
        filters: dict | None = None,
        my_price: int | None = None,
    ) -> PriceEstimate:
        cat = self.repo.get_category(category)
        if cat is None:
            raise CategoryNotFound(category)
        parsed = parse_filters(cat.fields, filters or {})  # InvalidFilters поднимется наверх

        rules = AGENT_HINTS.get(category, {}).get("price_rules", {})
        given = {k: v for k, _, v in parsed}
        missing = [f["label"] for f in cat.fields if f["key"] in rules.get("required", []) and f["key"] not in given]
        if missing:
            return PriceEstimate(category=category, missing=missing)
        parsed = _widen(parsed, rules.get("tolerance", {}), rules.get("tolerance_abs"))
        per, unit = rules.get("per_unit", {}).get(given.get("prop_type"), rules.get("per_unit_default", (None, None)))
        if given.get("deal") == "Посуточно":  # посуточную аренду за метр не считают
            per = unit = None

        key = cache.search_key({"price_est": category, "city": city, "q": q, "filters": parsed})
        stats = cache.get_json(key) if key else None
        if stats is None:
            stats = self._compute(cat.id, city, q, parsed, strict=rules.get("strict", False), keep=rules.get("keep", ()))
            if per and stats["scope"] != "none":
                row = self.repo.price_stats(category_id=cat.id, city=city, filters=parsed, q=q, per=per)
                if row["n"] >= MIN_SAMPLE:
                    stats |= {"unit": unit, "unit_median": round(row["p50"]),
                              "unit_p25": round(row["p25"]), "unit_p75": round(row["p75"])}
            if key:
                cache.set_json(key, stats, ttl=CACHE_TTL)

        est = PriceEstimate(category=category, **stats)
        if my_price and est.median:
            est.my_price = int(my_price)
            est.diff_pct = round((est.my_price - est.median) / est.median * 100)
            est.verdict = "below" if est.diff_pct < -NEAR_PCT else "above" if est.diff_pct > NEAR_PCT else "near"
        return est

    def _compute(self, category_id: int, city: str | None, q: str | None, parsed: list, strict: bool = False,
                 keep: tuple = ()) -> dict:
        """Сначала точные условия, потом шире: без города, потом без числовых диапазонов (кроме полей из keep)."""
        attempts = [("exact", city, parsed)]
        if city and not strict:
            attempts.append(("any_city", None, parsed))
        soft = [p for p in parsed if p[1] in ("text", "contains", "col", "also") or p[0] in keep]
        if len(soft) < len(parsed) and not strict:
            attempts.append(("broad", None, soft))

        first_n = 0
        for i, (scope, c, fl) in enumerate(attempts):
            row = self.repo.price_stats(category_id=category_id, city=c, filters=fl, q=q)
            if i == 0:
                first_n = row["n"]
            if row["n"] >= MIN_SAMPLE:
                return {
                    "n": row["n"],
                    "scope": scope,
                    "median": round(row["p50"]),
                    "p25": round(row["p25"]),
                    "p75": round(row["p75"]),
                    "low": round(row["low"]),
                    "high": round(row["high"]),
                }
        return {"n": first_n, "scope": "none"}