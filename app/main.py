"""Finanse Alicji: API + aplikacja na telefon. Wszystkie dane są przypisane do zalogowanej osoby."""
import os
import re
from datetime import date, timedelta
from functools import lru_cache
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import import_csv
import kategoryzacja as kat
import raport
from auth import wymagaj_zalogowanego
from baza import FirestoreRepo, zapewnij_grupy

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


@lru_cache
def get_repo():
    return FirestoreRepo()


@lru_cache
def get_ai():
    from ai import VertexAI
    return VertexAI(get_repo())


def uid(u: dict = Depends(wymagaj_zalogowanego)) -> str:
    return u["uid"]


class GrupaIn(BaseModel):
    nazwa: str = Field(min_length=1, max_length=40)
    typ: str = Field(pattern="^(wydatek|wplyw)$")
    obowiazkowa: bool = False
    budzet: Optional[float] = Field(default=None, ge=0, le=10_000_000)
    odkladanie: bool = False


class GrupaZmiana(BaseModel):
    nazwa: Optional[str] = Field(default=None, min_length=1, max_length=40)
    obowiazkowa: Optional[bool] = None
    odkladanie: Optional[bool] = None
    budzet: Optional[float] = Field(default=None, ge=0, le=10_000_000)
    bez_budzetu: bool = False


class WyborGrupy(BaseModel):
    grupa_id: str


class NowaOperacja(BaseModel):
    data: str
    opis: str = Field(min_length=1, max_length=300)
    kwota: float = Field(ge=-10_000_000, le=10_000_000)
    grupa_id: Optional[str] = None


class Import(BaseModel):
    tekst: str = Field(max_length=3_000_000)


class NowaRegula(BaseModel):
    fraza: str = Field(min_length=2, max_length=100)
    grupa_id: str


@app.get("/api/zdrowie")
def zdrowie():
    return {"ok": True}


@app.get("/api/konfiguracja")
def konfiguracja():
    return {"apiKey": os.environ.get("FIREBASE_API_KEY", "")}  # klucz przeglądarkowy, ograniczony do logowania


def _miesiac(m: Optional[str]) -> str:
    m = m or date.today().strftime("%Y-%m")
    if not raport.poprawny_miesiac(m):
        raise HTTPException(422, "Zły miesiąc (oczekiwane RRRR-MM)")
    return m


def _grupa(repo, u, gid):
    g = next((g for g in repo.grupy(u) if g["id"] == gid), None)
    if not g:
        raise HTTPException(404, "Nie ma takiej grupy")
    return g


def _opis_operacji(t, nazwy):
    return {"id": t["id"], "data": t["data"], "opis": t["opis"], "kwota": t["kwota"], "status": t.get("status"),
            "grupa_id": t.get("grupa_id"), "grupa": nazwy.get(t.get("grupa_id")),
            "propozycje": [{"id": g, "nazwa": nazwy[g]} for g in t.get("propozycje", []) if g in nazwy]}


@app.get("/api/stan")
def stan(miesiac: Optional[str] = None, u: str = Depends(uid), repo=Depends(get_repo)):
    m = _miesiac(miesiac)
    return raport.stan(zapewnij_grupy(repo, u), repo.transakcje(u, od=f"{m}-01", do=f"{m}-31"), m)


@app.get("/api/tydzien")
def tydzien(data: Optional[str] = None, u: str = Depends(uid), repo=Depends(get_repo)):
    try:
        dzien = date.fromisoformat(data) if data else date.today()
    except ValueError:
        raise HTTPException(422, "Zła data (oczekiwane RRRR-MM-DD)")
    pon = dzien - timedelta(days=dzien.weekday())
    od, do = pon.isoformat(), (pon + timedelta(days=6)).isoformat()
    return raport.tydzien(zapewnij_grupy(repo, u), repo.transakcje(u, od=od, do=do), od, do)


@app.get("/api/transakcje")
def transakcje(miesiac: Optional[str] = None, typ: Optional[str] = None, u: str = Depends(uid), repo=Depends(get_repo)):
    m = _miesiac(miesiac)
    nazwy = {g["id"]: g["nazwa"] for g in zapewnij_grupy(repo, u)}
    wynik = []
    for t in repo.transakcje(u, od=f"{m}-01", do=f"{m}-31"):
        if typ == "wplyw" and t["kwota"] <= 0 or typ == "wydatek" and t["kwota"] >= 0:
            continue
        wynik.append(_opis_operacji(t, nazwy))
    return wynik


@app.get("/api/alerty")
def alerty(u: str = Depends(uid), repo=Depends(get_repo)):
    grupy = zapewnij_grupy(repo, u)
    nazwy = {g["id"]: g["nazwa"] for g in grupy}
    wynik = []
    for t in repo.transakcje(u, status="alert"):
        o = _opis_operacji(t, nazwy)
        o["wszystkie_grupy"] = [{"id": g["id"], "nazwa": g["nazwa"]} for g in grupy if g["typ"] == ("wplyw" if t["kwota"] > 0 else "wydatek")]
        wynik.append(o)
    return wynik


@app.post("/api/transakcje/{tid}/grupa")
def wybierz(tid: str, w: WyborGrupy, u: str = Depends(uid), repo=Depends(get_repo)):
    if not repo.transakcja(u, tid):
        raise HTTPException(404, "Nie ma takiej operacji")
    _grupa(repo, u, w.grupa_id)
    return {"rozwiazane_dodatkowo": kat.wybierz_grupe(repo, u, tid, w.grupa_id)}


@app.delete("/api/transakcje/{tid}")
def usun_operacje(tid: str, u: str = Depends(uid), repo=Depends(get_repo)):
    repo.usun_transakcje(u, tid)
    return {"ok": True}


@app.post("/api/transakcje")
def dodaj_reczna(o: NowaOperacja, u: str = Depends(uid), repo=Depends(get_repo)):
    data = import_csv.parsuj_date(o.data)
    if not data or o.kwota == 0:
        raise HTTPException(422, "Podaj poprawną datę i kwotę")
    op = {"data": data, "opis": o.opis.strip(), "kwota": round(o.kwota, 2), "n": 1}
    tid = import_csv.id_operacji({**op, "opis": op["opis"] + "#reczna" + os.urandom(3).hex()})
    t = {"data": data, "opis": op["opis"], "kwota": op["kwota"], "klucz": kat.klucz_sprzedawcy(op["opis"]),
         "status": "nowa", "grupa_id": None, "propozycje": [], "zrodlo": "reczna"}
    repo.dodaj_transakcje(u, tid, t)
    if o.grupa_id:
        _grupa(repo, u, o.grupa_id)
        repo.aktualizuj_transakcje(u, tid, grupa_id=o.grupa_id, status="ok", zrodlo_grupy="reka")
    else:
        kat.przetworz(repo, get_ai(), u)
    return {"id": tid}


@app.post("/api/import")
def importuj(dane: Import, u: str = Depends(uid), repo=Depends(get_repo)):
    zapewnij_grupy(repo, u)
    try:
        ops, ostrzezenia = import_csv.parsuj(dane.tekst)
    except import_csv.BladImportu as e:
        raise HTTPException(422, str(e))
    nowe = 0
    for o in ops:
        t = {"data": o["data"], "opis": o["opis"], "kwota": o["kwota"], "klucz": kat.klucz_sprzedawcy(o["opis"]),
             "status": "nowa", "grupa_id": None, "propozycje": [], "zrodlo": "import"}
        nowe += bool(repo.dodaj_transakcje(u, import_csv.id_operacji(o), t))
    wynik = kat.przetworz(repo, get_ai(), u)
    return {"w_pliku": len(ops), "nowe": nowe, "juz_byly": len(ops) - nowe, "ostrzezenia": ostrzezenia, **wynik}


@app.post("/api/przetworz")
def przetworz(u: str = Depends(uid), repo=Depends(get_repo)):
    zapewnij_grupy(repo, u)
    return kat.przetworz(repo, get_ai(), u)


@app.get("/api/grupy")
def grupy(u: str = Depends(uid), repo=Depends(get_repo)):
    return zapewnij_grupy(repo, u)


@app.post("/api/grupy")
def dodaj_grupe(g: GrupaIn, u: str = Depends(uid), repo=Depends(get_repo)):
    istn = zapewnij_grupy(repo, u)
    if any(x["nazwa"].lower() == g.nazwa.strip().lower() and x["typ"] == g.typ for x in istn):
        raise HTTPException(409, "Taka grupa już istnieje")
    gid = repo.zapisz_grupe(u, None, {"nazwa": g.nazwa.strip(), "typ": g.typ, "obowiazkowa": g.obowiazkowa and g.typ == "wydatek",
                                       "budzet": g.budzet, "kolejnosc": len(istn),
                                       "odkladanie": g.odkladanie and g.typ == "wydatek"})
    return {"id": gid}


@app.put("/api/grupy/{gid}")
def zmien_grupe(gid: str, z: GrupaZmiana, u: str = Depends(uid), repo=Depends(get_repo)):
    gr = _grupa(repo, u, gid)
    zmiany = {}
    if z.nazwa is not None:
        nazwa = z.nazwa.strip()
        if any(x["id"] != gid and x["typ"] == gr["typ"] and x["nazwa"].lower() == nazwa.lower() for x in repo.grupy(u)):
            raise HTTPException(409, "Taka grupa już istnieje")
        zmiany["nazwa"] = nazwa
    if z.obowiazkowa is not None and gr["typ"] == "wydatek":
        zmiany["obowiazkowa"] = z.obowiazkowa
    if z.odkladanie is not None and gr["typ"] == "wydatek":
        zmiany["odkladanie"] = z.odkladanie
    if z.bez_budzetu:
        zmiany["budzet"] = None
    elif z.budzet is not None:
        zmiany["budzet"] = z.budzet
    if zmiany:
        repo.zapisz_grupe(u, gid, zmiany)
    return {"ok": True}


@app.delete("/api/grupy/{gid}")
def usun_grupe(gid: str, u: str = Depends(uid), repo=Depends(get_repo)):
    _grupa(repo, u, gid)
    repo.usun_grupe(u, gid)  # operacje z tej grupy wracają do alertów
    return {"ok": True}


@app.get("/api/reguly")
def reguly(u: str = Depends(uid), repo=Depends(get_repo)):
    nazwy = {g["id"]: g["nazwa"] for g in repo.grupy(u)}
    return [{"id": r["id"], "fraza": r["klucz"], "grupa": nazwy.get(r["grupa_id"], "(usunięta grupa)"),
             "aktywna": kat._aktywna(r), "potwierdzenia": r.get("potwierdzenia", 0)} for r in repo.reguly(u)]


@app.post("/api/reguly")
def dodaj_regule(r: NowaRegula, u: str = Depends(uid), repo=Depends(get_repo)):
    _grupa(repo, u, r.grupa_id)
    klucz = kat.klucz_sprzedawcy(r.fraza)
    if not klucz:
        raise HTTPException(422, "Podaj nazwę sprzedawcy (same litery)")
    repo.zapisz_regule(u, klucz, {"klucz": klucz, "grupa_id": r.grupa_id, "potwierdzenia": kat.POTWIERDZENIA_REGULY, "reczna": True})
    otwarte = [t for t in repo.transakcje(u, status="alert") if t.get("klucz") == klucz]
    for t in otwarte:
        kat._przypisz(repo, u, t["id"], r.grupa_id, "regula")
    return {"rozwiazane": len(otwarte)}


@app.delete("/api/reguly/{rid}")
def usun_regule(rid: str, u: str = Depends(uid), repo=Depends(get_repo)):
    repo.usun_regule(u, rid)
    return {"ok": True}


STATIC = os.path.join(os.path.dirname(__file__), "static")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/")
def index():
    return FileResponse(os.path.join(STATIC, "index.html"), headers={"Cache-Control": "no-cache"})


@app.get("/manifest.webmanifest")
def manifest():
    return FileResponse(os.path.join(STATIC, "manifest.webmanifest"), media_type="application/manifest+json")
