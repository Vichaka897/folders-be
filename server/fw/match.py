"""Свързва продукт от списъка (напр. „volle melk 1l“) с офертите на веригите."""
from __future__ import annotations

import re
import unicodedata

from rapidfuzz import fuzz

UNIT_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*(kg|g|gr|l|cl|ml|st|stuks)\b")
STOP = {"de", "het", "een", "en", "of", "met", "van", "voor", "per", "alle", "soorten", "la", "le", "les", "et", "au"}


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[®™'’]", "", s)
    s = s.replace("-", " ")
    return re.sub(r"[^a-z0-9.,+% ]+", " ", s).strip()


def qty(s: str) -> tuple[float, str] | None:
    """'1,5 L' -> (1500.0, 'ml'), '500g' -> (500.0, 'g')."""
    m = UNIT_RE.search(norm(s))
    if not m:
        return None
    v, u = float(m.group(1).replace(",", ".")), m.group(2)
    if u == "kg":
        return v * 1000, "g"
    if u in ("g", "gr"):
        return v, "g"
    if u == "l":
        return v * 1000, "ml"
    if u == "cl":
        return v * 10, "ml"
    if u == "ml":
        return v, "ml"
    return v, "st"


def words(s: str) -> list[str]:
    s = UNIT_RE.sub(" ", norm(s))
    return [w for w in re.split(r"[\s.,]+", s) if len(w) > 1 and w not in STOP and not re.fullmatch(r"\d+x?|x\d*", w)]  # 24x, 6x… = verpakking


def score(query: str, offer: dict) -> float:
    """0–100. Изисква повечето думи от заявката да ги има в името на офертата."""
    qw = words(query)
    if not qw:
        return 0
    text = norm(" ".join(x for x in (offer.get("brand"), offer.get("name"), offer.get("unit")) if x))
    ow = re.split(r"[\s.,]+", text)
    hit = 0.0
    for w in qw:
        if w in ow:
            hit += 1
        elif any(o.startswith(w) and len(o) <= len(w) + 3 for o in ow):  # meervoud: appel → appels
            hit += 0.9
        elif len(w) > 3 and any(o.endswith(w) for o in ow):  # в нидерландски главната дума е последна: kalkoen|lapjes
            hit += 0.9
        elif any(o.startswith(w) or (len(w) > 4 and w in o) for o in ow):  # boter → boterkoekjes (това са бисквити)
            hit += 0.5
    cover = hit / len(qw)
    if cover < 0.7:
        return 0
    s = 70 * cover + 30 * fuzz.token_set_ratio(" ".join(qw), text) / 100
    q1, q2 = qty(query), qty(text)
    if q1 and q2 and q1[1] == q2[1]:
        s += 8 if abs(q1[0] - q2[0]) / max(q1[0], 1) < 0.1 else -10
    return round(min(s, 100), 1)


def best_per_chain(query: str, offers: list[dict], min_score: float = 62, top: int = 3,
                   exclude: set[str] | None = None) -> dict[str, list[dict]]:
    exclude = exclude or set()
    res: dict[str, list[dict]] = {}
    for o in offers:
        if f"{o['chain']}:{o['ext_id']}" in exclude:
            continue
        sc = score(query, o)
        if sc >= min_score:
            res.setdefault(o["chain"], []).append({**o, "score": sc})
    for ch in res:
        res[ch].sort(key=lambda o: (-o["score"], o["price"] if o["price"] is not None else 1e9))
        res[ch] = res[ch][:top]
    return res
