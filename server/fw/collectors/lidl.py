"""Lidl: всяка карта има JSON в атрибута data-grid-data."""
from __future__ import annotations

import html as htmlmod
import json
import re

from ..models import Offer, epoch_to_date

CHAIN = "lidl"
HOME = "https://www.lidl.be/"
DEFAULT_URLS = [
    "https://www.lidl.be/c/nl-BE/acties-deze-week/a10082242",
    "https://www.lidl.be/c/nl-BE/weekenddeals/a10077355",
]
NEEDS_BROWSER = False

_ATTR = re.compile(r'data-grid-data="([^"]+)"')


def parse(page: str, url: str = "") -> list[Offer]:
    out: dict[str, Offer] = {}
    for raw in _ATTR.findall(page):
        try:
            d = json.loads(htmlmod.unescape(raw))
        except ValueError:
            continue
        pr = d.get("price") or {}
        note = None
        if pr.get("price") is None and d.get("lidlPlus"):
            lp = d["lidlPlus"][0]
            pr = lp.get("price") or {}
            note = "lidl_plus"
            promo = lp.get("highlightText")
        else:
            promo = None
        if pr.get("price") is None:
            continue
        disc = pr.get("discount") or {}
        if not promo and disc.get("percentageDiscount"):
            promo = f"-{disc['percentageDiscount']}%"
        if disc.get("bargainHintText") and not disc.get("hideBargainHint"):
            promo = (promo + " " if promo else "") + disc["bargainHintText"]
        pid = str(d.get("productId") or d.get("erpNumber"))
        out[pid] = Offer(
            chain=CHAIN,
            ext_id=pid,
            name=(d.get("fullTitle") or d.get("title") or "").strip(),
            brand=(d.get("brand") or {}).get("name") if isinstance(d.get("brand"), dict) else None,
            unit=((pr.get("basePrice") or {}).get("text") or (d.get("keyfacts") or {}).get("supplementalDescription")),
            price=float(pr["price"]),
            old_price=pr.get("oldPrice") or disc.get("deletedPrice"),
            promo=promo,
            valid_from=epoch_to_date(d.get("storeStartDate")),
            valid_to=epoch_to_date(d.get("storeEndDate")),
            image=d.get("image"),
            url=("https://www.lidl.be" + d["canonicalUrl"]) if d.get("canonicalUrl") else None,
            note=note,
        )
    return list(out.values())


def discover(home_html: str) -> list[str]:
    urls = set(re.findall(r'href="(https://www\.lidl\.be/c/nl-BE/(?:store/)?(?:acties-deze-week|weekenddeals|aanbiedingen[^"/]*)/a\d+)"', home_html))
    by_id = {}
    for u in sorted(urls):  # една и съща страница може да има два адреса (…/a10082242)
        by_id.setdefault(u.rsplit("/", 1)[-1], u)
    return sorted(by_id.values()) or DEFAULT_URLS


def collect(f) -> list[Offer]:
    try:
        urls = discover(f.get(HOME))
    except Exception:
        urls = DEFAULT_URLS
    res = []
    for u in urls:
        res += parse(f.get(u), u)
    return res
