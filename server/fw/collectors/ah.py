"""Albert Heijn België: bonus страницата идва готова като HTML."""
from __future__ import annotations

import re
from datetime import date

from bs4 import BeautifulSoup

from ..models import Offer

CHAIN = "ah"
URLS = ["https://www.ah.be/bonus"]
NEEDS_BROWSER = False

MONTHS = {m: i + 1 for i, m in enumerate("jan feb mrt apr mei jun jul aug sep okt nov dec".split())}


def period(text: str, today: date | None = None):
    """'30 nov t.e.m. 6 dec' -> (date, date)."""
    today = today or date.today()
    m = re.search(r"(\d{1,2})\s+([a-z]{3})\w*\.?\s+t\.?e\.?m\.?\s+(\d{1,2})\s+([a-z]{3})", text.lower())
    if not m:
        return None, None
    d1, m1, d2, m2 = int(m.group(1)), MONTHS.get(m.group(2)), int(m.group(3)), MONTHS.get(m.group(4))
    if not m1 or not m2:
        return None, None
    y1 = today.year - 1 if (m1 == 12 and today.month == 1) else today.year
    y2 = y1 + 1 if m2 < m1 else y1
    return date(y1, m1, d1), date(y2, m2, d2)


def parse(html: str, url: str = "", today: date | None = None) -> list[Offer]:
    soup = BeautifulSoup(html, "html.parser")
    vf, vt = period(soup.get_text(" ", strip=True), today)
    out = []
    for card in soup.select('[data-testid="segment-card-container"]'):
        link = card.select_one('[data-testid="product-card-link-container"]')
        cur = card.select_one('[data-testid="product-card-current-price"]')
        if not link or not cur:
            continue
        orig = card.select_one('[data-testid="product-card-original-price"]')
        img = card.find("img")
        ps = [p.get_text(" ", strip=True) for p in card.find_all("p") if not p.get("data-testid")]
        label = None
        for div in card.find_all("div", attrs={"aria-label": True}):
            label = div["aria-label"].strip()
            break
        href = link.get("href", "")
        ext = re.search(r"/groep/(\d+)|/(wi\d+)", href)
        out.append(Offer(
            chain=CHAIN,
            ext_id=(ext.group(1) or ext.group(2)) if ext else href,
            name=(img.get("alt") if img and img.get("alt") else (ps[0] if ps else "")).strip(),
            unit=ps[1] if len(ps) > 1 else None,
            price=float(cur.get_text(strip=True).replace(",", ".")),
            old_price=float(orig.get_text(strip=True).replace(",", ".")) if orig else None,
            promo=label,
            valid_from=vf, valid_to=vt,
            image=img.get("src") if img else None,
            url=("https://www.ah.be" + href) if href.startswith("/") else href,
        ))
    return out


def collect(f) -> list[Offer]:
    res = []
    for u in URLS:
        res += parse(f.get(u), u)
    return res
