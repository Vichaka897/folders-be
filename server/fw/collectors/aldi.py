"""Aldi: офертите са в JSON (__NEXT_DATA__ → props.pageProps.apiData → algoliaDataMap)."""
from __future__ import annotations

import json
import re
from datetime import date

from ..models import Offer, epoch_to_date

CHAIN = "aldi"
URLS = ["https://www.aldi.be/nl/aanbiedingen.html"]
NEEDS_BROWSER = False


def _product_maps(obj):
    """Намира всички algoliaDataMap, включително вътре в JSON низове."""
    if isinstance(obj, dict):
        if "algoliaDataMap" in obj and isinstance(obj["algoliaDataMap"], dict):
            yield obj["algoliaDataMap"]
        for v in obj.values():
            yield from _product_maps(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _product_maps(v)
    elif isinstance(obj, str) and "algoliaDataMap" in obj and obj[:1] in "[{":
        try:
            yield from _product_maps(json.loads(obj))
        except ValueError:
            pass


def _d(s):
    try:
        return date.fromisoformat(s) if s else None
    except ValueError:
        return None


def parse(html: str, url: str = "") -> list[Offer]:
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    if not m:
        return []
    data = json.loads(m.group(1))
    out: dict[str, Offer] = {}
    for pmap in _product_maps(data):
        for pid, p in pmap.items():
            cp = p.get("currentPrice") or {}
            promos = p.get("promotionPrices") or []
            pr = promos[0] if promos else {}
            price = cp.get("priceValue", pr.get("priceValue"))
            if price is None:
                continue
            img = next((a["url"] for a in p.get("assets", []) if a.get("type") == "primary"), None)
            labels = cp.get("priceTagLabels") or pr.get("priceTagLabels") or {}
            promo = " ".join(v for k, v in sorted(labels.items()) if v) or None
            out[pid] = Offer(
                chain=CHAIN,
                ext_id=str(p.get("objectID") or pid),
                name=p.get("name", "").strip(),
                brand=(p.get("brandName") or "").replace("®", "").strip() or None,
                unit=p.get("salesUnit"),
                price=float(price),
                old_price=((cp.get("strikePrice") or {}).get("strikePriceValue")),
                promo=None if promo == "PROMO" else promo,
                valid_from=_d(pr.get("validFromLocalDate")) or epoch_to_date(cp.get("validFrom")),
                valid_to=_d(pr.get("validUntilLocalDate")) or epoch_to_date(cp.get("validUntil")),
                image=(img + "?wid=360&fmt=webp-alpha") if img else None,
                url=f"https://www.aldi.be/product/{p['productSlug']}.html" if p.get("productSlug") else None,
                note="aldi_app" if "loyaltyonly" in (img or "") else None,
            )
    return list(out.values())


def collect(f) -> list[Offer]:
    res = []
    for u in URLS:
        res += parse(f.get(u), u)
    return res
