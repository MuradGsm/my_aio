from decimal import Decimal

from sqlalchemy import and_, ARRAY, Integer, Numeric, case, cast, func, literal, or_, select
from sqlalchemy.orm import Session, joinedload

from ..core.config import settings
from ..core.professions import split_query
from ..core.wishes import sql_patterns
from ..models import Category, Complex, Listing, User


def azn_rate():
    return case(
        (Listing.currency == "USD", Decimal(str(settings.usd_rate))),
        (Listing.currency == "EUR", Decimal(str(settings.eur_rate))),
        else_=Decimal(1),
    )


def price_azn():
    """Цена в манатах: для фильтра и сортировки объявлений в разных валютах."""
    return Listing.price * azn_rate()


def number(key: str):
    return Listing.attrs[key].astext.cast(Numeric)


def price_top_azn():
    """Верхняя граница в манатах: у вакансии с диапазоном это salary_to, иначе сама цена.
    Без цены («договорная») объявление в фильтр по сумме не попадает."""
    return case((Listing.price.is_not(None), func.coalesce(number("salary_to"), Listing.price) * azn_rate()))


def place(column: str):
    """lat или lon объявления; если продавец точку не поставил, берётся точка жилого комплекса."""
    of_complex = select(getattr(Complex, column)).where(Complex.id == Listing.complex_id).scalar_subquery()
    return func.coalesce(getattr(Listing, column), of_complex)


def condition(key: str, op: str, value):
    if op == "min":
        return number(key) >= value
    if op == "max":
        return number(key) <= value
    if op == "also":  # выбранное значение или то, что подходит всем (только при условии only)
        wanted, any_value, only = value
        return or_(Listing.attrs.contains({key: wanted}), Listing.attrs.contains({key: any_value, **only}))
    if op == "complex":
        return Listing.complex_id.in_(select(Complex.id).where(func.lower(Complex.name) == func.lower(value)))
    if op == "bbox":
        south, west, north, east = value
        return and_(place("lat").between(south, north), place("lon").between(west, east))
    if op == "col":
        return getattr(Listing, key) == value
    if op == "text":  # без учёта регистра: bmw == BMW
        return func.lower(Listing.attrs[key].astext) == func.lower(value)
    return Listing.attrs.contains({key: value})  # enum, bool, multi (все отмеченные)


def _variants(word: str) -> list[str]:
    """Как ввели, нижний, ВЕРХНИЙ, С заглавной. В базах с локалью C ILIKE не сворачивает регистр кириллицы:
    без вариантов «электрик» не нашёл бы «Электрик». В обычных UTF-8 локалях лишние варианты безвредны.
    Работают через GIN-индексы pg_trgm на title и description (см. миграцию)."""
    dotted = ["İ" + word[1:]] if word[:1] == "i" else []  # azərbaycanca: inşaatçı -> İnşaatçı
    return list(dict.fromkeys([word, word.lower(), word.upper(), word.capitalize(), *dotted]))


def mentions(wish: str):
    """Пожелание упомянуто в объявлении (app/core/wishes.py)."""
    positive, negative = sql_patterns(wish)
    text = func.lower(func.concat_ws(" . ", Listing.title, Listing.description, Listing.landmark))
    return and_(text.op("~")(positive), ~text.op("~")(negative))


def keywords(q: str):
    """Каждое слово (до 6) должно встретиться в названии или описании, без учёта регистра.
    Профессию можно назвать на любом из двух языков (app/core/professions.py)."""
    conds = []
    for forms in split_query(q)[:6]:
        like_any = []
        for v in dict.fromkeys(v for form in forms for v in _variants(form)):
            esc = v.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            pattern = f"%{esc}%"
            like_any += [Listing.title.ilike(pattern, escape="\\"), Listing.description.ilike(pattern, escape="\\"),
                         Listing.landmark.ilike(pattern, escape="\\")]
        conds.append(or_(*like_any))
    return conds


def ordering(sort: str):
    if sort == "newest":
        return Listing.created_at.desc()
    key, _, direction = sort.rpartition("_")
    if key == "unit_price":  # за м², у участка (площади нет) за сотку; посуточные не участвуют
        size = func.coalesce(number("area"), number("sot"))
        col = case(
            (Listing.attrs["deal"].astext == "Посуточно", None),
            else_=price_azn() / func.nullif(size, 0),
        )
    else:
        col = price_azn() if key == "price" else number(key)
    return (col.desc() if direction == "desc" else col.asc()).nulls_last()


def _active_where(
    stmt,
    category_id: int | None,
    city: str | None,
    price_min: Decimal | None,
    price_max: Decimal | None,
    filters: list[tuple[str, str, object]] | None,
    q: str | None,
    ids: list[int] | None = None,
):
    """Общие условия для списка и подсчёта, чтобы число и выдача не расходились."""
    stmt = stmt.where(Listing.status == "active")
    stmt = stmt.where(or_(Listing.expires_at.is_(None), Listing.expires_at > func.now()))
    stmt = stmt.where(or_(Listing.owner_id.is_(None), ~Listing.owner.has(User.is_banned)))
    if category_id is not None:
        stmt = stmt.where(Listing.category_id == category_id)
    if city:
        stmt = stmt.where(Listing.city == city)
    if price_min is not None:
        stmt = stmt.where(price_top_azn() >= price_min)
    if price_max is not None:
        stmt = stmt.where(price_azn() <= price_max)
    for key, op, value in filters or []:
        stmt = stmt.where(condition(key, op, value))
    for cond in keywords(q) if q else []:
        stmt = stmt.where(cond)
    if ids is not None:  # заранее найденная гибридная выдача (смысл + слова)
        stmt = stmt.where(Listing.id.in_(ids))
    return stmt


class ListingRepo:
    def __init__(self, db: Session):
        self.db = db

    def get_category(self, slug: str) -> Category | None:
        return self.db.scalar(select(Category).where(Category.slug == slug))

    def add(self, listing: Listing) -> Listing:
        self.db.add(listing)
        self.db.commit()
        self.db.refresh(listing)
        return listing

    def save(self, listing: Listing) -> Listing:
        self.db.add(listing)
        self.db.commit()
        self.db.refresh(listing)
        return listing

    def remove(self, listing: Listing) -> None:
        self.db.delete(listing)
        self.db.commit()

    def get(self, listing_id: int) -> Listing | None:
        q = select(Listing).options(joinedload(Listing.owner)).where(Listing.id == listing_id)
        return self.db.scalar(q)

    def list_by_owner(self, owner_id: int) -> list[Listing]:
        q = (
            select(Listing)
            .options(joinedload(Listing.owner))
            .where(Listing.owner_id == owner_id)
            .order_by(Listing.created_at.desc(), Listing.id.desc())
        )
        return list(self.db.scalars(q))

    def list_active(
        self,
        category_id: int | None = None,
        city: str | None = None,
        price_min: Decimal | None = None,
        price_max: Decimal | None = None,
        limit: int = 20,
        offset: int = 0,
        filters: list[tuple[str, str, object]] | None = None,
        sort: str = "newest",
        q: str | None = None,
        ids: list[int] | None = None,
        wishes: list[str] | None = None,
    ) -> list[Listing]:
        stmt = _active_where(
            select(Listing).options(joinedload(Listing.owner)),
            category_id, city, price_min, price_max, filters, q, ids,
        )
        if wishes and sort == "newest":  # сначала те, где упомянуто больше пожеланий
            stmt = stmt.order_by(sum(case((mentions(w), 1), else_=0) for w in wishes).desc())
        if ids is not None and sort == "newest":  # без явной сортировки порядок задаёт релевантность
            rank = func.array_position(cast(literal(ids), ARRAY(Integer)), Listing.id)
            stmt = stmt.order_by(rank)
        else:
            stmt = stmt.order_by(ordering(sort), Listing.id.desc())
        stmt = stmt.limit(limit).offset(offset)
        return list(self.db.scalars(stmt))

    def points(self, limit: int, **where) -> list[dict]:
        """Только то, что нужно карте: без фото, описаний и продавцов."""
        lat, lon = place("lat"), place("lon")
        stmt = _active_where(
            select(Listing.id, Listing.title, Listing.price, Listing.price_type, Listing.currency,
                   lat.label("lat"), lon.label("lon"), Category.slug.label("category"), Listing.attrs)
            .join(Category, Category.id == Listing.category_id),
            **where,
        ).where(lat.is_not(None), lon.is_not(None))
        rows = self.db.execute(stmt.order_by(Listing.created_at.desc(), Listing.id.desc()).limit(limit))
        return [dict(r._mapping) for r in rows]

    def count_active(
        self,
        category_id: int | None = None,
        city: str | None = None,
        price_min: Decimal | None = None,
        price_max: Decimal | None = None,
        filters: list[tuple[str, str, object]] | None = None,
        q: str | None = None,
        ids: list[int] | None = None,
    ) -> int:
        stmt = _active_where(select(func.count(Listing.id)), category_id, city, price_min, price_max, filters, q, ids)
        return self.db.scalar(stmt) or 0

    def count_mentions(
        self,
        wishes: list[str],
        category_id: int | None = None,
        city: str | None = None,
        price_min: Decimal | None = None,
        price_max: Decimal | None = None,
        filters: list[tuple[str, str, object]] | None = None,
        q: str | None = None,
    ) -> int:
        """Сколько из подходящих объявлений упоминает хотя бы одно пожелание."""
        stmt = _active_where(select(func.count(Listing.id)), category_id, city, price_min, price_max, filters, q)
        return self.db.scalar(stmt.where(or_(*(mentions(w) for w in wishes)))) or 0

    def price_stats(
        self,
        category_id: int | None = None,
        city: str | None = None,
        filters: list[tuple[str, str, object]] | None = None,
        q: str | None = None,
        per: str | None = None,
    ) -> dict:
        """per: ключ числового поля, тогда считается цена за единицу (area: за м²).

        Медиана, квартили, минимум и максимум цены в манатах по активным объявлениям с фиксированной ценой."""
        # у диапазона (зарплата от-до) берётся середина, у обычной цены это она сама
        p = (price_azn() + price_top_azn()) / 2 if per is None else price_azn() / func.nullif(number(per), 0)
        stmt = _active_where(
            select(
                func.count(p),
                func.percentile_cont(0.5).within_group(p),
                func.percentile_cont(0.25).within_group(p),
                func.percentile_cont(0.75).within_group(p),
                func.min(p),
                func.max(p),
            ),
            category_id, city, None, None, filters, q,
        ).where(Listing.price_type == "fixed", Listing.price.is_not(None))
        n, p50, p25, p75, low, high = self.db.execute(stmt).one()
        f = lambda v: float(v) if v is not None else None  # noqa: E731
        return {"n": n or 0, "p50": f(p50), "p25": f(p25), "p75": f(p75), "low": f(low), "high": f(high)}

    def relevance_ids(
        self,
        qvec: list[float],
        q: str,
        category_id: int | None = None,
        city: str | None = None,
        price_min: Decimal | None = None,
        price_max: Decimal | None = None,
        filters: list[tuple[str, str, object]] | None = None,
        max_distance: float = 0.55,
        limit: int = 200,
        rrf_k: int = 60,
    ) -> list[int]:
        """Гибридная выдача: id объявлений по убыванию релевантности.

        Два списка внутри одних и тех же фильтров: по смыслу (косинусная близость векторов) и по словам
        (все слова запроса есть в тексте, порядок по похожести названия). Списки сливаются по рангу (RRF):
        объявление, которое хорошо в обоих, поднимается выше, а какой-то один способ не заглушает другой.
        """
        def scoped(stmt):
            return _active_where(stmt, category_id, city, price_min, price_max, filters, None)

        # Для фильтрованного поиска по HNSW включаем итеративное сканирование (pgvector 0.8+). На старых версиях
        # параметр просто игнорируется, ошибки нет.
        self.db.execute(select(func.set_config("hnsw.iterative_scan", "relaxed_order", True)))

        dist = Listing.embedding.cosine_distance(qvec)
        sem = self.db.execute(
            scoped(select(Listing.id, dist.label("d")))
            .where(Listing.embedding.is_not(None), dist <= max_distance)
            .order_by(dist)
            .limit(limit)
        ).all()
        sem.sort(key=lambda row: row.d)  # relaxed_order допускает небольшую неточность порядка

        words = keywords(q)
        lex = []
        if words:
            lex = self.db.execute(
                scoped(select(Listing.id))
                .where(*words)
                .order_by(func.similarity(Listing.title, q).desc(), Listing.id.desc())
                .limit(limit)
            ).all()

        score: dict[int, float] = {}
        for rank, row in enumerate(sem):
            score[row.id] = score.get(row.id, 0.0) + 1.0 / (rrf_k + rank + 1)
        for rank, row in enumerate(lex):
            score[row.id] = score.get(row.id, 0.0) + 1.0 / (rrf_k + rank + 1)
        return [i for i, _ in sorted(score.items(), key=lambda kv: (-kv[1], kv[0]))][:limit]