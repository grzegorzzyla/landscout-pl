"""Galeria adresowo: tylko zdjęcia oferty, bez okładek „podobnych ofert".

Uruchomienie (z katalogu głównego repo):
    PYTHONIOENCODING=utf-8 python3 -m pytest scripts/tests -q

Fikstury są syntetyczne, ale odwzorowują znaczniki z prawdziwych stron (2026-11): slajd galerii
`alt … src` z wariantem `xbig`, zdjęcie główne `big`, miniatury `small` z `src` PRZED `alt`
oraz okładki podobnych ofert `…_cover@2x-….webp`. Prawdziwych stron nie trzymamy w repo —
zawierają dane sprzedającego.
"""
from __future__ import annotations

import fetch_listing

CDN = "https://s2.adresowa.pl/oi"


def _slide(pid: str, n: int, variant: str = "xbig") -> str:
    return (f'<div class="swiper-slide"><img class="" alt="Działka rolna Blizin. Zdjęcie {n}" '
            f'src="{CDN}/56/67/{pid}_{variant}-dzialka-rolna-piotrkowski-blizin.jpg" loading="lazy"></div>')


def _thumb(pid: str, n: int) -> str:
    # miniatura: src przed alt (inna kolejność niż w slajdzie) i alt nie zawsze zgodny z numerem
    return (f'<img tabindex="0" role="button" class="col-span-6 h-48" '
            f'src="{CDN}/3d/6a/{pid}_small-dzialka-rolna-piotrkowski-blizin.jpg" '
            f'alt="Działka rolna Blizin. Zdjęcie {n}" loading="lazy">')


def _similar_offer(pid: str) -> str:
    return (f'<picture><source srcset="{CDN}/3f/1c/{pid}_cover-dzialka-rolna-x.webp 1x, '
            f'{CDN}/3f/1c/{pid}_cover@2x-dzialka-rolna-x.webp 2x" type="image/webp">'
            f'<img src="{CDN}/3f/1c/{pid}_cover@2x-dzialka-rolna-x.webp" class="h-48" '
            f'alt="Działka rolna Niewierszyn" loading="lazy"></picture>')


SIMILAR = "".join(_similar_offer(p) for p in ("39e0f4_ee61", "3c7d08_f23f", "426e0c_72f0"))

BLIZIN = (
    '<div class="swiper">'
    + _slide("412f4a_d1a6", 1) + _slide("412f4a_6104", 2)
    + "</div>"
    # zdjęcie główne w wariancie big — duplikat 1. slajdu
    + f'<img class="size-full object-cover" alt="Działka rolna Blizin. Zdjęcie 1" '
      f'src="{CDN}/56/67/412f4a_d1a6_big-dzialka-rolna-piotrkowski-blizin.jpg" fetchpriority="high">'
    + _thumb("412f4a_6104", 1)
    + SIMILAR
)

CEKANOW_IDS = ["387ce4_3977", "387ce4_e30d", "387ce4_ebdb", "387ce4_78e3", "387ce4_c4e8"]
CEKANOW = (
    "".join(_slide(p, i + 1) for i, p in enumerate(CEKANOW_IDS))
    + "".join(_thumb(p, i + 1) for i, p in enumerate(CEKANOW_IDS))
    + SIMILAR
)


def _ids(urls: list[str]) -> list[str]:
    return [fetch_listing._ADRESOWO_PHOTO_ID.search(u).group(1) for u in urls]


def test_blizin_two_photos_in_page_order():
    imgs = fetch_listing._adresowo_gallery(BLIZIN)
    assert _ids(imgs) == ["412f4a_d1a6", "412f4a_6104"]


def test_cekanow_five_photos_in_page_order():
    imgs = fetch_listing._adresowo_gallery(CEKANOW)
    assert _ids(imgs) == CEKANOW_IDS


def test_prefers_xbig_even_if_smaller_variant_comes_first():
    html = _thumb("412f4a_d1a6", 1) + _slide("412f4a_d1a6", 1, "big") + _slide("412f4a_d1a6", 1)
    imgs = fetch_listing._adresowo_gallery(html)
    assert len(imgs) == 1 and "_xbig-" in imgs[0]


def test_never_returns_covers_or_webp():
    for html in (BLIZIN, CEKANOW, SIMILAR):
        for url in fetch_listing._adresowo_gallery(html):
            assert "_cover" not in url
            assert not url.endswith(".webp")


def test_no_gallery_gives_empty_list():
    # oferta bez zdjęć: tylko podobne oferty na stronie → pusto, bez sięgania po ich okładki
    assert fetch_listing._adresowo_gallery(SIMILAR) == []


def test_limit_40():
    html = "".join(_slide(f"{i:06x}_abcd", i + 1) for i in range(55))
    assert len(fetch_listing._adresowo_gallery(html)) == 40


def test_gallery_served_as_webp_is_kept():
    # rolę wyznacza alt + identyfikator, nie format — galeria w webp nie może zniknąć po cichu
    html = _slide("412f4a_d1a6", 1).replace(".jpg", ".webp") + SIMILAR
    assert _ids(fetch_listing._adresowo_gallery(html)) == ["412f4a_d1a6"]
