"""Ponowny ingest a galeria: `images: []` (karta bez zdjęć) czyści zapisaną, `None` (źródło nie podaje
galerii, np. gethome) ją zostawia, a zmiana galerii zeruje cover/map_photo — pliki NN.jpg są pobierane
od nowa po kolei, więc stara okładka wskazywałaby cudze zdjęcie.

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
    monkeypatch.setattr(ml, "LISTINGS_DIR", str(tmp_path / "listings"))
    monkeypatch.setattr(ml, "DELETED_DIR", str(tmp_path / "listings" / "deleted"))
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
                 "lat": 52.0, "lon": 20.0, "images": state["images"]}], {"source": "adresowo"}

    monkeypatch.setattr(fetch_listing, "fetch", fake_fetch)
    return state


def _ingest_with_cover(state):
    lid = ingest_listing.ingest_one(URL)["id"]
    ml.set_field(lid, "cover", f"photos/{lid}/01.jpg")
    ml.set_field(lid, "map_photo", f"photos/{lid}/01.jpg")
    return lid


def test_card_without_photos_clears_gallery_and_cover(db):
    lid = _ingest_with_cover(db)
    db["images"] = []
    out = ingest_listing.ingest_one(URL)
    fm, _ = ml.load_listing(lid)
    assert fm["images"] == [] and fm["photos"] == [] and out["photos"] == 0
    assert "cover" not in fm and "map_photo" not in fm


def test_changed_gallery_resets_cover(db):
    lid = _ingest_with_cover(db)
    db["images"] = GOOD
    ingest_listing.ingest_one(URL)
    fm, _ = ml.load_listing(lid)
    assert fm["images"] == GOOD and len(fm["photos"]) == 1
    assert "cover" not in fm                 # wybór okładki do powtórzenia (properties-photos)


def test_unchanged_gallery_keeps_cover(db):
    lid = _ingest_with_cover(db)
    ingest_listing.ingest_one(URL)
    fm, _ = ml.load_listing(lid)
    assert fm["cover"] == f"photos/{lid}/01.jpg" and fm["map_photo"] == f"photos/{lid}/01.jpg"


def test_source_without_gallery_keeps_stored_images(db):
    lid = _ingest_with_cover(db)
    db["images"] = None                      # np. gethome — nie czyta zdjęć z karty
    ingest_listing.ingest_one(URL)
    fm, _ = ml.load_listing(lid)
    assert fm["images"] == BAD and fm["cover"] == f"photos/{lid}/01.jpg"
