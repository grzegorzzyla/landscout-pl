"""Tag-województwo: źródła w kolejności zaufania i jeden „zarządzany" tag na ofertę (bez sieci)."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import region_tag as R  # noqa: E402


def test_normalize():
    assert R.normalize("Warmińsko-mazurskie") == "warmińsko-mazurskie"
    assert R.normalize("woj. łódzkie") == "łódzkie"
    assert R.normalize("hajnowski") is None          # KOWR wpisuje w region POWIAT
    assert R.normalize(None) is None


def test_priority_parcel_over_portal_over_uldk(monkeypatch):
    calls = []
    monkeypatch.setattr(R, "lookup_uldk", lambda lat, lon: calls.append(1) or "mazowieckie")
    fm = {"parcel": {"voivodeship": "podlaskie"}, "location": {"region": "Łódzkie"}, "lat": 52, "lon": 21}
    assert R.voivodeship_for(fm) == "podlaskie"
    fm.pop("parcel")
    assert R.voivodeship_for(fm) == "łódzkie"
    fm["location"] = {"region": "hajnowski"}
    assert R.voivodeship_for(fm) == "mazowieckie" and calls == [1]


def test_apply_keeps_user_tags_and_replaces_old_region():
    fm = {"tags": ["las", "mazowieckie", "widok"], "parcel": {"voivodeship": "warmińsko-mazurskie"}}
    assert R.apply(fm, lookup=False)
    assert fm["tags"] == ["las", "widok", "warmińsko-mazurskie"]
    assert not R.apply(fm, lookup=False)              # idempotentne


def test_apply_unknown_leaves_tags():
    fm = {"tags": ["las"], "location": {"region": None}}
    assert not R.apply(fm, lookup=False) and fm["tags"] == ["las"]
