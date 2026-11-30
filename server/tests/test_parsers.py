"""Парсерите, тествани върху откъси от истинските страници (30.11.2026)."""
import html
import json
from datetime import date

from fw.collectors import aldi, lidl, ah, carrefour, delhaize, colruyt
from fw.match import best_per_chain, score
from fw import db

ALDI_MAP = {
    "9566": {"categoryIDs": ["gevogelte", "vlees"], "assets": [{"type": "primary", "url": "https://s7g10.scene7.com/is/image/aldinord/wk2646_loyaltyonly-9566-kalkoenlapje_02"}],
             "salesUnit": "600 g", "name": "Kalkoenlapjes",
             "currentPrice": {"priceValue": 5.43, "strikePrice": {"strikePriceValue": 6.79}, "basePrice": [{"basePriceValue": 9.05, "basePriceScale": "per kg"}],
                              "priceTagLabels": {"promoText1": "-20%"}, "validFrom": 1795906800, "validUntil": 1796511600},
             "productSlug": "kalkoenlapjes-9566",
             "promotionPrices": [{"validFrom": 1795906800, "validUntil": 1796511600, "priceValue": 5.43, "priceTagLabels": {"promoText1": "-20%"},
                                  "validFromLocalDate": "2026-11-29", "validUntilLocalDate": "2026-12-06"}], "objectID": "9566"},
    "1002": {"brandName": "MIRACOLI®", "assets": [{"type": "primary", "url": "https://s7g10.scene7.com/is/image/aldinord/1002.spaghetti"}],
             "salesUnit": "376 g", "name": "Spaghetti Italiano",
             "currentPrice": {"priceValue": 3.99, "priceTagLabels": {"promoText1": "PROMO"}, "validFrom": 1796338800, "validUntil": 1796943600},
             "productSlug": "spaghetti-italiano-1002",
             "promotionPrices": [{"priceValue": 3.99, "validFromLocalDate": "2026-12-04", "validUntilLocalDate": "2026-12-11"}], "objectID": "1002"},
}


def aldi_html():
    api = json.dumps([["OFFER_GET", {"req": {"locale": "nl", "week": "current"}, "res": {"algoliaDataMap": ALDI_MAP, "categories": []}}]])
    nd = {"props": {"pageProps": {"apiData": api}}}
    return f'<html><script id="__NEXT_DATA__" type="application/json">{json.dumps(nd)}</script></html>'


def test_aldi():
    offers = {o.ext_id: o for o in aldi.parse(aldi_html())}
    k = offers["9566"]
    assert (k.name, k.price, k.old_price, k.promo, k.unit) == ("Kalkoenlapjes", 5.43, 6.79, "-20%", "600 g")
    assert (k.valid_from, k.valid_to) == (date(2026, 11, 29), date(2026, 12, 6))
    assert k.note == "aldi_app" and k.url.endswith("kalkoenlapjes-9566.html")
    s = offers["1002"]
    assert s.brand == "MIRACOLI" and s.promo is None and s.valid_from == date(2026, 12, 4)


LIDL_TILES = [
    {"title": "Witloof", "fullTitle": "Witloof", "productId": 10033694, "canonicalUrl": "/p/nl-BE/witloof/p10033694",
     "image": "https://imgproxy-retcat.assets.schwarz/witloof.png", "price": {"hasVat": False, "currencyCode": "EUR"},
     "lidlPlus": [{"price": {"price": 1.45, "discount": {"deletedPrice": 1.85, "percentageDiscount": 21, "bargainHintText": "Megadeal", "hideBargainHint": False},
                             "oldPrice": 1.85, "basePrice": {"text": "500 g - 2,90 EUR/kg"}}, "highlightText": "-21%"}],
     "storeStartDate": 1795993200, "storeEndDate": 1796511599, "keyfacts": {"supplementalDescription": "voorverpakt"}},
    {"title": "Aubergine", "fullTitle": "Aubergine", "productId": 10033696, "canonicalUrl": "/p/nl-BE/aubergine/p10033696",
     "image": "https://imgproxy-retcat.assets.schwarz/aubergine.png",
     "price": {"price": 1.59, "discount": {"deletedPrice": 2.29, "percentageDiscount": 30, "bargainHintText": "Megadeal", "hideBargainHint": False},
               "oldPrice": 2.29, "basePrice": {"text": "/kg"}},
     "storeStartDate": 1795993200, "storeEndDate": 1796511599},
]


def test_lidl():
    page = "".join(f'<div class="AProductGridbox__GridTilePlaceholder" data-grid-data="{html.escape(json.dumps(t))}"></div>' for t in LIDL_TILES)
    o = {x.name: x for x in lidl.parse(page)}
    assert o["Witloof"].price == 1.45 and o["Witloof"].note == "lidl_plus" and o["Witloof"].promo.startswith("-21%")
    a = o["Aubergine"]
    assert (a.price, a.old_price, a.valid_from, a.valid_to) == (1.59, 2.29, date(2026, 11, 30), date(2026, 12, 5))
    assert a.url == "https://www.lidl.be/p/nl-BE/aubergine/p10033696"


def test_lidl_discover():
    home = '<a href="https://www.lidl.be/c/nl-BE/acties-deze-week/a10082242">x</a><a href="https://www.lidl.be/c/nl-BE/weekenddeals/a10077355">y</a><a href="https://www.lidl.be/c/nl-BE/black-week/s10080642">z</a>'
    assert lidl.discover(home) == ["https://www.lidl.be/c/nl-BE/acties-deze-week/a10082242", "https://www.lidl.be/c/nl-BE/weekenddeals/a10077355"]


AH_HTML = """<html><body><p>Deze week in de Bonus</p><p>30 nov t.e.m. 6 dec</p>
<div data-testid="segment-card-container"><a href="/bonus/groep/826552?week=49" data-testid="product-card-link-container" aria-label="AH Verspakket bami of nasi, Doos 755 - 890 gram Van €6.99 Voor €5.99, €1 korting"></a>
<div><img alt="AH Verspakket bami of nasi" src="https://static.ah.nl/mam/bonus/COMBIBEELD_209808?rendition=200px"><div><div><div aria-label="€1 korting"><div><span>€1 korting</span></div></div></div></div></div>
<div><p>AH Verspakket bami of nasi</p><p>Doos 755 - 890 gram</p><div><div><div><div>
<p role="definition" data-testid="product-card-current-price">5.99</p><p data-testid="product-card-original-price">6.99</p></div></div></div></div></div></div>
</body></html>"""


def test_ah():
    (o,) = ah.parse(AH_HTML, today=date(2026, 11, 30))
    assert (o.name, o.unit, o.price, o.old_price, o.promo, o.ext_id) == ("AH Verspakket bami of nasi", "Doos 755 - 890 gram", 5.99, 6.99, "€1 korting", "826552")
    assert (o.valid_from, o.valid_to) == (date(2026, 11, 30), date(2026, 12, 6))


def test_ah_period_over_new_year():
    assert ah.period("28 dec t.e.m. 3 jan", date(2026, 12, 27)) == (date(2026, 12, 28), date(2027, 1, 3))


CARREFOUR_HTML = """<div class="product js-product" data-pid="06395570"><div class="product-tile js-product-tile"
 data-select-item-event-object='{"event":"select_item","ecommerce":{"items":[{"item_id":"06395570","item_name":"Coca-Cola Original Taste 1,5 L","currency":"EUR","item_brand":"Coca-Cola","price":1.79}]}}'>
<div class="image-container"><a href="/nl/coca-cola/06395570.html"><img class="tile-image" src="https://cdn.carrefour.eu/420_06395570_T1.webp"></a></div>
<div class="tags-wrapper"> <div data-template='06395570' class="promo-tag body-caption-weight promo "> <i class="promo-tag-icon"></i> <span class="promo-tag-text">-25% voor 6</span> <div id='06395570' class="tooltip"><div class="tooltip-info"> <p class="promo-label">-25% voor 6</p> <p class="promo-validity-date">Aanbieding geldig t.e.m. 06/12/2026</p></div></div></div></div>
<div class="name-wrapper"><div class="pdp-link"><a class="link" href="/nl/coca-cola/06395570.html"><span class="desktop-name">Coca-Cola Original Taste 1,5 L</span></a></div></div>
<div class="pricing-wrapper"><div class="price-wrapper"><div class="price"><span><span class="sales"><span class="value" content="1.79"><span>1,79 €</span></span></span></span></div></div>
<div class="price-per-unit-wrapper"> 1,19 €/l </div></div></div></div>"""


def test_carrefour():
    (o,) = carrefour.parse(CARREFOUR_HTML, today=date(2026, 11, 30))
    assert (o.ext_id, o.name, o.brand, o.price, o.promo) == ("06395570", "Coca-Cola Original Taste 1,5 L", "Coca-Cola", 1.79, "-25% voor 6")
    assert o.valid_to == date(2026, 12, 6) and o.url == "https://www.carrefour.be/nl/coca-cola/06395570.html"


DELHAIZE_HTML = """<div data-testid="product-block"><div><h4><a data-testid="product-block-image-link" href="/nl/shop/Aperitief/Apero-Snack-Kaas/p/F2021070800083310000"></a></h4>
<img data-testid="product-block-image" src="https://static.delhaize.be/medias/13809757323294.jpg?imwidth=300">
<div data-testid="tag-promo" data-promo-type="MEMBER"><button data-testid="tag-promo-content"><div data-testid="tag-promo-label">-20%</div></button></div>
<div data-testid="product-block-product-name"><h3><span data-testid="product-brand">Delhaize </span><span data-testid="product-name">Apero | Snack | Kaas</span></h3></div>
<div data-testid="product-block-supplementary-price" aria-label="265 gr"><span>265 gr</span></div>
<div data-testid="product-block-price" aria-label="Prijs: 8 euro 99 cent"><div>€</div><div>8</div><sup>99</sup></div>
<div data-testid="product-id">F2021070800083310000</div></div></div>"""


def test_delhaize():
    (o,) = delhaize.parse(DELHAIZE_HTML)
    assert (o.name, o.price, o.promo, o.unit, o.note) == ("Delhaize Apero | Snack | Kaas", 8.99, "-20%", "265 gr", "superplus")
    assert o.ext_id == "F2021070800083310000"


def test_delhaize_price_without_aria():
    html_ = DELHAIZE_HTML.replace(' aria-label="Prijs: 8 euro 99 cent"', "")
    assert delhaize.parse(html_)[0].price == 8.99


COLRUYT_HTML = """<main><p>Colruyt Ninove</p><p>Geldig van 18/11 t.e.m. 1/12/2026.</p>
<div class="card card--article"><a href="/nl/producten/42104"><img src="https://static.colruytgroup.com/images/200x200/asset-3827247.jpg"></a>
<div class="card__section"><div class="card__body"><p class="card__text">COME A CASA lasagne bolognese</p><p class="card__quantity">400g</p></div>
<div class="card__art-info"><div class="card__price-info price-info"><div class="price-info__price"><div class="price-info__price-label"><span class="rounded-number">3</span><span class="comma">,</span><span class="decimal">79</span><span class="unit">/<span>st</span></span></div></div><span class="price-info__unit-price">9,48/kg</span></div>
<div class="promos promos--tile"><span class="promos__description"><strong>-25%</strong><span><span>vanaf 2 st</span><span>met Xtra</span></span></span></div></div></div></div>
<a href="/nl/acties/100293COLR" class="card promotion-card"><div class="promotion-card__image"><img src="https://static.colruytgroup.com/images/200x200/asset-4239625.jpg"></div><div class="promotion-card__brands">Lay's en Doritos</div><div class="promotion-card__action" top-promo="false"><div class="promotion-benefit__step"><span><strong>-20%</strong> vanaf 2 st</span></div></div><div class="promotion-card__promos"><div class="promotion-card__combine"><span>Combineer 6 producten</span></div></div></a>
</main>"""


def test_colruyt():
    o = {x.name: x for x in colruyt.parse(COLRUYT_HTML)}
    l = o["COME A CASA lasagne bolognese"]
    assert (l.price, l.unit, l.ext_id, l.note) == (3.79, "400g 9,48/kg", "42104", "xtra")
    assert l.promo.startswith("-25%") and (l.valid_from, l.valid_to) == (date(2026, 11, 18), date(2026, 12, 1))
    d = o["Lay's en Doritos"]
    assert (d.price, d.promo, d.unit, d.ext_id) == (None, "-20% vanaf 2 st", "Combineer 6 producten", "100293COLR")
    assert len(o) == 2


def test_matching():
    offers = [
        {"chain": "lidl", "ext_id": "1", "name": "Volle melk", "brand": None, "unit": "1 l", "price": 1.05},
        {"chain": "lidl", "ext_id": "2", "name": "Halfvolle melk", "brand": None, "unit": "1 l", "price": 0.99},
        {"chain": "aldi", "ext_id": "3", "name": "Melkchocolade", "brand": None, "unit": "200 g", "price": 1.2},
        {"chain": "carrefour", "ext_id": "4", "name": "Coca-Cola Original Taste 1,5 L", "brand": "Coca-Cola", "unit": None, "price": 1.79},
        {"chain": "ah", "ext_id": "5", "name": "Pepsi cola 1,5 L", "brand": None, "unit": None, "price": 1.5},
    ]
    r = best_per_chain("volle melk 1l", offers)
    assert r["lidl"][0]["ext_id"] == "1" and "aldi" not in r
    r = best_per_chain("coca-cola 1.5l", offers)
    assert list(r) == ["carrefour"]
    assert score("jupiler 24x25cl", offers[3]) == 0
    assert "lidl" not in best_per_chain("volle melk 1l", offers, exclude={"lidl:1", "lidl:2"})


def test_db_roundtrip(tmp_path):
    con = db.connect(tmp_path / "t.sqlite")
    run = db.start_run(con, "aldi")
    offers = aldi.parse(aldi_html())
    db.save_offers(con, offers, run)
    db.save_offers(con, offers, run)  # повторно → без дубликати
    db.finish_run(con, run, len(offers))
    cur = db.current_offers(con, date(2026, 12, 1))
    assert {r["ext_id"] for r in cur} == {"9566", "1002"}
    assert db.current_offers(con, date(2026, 12, 20)) == []
    assert db.status(con)[0]["ok"] == 1
