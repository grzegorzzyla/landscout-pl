"""Ponowny ingest a stare zdjęcia: domyślnie pusta galeria NIE kasuje zapisanych (zwykle to awaria
pobierania), z --replace-photos kasuje — także wtedy, gdy oferta naprawdę nie ma zdjęć.

Na tymczasowej bazie (monkeypatch katalogów) i bez sieci: fetch_listing i pobieranie zdjęć podmienione.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import fetch_listing  # noqa: E402
import fetch_photos  # noqa: E402
import ingest_listing  # noqa: E402
import manage_listing as ml  # noqa: E402

URL = "https://adresowo.pl/o/dzialka-rolna-test-x0test"
BAD = ["https://s2.adresowa.pl/oi/3f/1c/39e0f4_ee61_cover@2x-dzialka-rolna-x.webp"]
GOOD = ["https://s2.adresowa.pl/oi/56/67/412f4a_d1a6_xbig-dzialka-rolna-x.jpg"]


@pytest.fixture
def db(tmp_path, monkeypatch):
    listings = tmp_path / "listings"
    monkeypatch.setattr(ml, "LISTINGS_DIR", str(listings))
    monkeypatch.setattr(ml, "DELETED_DIR", str(listings / "deleted"))
    monkeypatch.setattr(ml, "PHOTOS_DIR", str(tmp_path / "photos"))
    monkeypatch.setattr(ml.common, "geocode", lambda q: None)
    monkeypatch.setattr(ml.voivodeship, "lookup_uldk", lambda lat, lon: None)

    def fake_photos(listing_id, urls, max_count):
        fm, body = ml.load_listing(listing_id)
        fm["photos"] = [f"photos/{listing_id}/{i + 1:02d}.jpg" for i, _ in enumerate(fm.get("images") or [])]
        ml.save_listing(listing_id, fm, body)
        return fm["photos"]

    monkeypatch.setattr(fetch_photos, "fetch", fake_photos)
    state = {"images": BAD}

    def fake_fetch(url):
        return [{"source": "adresowo", "source_id": "x0test", "url": URL, "title": "Działka test",
                 "lat": 52.0, "lon": 20.0, "images": list(state["images"])}], {"source": "adresowo"}

    monkeypatch.setattr(fetch_listing, "fetch", fake_fetch)
    return state


def _first_ingest(state):
    out = ingest_listing.ingest_one(URL)
    lid = out["id"]
    ml.set_field(lid, "cover", f"photos/{lid}/01.jpg")
    ml.set_field(lid, "map_photo", f"photos/{lid}/01.jpg")
    return lid


def test_default_reingest_keeps_images_when_card_has_none(db):
    lid = _first_ingest(db)
    db["images"] = []
    ingest_listing.ingest_one(URL)
    fm, _ = ml.load_listing(lid)
    assert fm["images"] == BAD          # pusta lista = być może awaria pobrania, nie kasujemy


def test_replace_photos_clears_images_when_card_has_none(db):
    lid = _first_ingest(db)
    db["images"] = []
    out = ingest_listing.ingest_one(URL, replace_photos=True)
    fm, _ = ml.load_listing(lid)
    assert fm["images"] == [] and fm["photos"] == [] and out["photos"] == 0
    assert fm.get("cover") is None and fm.get("map_photo") is None


def test_replace_photos_swaps_gallery_and_resets_cover(db):
    lid = _first_ingest(db)
    db["images"] = GOOD
    ingest_listing.ingest_one(URL, replace_photos=True)
    fm, _ = ml.load_listing(lid)
    assert fm["images"] == GOOD and len(fm["photos"]) == 1
    assert fm.get("cover") is None      # wybór okładki do powtórzenia (properties-photos)
