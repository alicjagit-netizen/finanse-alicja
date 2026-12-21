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
