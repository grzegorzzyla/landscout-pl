"""
region_tag.py — tag z województwem oferty (np. `warmińsko-mazurskie`) do filtrowania na stronie.

Skąd województwo, w kolejności zaufania:
  1. `parcel.voivodeship` — z deep-dive (ULDK, dla potwierdzonej działki pewne),
  2. `location.region` z portalu — ale tylko gdy to faktycznie nazwa województwa (OLX i adresowo ją
     podają; KOWR wpisuje tam POWIAT, Otodom/Morizon nic),
  3. ULDK `GetVoivodeshipByXY` po współrzędnych. Zwraca sam kod TERYT (pole nazwy przychodzi puste),
     stąd lokalna tabela kodów. Centroid miejscowości (`coords_approx`) wystarcza — województwo to
     za duża jednostka, by przybliżona pozycja ją myliła (poza pojedynczymi wsiami na granicy).

Tag regionu jest „zarządzany": oferta ma najwyżej JEDEN tag-województwo, a inny jest podmieniany
(np. po deep-dive, który przeniósł działkę). Pozostałych tagów użytkownika nie ruszamy. Gdy
województwa nie da się ustalić, tagi zostają bez zmian.
"""
from __future__ import annotations

from typing import Any

TERYT = {
    "02": "dolnośląskie", "04": "kujawsko-pomorskie", "06": "lubelskie", "08": "lubuskie",
    "10": "łódzkie", "12": "małopolskie", "14": "mazowieckie", "16": "opolskie",
    "18": "podkarpackie", "20": "podlaskie", "22": "pomorskie", "24": "śląskie",
    "26": "świętokrzyskie", "28": "warmińsko-mazurskie", "30": "wielkopolskie",
    "32": "zachodniopomorskie",
}
NAMES = set(TERYT.values())


def normalize(name: Any) -> str | None:
    """'Warmińsko-Mazurskie' / 'woj. łódzkie' → kanoniczna nazwa albo None, gdy to nie województwo."""
    if not isinstance(name, str):
        return None
    n = name.strip().lower().removeprefix("województwo").removeprefix("woj.").strip()
    n = n.replace(" - ", "-").replace(" ", "-")
    return n if n in NAMES else None


def lookup_uldk(lat: float, lon: float, timeout: float = 8.0) -> str | None:
    """Województwo spod punktu (ULDK). Błąd sieci / punkt poza Polską → None."""
    import httpx
    try:
        r = httpx.get("https://uldk.gugik.gov.pl/",
                      params={"request": "GetVoivodeshipByXY", "xy": f"{lon},{lat},4326",
                              "result": "teryt"}, timeout=timeout)
        lines = r.text.strip().splitlines()
        if len(lines) < 2 or lines[0].strip() != "0":
            return None
        return TERYT.get(lines[1].split("|")[0].strip())
    except Exception:  # noqa: BLE001
        return None


def voivodeship_for(fm: dict, lookup: bool = True) -> str | None:
    v = normalize((fm.get("parcel") or {}).get("voivodeship"))
    if v:
        return v
    v = normalize((fm.get("location") or {}).get("region"))
    if v:
        return v
    if lookup and fm.get("lat") and fm.get("lon"):
        try:
            return lookup_uldk(float(fm["lat"]), float(fm["lon"]))
        except (TypeError, ValueError):
            return None
    return None


def apply(fm: dict, lookup: bool = True) -> bool:
    """Ustaw tag-województwo w `fm` (w miejscu). Zwraca True, gdy lista tagów się zmieniła."""
    v = voivodeship_for(fm, lookup)
    if not v:
        return False
    old = list(fm.get("tags") or [])
    new = [t for t in old if normalize(t) is None] + [v]
    if new == old:
        return False
    fm["tags"] = new
    return True
