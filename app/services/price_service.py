"""Оценка рыночной цены по активным объявлениям.

Все цифры считает база (медиана и квартили), LLM их только пересказывает: выдумать цену она не может.
"""
from dataclasses import dataclass

from sqlalchemy.orm import Session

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
        "Сравнение приблизительное: точных совпадений мало, поэтому числовые условия (год, пробег и т.п.) "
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

    def to_text(self) -> str:
        if self.scope == "none":
            return (
                f"Для оценки мало данных: подходящих объявлений {self.n}, нужно хотя бы {MIN_SAMPLE}. "
                "Скажи об этом и предложи убрать часть условий. Никаких цифр от себя не называй."
            )
        lines = [
            f"Рынок по {self.n} активным объявлениям (цены в AZN, это цены продавцов, а не итоговых сделок): "
            f"медиана {_money(self.median)}, типичный диапазон {_money(self.p25)} до {_money(self.p75)}, "
            f"минимум {_money(self.low)}, максимум {_money(self.high)}."
        ]
        if self.scope in SCOPE_NOTES and SCOPE_NOTES[self.scope]:
            lines.append(SCOPE_NOTES[self.scope])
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
    keys = ("n", "scope", "median", "p25", "p75", "low", "high", "my_price", "diff_pct", "verdict")
    return {"type": "price", "category": self.category, **{k: getattr(self, k) for k in keys}}


PriceEstimate.to_artifact = _artifact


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

        key = cache.search_key({"price_est": category, "city": city, "q": q, "filters": parsed})
        stats = cache.get_json(key) if key else None
        if stats is None:
            stats = self._compute(cat.id, city, q, parsed)
            if key:
                cache.set_json(key, stats, ttl=CACHE_TTL)

        est = PriceEstimate(category=category, **stats)
        if my_price and est.median:
            est.my_price = int(my_price)
            est.diff_pct = round((est.my_price - est.median) / est.median * 100)
            est.verdict = "below" if est.diff_pct < -NEAR_PCT else "above" if est.diff_pct > NEAR_PCT else "near"
        return est

    def _compute(self, category_id: int, city: str | None, q: str | None, parsed: list) -> dict:
        """Сначала точные условия, потом шире: без города, потом без числовых диапазонов."""
        attempts = [("exact", city, parsed)]
        if city:
            attempts.append(("any_city", None, parsed))
        soft = [p for p in parsed if p[1] in ("text", "contains")]
        if len(soft) < len(parsed):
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