"""Województwo: źródła w kolejności zaufania i osobne pole, które nie rusza tagów użytkownika."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import manage_listing as ml  # noqa: E402
import voivodeship as V  # noqa: E402


def test_normalize():
    assert V.normalize("Warmińsko-mazurskie") == "warmińsko-mazurskie"
    assert V.normalize("woj. łódzkie") == "łódzkie"
    assert V.normalize("hajnowski") is None          # KOWR wpisuje w region POWIAT
    assert V.normalize(None) is None


def test_priority_parcel_over_portal_over_uldk(monkeypatch):
    calls = []
    monkeypatch.setattr(V, "lookup_uldk", lambda lat, lon: calls.append(1) or "mazowieckie")
    fm = {"parcel": {"voivodeship": "podlaskie"}, "location": {"region": "Łódzkie"}, "lat": 52, "lon": 21}
    assert V.resolve(fm) == "podlaskie"
    fm.pop("parcel")
    assert V.resolve(fm) == "łódzkie"
    fm["location"] = {"region": "hajnowski"}
    assert V.resolve(fm) == "mazowieckie" and calls == [1]


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setattr(ml, "LISTINGS_DIR", str(tmp_path / "listings"))
    monkeypatch.setattr(ml, "DELETED_DIR", str(tmp_path / "listings" / "deleted"))
    monkeypatch.setattr(ml, "PHOTOS_DIR", str(tmp_path / "photos"))
    monkeypatch.setattr(ml.common, "geocode", lambda q: None)
    calls = []
    monkeypatch.setattr(ml.voivodeship, "lookup_uldk", lambda lat, lon: calls.append(1) or "łódzkie")
    return calls


REC = {"source": "olx", "source_id": "1", "url": "https://www.olx.pl/d/oferta/x", "title": "t",
       "lat": 51.3, "lon": 19.7, "location": {"city": "X", "region": None}}


def test_upsert_sets_field_and_never_touches_user_tags(db):
    lid, _ = ml.upsert_record(dict(REC))
    fm, _ = ml.load_listing(lid)
    assert fm["voivodeship"] == "łódzkie" and not fm.get("tags")
    ml.set_tags(lid, ["las", "mazowieckie"])          # własny tag, nawet o nazwie województwa
    ml.upsert_record(dict(REC))                       # ponowny ingest
    fm, _ = ml.load_listing(lid)
    assert fm["tags"] == ["las", "mazowieckie"]
    assert db == [1]                                  # ULDK tylko raz — przy znanym polu już nie


def test_cheap_source_corrects_known_value(db):
    lid, _ = ml.upsert_record(dict(REC))
    ml.upsert_record({**REC, "location": {"city": "X", "region": "Mazowieckie"}})
    assert ml.load_listing(lid)[0]["voivodeship"] == "mazowieckie"
