"""Страницы для поисковиков и ссылок: /listing/ID, sitemap.xml, robots.txt.

Отдаётся тот же index.html (дальше работает фронтенд), но с заголовком, описанием и текстом объявления.
Адреса строятся от settings.public_url: перед запуском впишите туда домен.
Тексты объявлений пишут пользователи, поэтому всё экранируется. Телефон и имя продавца в страницу не попадают.
"""
import json
import re
from functools import lru_cache
from html import escape
from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import HTMLResponse, PlainTextResponse, Response
from sqlalchemy import or_, select

from app.api.deps import DbDep, ListingServiceDep
from app.core.config import settings
from app.models import Listing, User

router = APIRouter(include_in_schema=False)
INDEX = Path(__file__).resolve().parents[2] / "static" / "index.html"
SITEMAP_LIMIT = 50_000  # предел одного файла sitemap


def _url(path: str) -> str:
    return settings.public_url.rstrip("/") + path


@lru_cache
def _index() -> str:
    return INDEX.read_text(encoding="utf-8")


def _short(text: str, limit: int) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _render(title: str, head: str, body: str = "") -> str:
    html = re.sub(r"<title>.*?</title>", lambda _: f"<title>{escape(title)}</title>", _index(), count=1)
    html = re.sub(r'\s*<meta name="description"[^>]*>', "", html, count=1)
    html = html.replace("</head>", f"{head}\n</head>", 1)
    return html.replace("<body>", f"<body>\n{body}", 1)


@router.get("/listing/{listing_id}", response_class=HTMLResponse)
def listing_page(listing_id: int, service: ListingServiceDep):
    item = service.get(listing_id)
    if item is None:  # фронтенд покажет «не найдено», поисковик получит 404
        return HTMLResponse(_render("Объявление не найдено | aio.az", '<meta name="robots" content="noindex">'), 404)

    price = f"{item.price:,.0f} {item.currency}".replace(",", " ") if item.price is not None else ""
    title = " | ".join(p for p in (_short(item.title, 90), price, item.city, "aio.az") if p)
    text = _short(item.description or f"{item.title}. {item.city}. {price}", 160)
    url = _url(f"/listing/{item.id}")
    images = [_url(u) for u in item.photos or []]

    head = [
        f'<meta name="description" content="{escape(text)}">',
        f'<link rel="canonical" href="{escape(url)}">',
        '<meta property="og:type" content="website">',
        f'<meta property="og:title" content="{escape(title)}">',
        f'<meta property="og:description" content="{escape(text)}">',
        f'<meta property="og:url" content="{escape(url)}">',
    ]
    if images:
        head.append(f'<meta property="og:image" content="{escape(images[0])}">')
    data = {"@context": "https://schema.org", "@type": "Product", "name": item.title, "description": text, "url": url}
    if images:
        data["image"] = images
    if item.price is not None:
        data["offers"] = {
            "@type": "Offer", "price": str(item.price), "priceCurrency": item.currency,
            "availability": "https://schema.org/SoldOut" if item.status == "sold" else "https://schema.org/InStock",
        }
    # «<» экранируется, иначе текст объявления мог бы закрыть тег script
    ld = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    head.append(f'<script type="application/ld+json">{ld}</script>')

    body = (
        f"<noscript><article><h1>{escape(item.title)}</h1><p>{escape(' · '.join(p for p in (price, item.city) if p))}</p>"
        f"<p>{escape(item.description)}</p></article></noscript>"
    )
    return HTMLResponse(_render(title, "\n".join(head), body))


@router.get("/sitemap.xml")
def sitemap(db: DbDep):
    rows = db.execute(
        select(Listing.id, Listing.updated_at)
        .where(Listing.status == "active", or_(Listing.owner_id.is_(None), ~Listing.owner.has(User.is_banned)))
        .order_by(Listing.id.desc())
        .limit(SITEMAP_LIMIT - 1)
    ).all()
    urls = [f"<url><loc>{escape(_url('/'))}</loc></url>"] + [
        f"<url><loc>{escape(_url(f'/listing/{i}'))}</loc><lastmod>{updated.date().isoformat()}</lastmod></url>"
        for i, updated in rows
    ]
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n'
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + "".join(urls) + "</urlset>")
    return Response(xml, media_type="application/xml")


@router.get("/robots.txt", response_class=PlainTextResponse)
def robots():
    return f"User-agent: *\nAllow: /\nDisallow: /listings/*/phone\nDisallow: /admin\nSitemap: {_url('/sitemap.xml')}\n"
