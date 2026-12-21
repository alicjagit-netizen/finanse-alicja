"""Zmiany danych proponowane przez AI support (wpłaty, wypłaty, poprawki kwot, budżety).
AI tylko proponuje; wykonanie następuje po zatwierdzeniu przez Alicję i zawsze po ponownej kontroli na serwerze."""
import os
from datetime import date

import import_csv
import kategoryzacja as kat

MAKS_AKCJI = 20
TYPY = ("dodaj_wplyw", "dodaj_wydatek", "zmien_operacje", "usun_operacje", "ustaw_budzet")
MAKS_KWOTA = 10_000_000


class BladAkcji(ValueError):
    pass


SCHEMAT_AKCJI = {"type": "array", "items": {"type": "object", "properties": {
    "typ": {"type": "string", "enum": list(TYPY)}, "id": {"type": "string"}, "data": {"type": "string"},
    "opis": {"type": "string"}, "kwota": {"type": "number"}, "grupa": {"type": "string"}, "budzet": {"type": "number"}},
    "required": ["typ", "id", "data", "opis", "kwota", "grupa", "budzet"]}}


def _zl(x):
    return f"{x:.2f}".replace(".", ",") + " zł"


def _grupa(grupy, nazwa, typ=None):
    g = next((g for g in grupy if g["nazwa"].strip().lower() == (nazwa or "").strip().lower() and (typ is None or g["typ"] == typ)), None)
    if not g:
        raise BladAkcji(f"Nie ma grupy „{nazwa}”" + (f" wśród grup {'wydatków' if typ == 'wydatek' else 'wpływów'}." if typ else "."))
    return g


def przygotuj(repo, uid, akcje):
    """Sprawdza listę akcji. Zwraca [{akcja znormalizowana, 'tekst': opis dla człowieka}] albo rzuca BladAkcji."""
    if not akcje:
        return []
    if len(akcje) > MAKS_AKCJI:
        raise BladAkcji(f"Za dużo zmian naraz (najwyżej {MAKS_AKCJI}).")
    grupy = repo.grupy(uid)
    po_id = {t["id"]: t for t in repo.transakcje(uid)}
    wynik, usuwane = [], set()
    for a in akcje:
        typ = a.get("typ")
        if typ not in TYPY:
            raise BladAkcji("Nieznany rodzaj zmiany.")
        n = {"typ": typ, "id": str(a.get("id") or ""), "data": str(a.get("data") or ""), "opis": str(a.get("opis") or "").strip()[:120],
             "kwota": float(a.get("kwota") or 0), "grupa": str(a.get("grupa") or "").strip(), "budzet": a.get("budzet")}
        if abs(n["kwota"]) > MAKS_KWOTA:
            raise BladAkcji("Kwota jest za duża.")
        if typ in ("dodaj_wplyw", "dodaj_wydatek"):
            wydatek = typ == "dodaj_wydatek"
            d = import_csv.parsuj_date(n["data"]) if n["data"] else date.today().isoformat()
            if not d or abs(n["kwota"]) < 0.01 or not n["opis"]:
                raise BladAkcji("Dodawana operacja musi mieć opis, kwotę i poprawną datę.")
            g = _grupa(grupy, n["grupa"], "wydatek" if wydatek else "wplyw") if n["grupa"] else None
            n.update(data=d, kwota=round(abs(n["kwota"]), 2), grupa=g["nazwa"] if g else "")
            tekst = f"{'Wydatek' if wydatek else 'Wpływ'} {_zl(n['kwota'])} „{n['opis']}” ({d})" + (f", grupa {g['nazwa']}" if g else ", bez grupy (trafi do alertów)")
        elif typ in ("zmien_operacje", "usun_operacje"):
            t = po_id.get(n["id"])
            if not t or n["id"] in usuwane:
                raise BladAkcji("Nie znalazłam operacji, której dotyczy zmiana.")
            nazwa = f"„{t['opis'][:40]}” {_zl(abs(t['kwota']))} ({t['data']})"
            if typ == "usun_operacje":
                usuwane.add(n["id"])
                tekst = f"Usunięcie operacji {nazwa}"
            else:
                zm = []
                if n["data"]:
                    d = import_csv.parsuj_date(n["data"])
                    if not d:
                        raise BladAkcji("Zła data.")
                    n["data"] = d; zm.append(f"data {d}")
                if n["opis"]:
                    zm.append(f"opis „{n['opis']}”")
                if abs(n["kwota"]) >= 0.01:
                    n["kwota"] = round(abs(n["kwota"]), 2); zm.append(f"kwota {_zl(n['kwota'])}")
                else:
                    n["kwota"] = 0
                if n["grupa"]:
                    g = _grupa(grupy, n["grupa"], "wydatek" if t["kwota"] < 0 else "wplyw"); n["grupa"] = g["nazwa"]; zm.append(f"grupa {g['nazwa']}")
                if not zm:
                    raise BladAkcji("Zmiana operacji nic nie zmienia.")
                tekst = f"Zmiana operacji {nazwa}: " + ", ".join(zm)
        else:  # ustaw_budzet
            g = _grupa(grupy, n["grupa"], "wydatek")
            b = a.get("budzet")
            if b is None or not isinstance(b, (int, float)) or b < 0 or b > MAKS_KWOTA:
                raise BladAkcji("Zły budżet.")
            n.update(grupa=g["nazwa"], budzet=round(float(b), 2))
            tekst = f"Budżet grupy {g['nazwa']}: " + (_zl(n["budzet"]) if n["budzet"] else "bez budżetu")
        wynik.append({**n, "tekst": tekst})
    return wynik


def wykonaj(repo, uid, akcje):
    """Po ponownej kontroli wykonuje akcje. Zwraca listę opisów tego, co zrobiono."""
    ok = przygotuj(repo, uid, akcje)
    grupy = {g["nazwa"].lower(): g for g in repo.grupy(uid)}
    for a in ok:
        g = grupy.get(a["grupa"].lower()) if a["grupa"] else None
        if a["typ"] in ("dodaj_wplyw", "dodaj_wydatek"):
            kwota = a["kwota"] if a["typ"] == "dodaj_wplyw" else -a["kwota"]
            tid = import_csv.id_operacji({"data": a["data"], "kwota": kwota, "opis": a["opis"] + "#support" + os.urandom(3).hex(), "n": 1})
            repo.dodaj_transakcje(uid, tid, {"data": a["data"], "opis": a["opis"], "kwota": kwota, "klucz": kat.klucz_sprzedawcy(a["opis"]),
                                             "status": "ok" if g else "nowa", "grupa_id": g["id"] if g else None, "propozycje": [],
                                             "zrodlo": "support", **({"zrodlo_grupy": "reka"} if g else {})})
        elif a["typ"] == "usun_operacje":
            repo.usun_transakcje(uid, a["id"])
        elif a["typ"] == "zmien_operacje":
            t = next(t for t in repo.transakcje(uid) if t["id"] == a["id"])
            pola = {}
            if a["data"]: pola["data"] = a["data"]
            if a["opis"]: pola["opis"] = a["opis"]; pola["klucz"] = kat.klucz_sprzedawcy(a["opis"])
            if a["kwota"]: pola["kwota"] = a["kwota"] if t["kwota"] > 0 else -a["kwota"]
            if g: pola.update(grupa_id=g["id"], status="ok", zrodlo_grupy="reka")
            repo.aktualizuj_transakcje(uid, a["id"], **pola)
        else:
            repo.zapisz_grupe(uid, g["id"], {"budzet": a["budzet"] or None})
    return [a["tekst"] for a in ok]
