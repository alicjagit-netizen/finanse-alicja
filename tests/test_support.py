import pytest
from fastapi.testclient import TestClient

import baza
import main
import support
from auth import wymagaj_zalogowanego


class FalszyweAI:
    def __init__(self, odp):
        self.odp = odp

    def generuj(self, *a, **k):
        return self.odp


@pytest.fixture
def klient():
    repo = baza.PamiecRepo()
    main.app.dependency_overrides[main.get_repo] = lambda: repo
    main.app.dependency_overrides[wymagaj_zalogowanego] = lambda: {"uid": "a", "email": "x"}
    yield TestClient(main.app), repo
    main.app.dependency_overrides.clear()


def _ai(monkeypatch, odp):
    monkeypatch.setattr(main, "get_ai", lambda: FalszyweAI(odp))


def test_zakazane_rzeczy_sa_odrzucane():
    for js in ["fetch('https://zle.pl')", "localStorage.getItem('sesja')", "eval('1')", "location.href='x'",
               "document.createElement('script')", "x.onclick=1", "navigator.sendBeacon('u')"]:
        with pytest.raises(support.ZlaZmiana):
            support.sprawdz("", js)
    for css in ["@import 'x.css'", "a{background:url(https://zle.pl/x.png)}"]:
        with pytest.raises(support.ZlaZmiana):
            support.sprawdz(css, "")
    support.sprawdz(":root{--akcent:#235}", "finanse.poRysowaniu(()=>{document.title='x'})")
    support.sprawdz("a{background:url(data:image/png;base64,AAA)}", "")


def test_propozycja_nic_nie_zapisuje_a_zatwierdzenie_zapisuje(klient, monkeypatch):
    c, repo = klient
    _ai(monkeypatch, {"nazwa": "Niebieski", "wyjasnienie": "Zmienia kolor.", "css": ":root{--akcent:#235}", "js": ""})
    r = c.post("/api/support/zapytaj", json={"prosba": "zrób niebieski"}).json()
    assert r["css"] and c.get("/api/dostosowania").json()["wersje"] == []
    w = c.post("/api/dostosowania", json={"nazwa": r["nazwa"], "css": r["css"], "js": ""}).json()
    assert w["aktywna"]["css"] == ":root{--akcent:#235}" and len(w["wersje"]) == 1
    wid = w["wersje"][0]["id"]
    assert c.post("/api/dostosowania/aktywuj", json={"id": None}).json()["aktywna"] is None
    assert c.post("/api/dostosowania/aktywuj", json={"id": wid}).json()["aktywna"]["id"] == wid
    assert c.post("/api/dostosowania/aktywuj", json={"id": "nie-ma"}).status_code == 404


def test_zla_propozycja_ai_daje_422_i_zapis_zlego_kodu_jest_blokowany(klient, monkeypatch):
    c, repo = klient
    _ai(monkeypatch, {"nazwa": "x", "wyjasnienie": "y", "css": "", "js": "fetch('https://zle.pl')"})
    assert c.post("/api/support/zapytaj", json={"prosba": "wyślij dane"}).status_code == 422
    assert c.post("/api/dostosowania", json={"nazwa": "x", "css": "", "js": "eval('1')"}).status_code == 422


def test_dane_uzytkownikow_sa_rozdzielone_i_wymagane_logowanie(klient):
    c, repo = klient
    c.post("/api/dostosowania", json={"nazwa": "x", "css": "a{}", "js": ""})
    assert repo.dostosowania("inna") == {"wersje": [], "aktywna": None}
    main.app.dependency_overrides.pop(wymagaj_zalogowanego)
    assert TestClient(main.app).get("/api/dostosowania").status_code == 401


def test_naglowek_csp_blokuje_wysylke_poza_aplikacje(klient):
    c, _ = klient
    csp = c.get("/api/zdrowie").headers["content-security-policy"]
    assert "connect-src 'self' https://identitytoolkit.googleapis.com" in csp and "form-action 'self'" in csp


def test_zwykly_kod_nie_jest_blokowany_przez_pomylke():
    support.sprawdz("", "const koniec = new Date(); const dni = 3; let x = dni === 3; finanse.el('div', {klasa: 'k'}, `Dni: ${dni}`);")


# ---- zmiany danych przez AI support ----
def _dane(klient):
    c, repo = klient
    g = {x["nazwa"]: x for x in baza.zapewnij_grupy(repo, "a")}
    repo.dodaj_transakcje("a", "t1", {"data": "2026-12-10", "opis": "Kawa", "kwota": -12.5, "klucz": "kawa", "status": "ok", "grupa_id": g["Jedzenie na mieście"]["id"], "propozycje": []})
    return c, repo, g


def test_ai_proponuje_dane_nic_nie_zmienia_dopoki_nie_zatwierdzi(klient, monkeypatch):
    c, repo, g = _dane(klient)
    _ai(monkeypatch, {"nazwa": "Wpłata", "wyjasnienie": "Dopiszę wpłatę.", "css": "", "js": "", "akcje": [
        {"typ": "dodaj_wydatek", "id": "", "data": "2026-12-21", "opis": "Wpłata na oszczędności", "kwota": 300, "grupa": "oszczędności", "budzet": -1}]})
    r = c.post("/api/support/zapytaj", json={"prosba": "wpłaciłam 300 na oszczędności"}).json()
    assert r["akcje"][0]["tekst"].startswith("Wydatek 300,00 zł") and r["zmiana_wygladu"] is False
    assert len(repo.transakcje("a")) == 1                       # propozycja niczego nie zapisała
    ok = c.post("/api/support/wykonaj", json={"akcje": r["akcje"]}).json()["zrobiono"]
    ops = repo.transakcje("a")
    nowa = next(t for t in ops if t["opis"] == "Wpłata na oszczędności")
    assert len(ok) == 1 and nowa["kwota"] == -300 and nowa["grupa_id"] == g["Oszczędności"]["id"]


def test_zmiana_usuniecie_i_budzet(klient):
    c, repo, g = _dane(klient)
    z = c.post("/api/support/wykonaj", json={"akcje": [
        {"typ": "zmien_operacje", "id": "t1", "kwota": 20, "data": "", "opis": "", "grupa": "Wyjścia", "budzet": -1},
        {"typ": "ustaw_budzet", "id": "", "data": "", "opis": "", "kwota": 0, "grupa": "Uber", "budzet": 150}]})
    assert z.status_code == 200
    t = repo.transakcje("a")[0]
    assert t["kwota"] == -20 and t["grupa_id"] == g["Wyjścia"]["id"]            # znak wydatku zachowany
    assert next(x for x in repo.grupy("a") if x["nazwa"] == "Uber")["budzet"] == 150
    assert c.post("/api/support/wykonaj", json={"akcje": [{"typ": "usun_operacje", "id": "t1"}]}).status_code == 200
    assert repo.transakcje("a") == []


def test_wymyslone_id_zla_grupa_i_zly_typ_sa_odrzucane_a_calosc_nic_nie_zapisuje(klient):
    c, repo, g = _dane(klient)
    dobra = {"typ": "dodaj_wydatek", "opis": "x", "kwota": 5, "grupa": "Uber", "data": "", "id": "", "budzet": -1}
    for zla in [{"typ": "usun_operacje", "id": "wymyslone"}, {"typ": "dodaj_wydatek", "opis": "x", "kwota": 5, "grupa": "Nie ma"},
                {"typ": "dodaj_wydatek", "opis": "x", "kwota": 5, "grupa": "Wypłata"},      # wpływ użyty jako grupa wydatku
                {"typ": "drop_table"}, {"typ": "dodaj_wydatek", "opis": "x", "kwota": 99999999999, "grupa": "Uber"},
                {"typ": "ustaw_budzet", "grupa": "Uber", "budzet": -1}]:
        assert c.post("/api/support/wykonaj", json={"akcje": [dobra, zla]}).status_code == 422
    assert len(repo.transakcje("a")) == 1                                                   # także „dobra” nie została zapisana


def test_cudze_operacje_sa_niedostepne(klient):
    c, repo, g = _dane(klient)
    repo.dodaj_transakcje("inna", "obca", {"data": "2026-12-01", "opis": "Obca", "kwota": -1, "klucz": "o", "status": "ok", "grupa_id": None, "propozycje": []})
    assert c.post("/api/support/wykonaj", json={"akcje": [{"typ": "usun_operacje", "id": "obca"}]}).status_code == 422
    assert len(repo.transakcje("inna")) == 1
