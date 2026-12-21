import pytest
from fastapi.testclient import TestClient

import baza
import main
from ai import AIKlopot
from auth import wymagaj_zalogowanego


class AI:
    def klasyfikuj(self, ops, grupy):
        g = {x["nazwa"]: x["id"] for x in grupy}
        wynik = {}
        for o in ops:
            if "UBER" in o["opis"]:
                wynik[o["id"]] = {"g1": g["Uber"], "g2": None, "pewnosc": 0.98}
            else:
                ids = list(g.values())
                wynik[o["id"]] = {"g1": ids[0], "g2": ids[1], "pewnosc": 0.95 if "Wypłata" in o["opis"] else 0.4}
        return wynik


@pytest.fixture()
def klient():
    repo = baza.PamiecRepo()
    main.app.dependency_overrides[main.get_repo] = lambda: repo
    main.app.dependency_overrides[main.get_ai] = lambda: AI()
    main.app.dependency_overrides[wymagaj_zalogowanego] = lambda: {"uid": "ala", "email": "a@b"}
    main.get_ai = lambda: AI()
    yield TestClient(main.app), repo
    main.app.dependency_overrides.clear()


CSV = "data;opis;kwota\n2026-12-01;UBER TRIP;-23,40\n2026-12-02;ZABKA Z1;-12,99\n2026-12-03;Wypłata;5000\n"


def test_bez_logowania_401():
    c = TestClient(main.app)
    assert c.get("/api/stan").status_code == 401
    assert c.post("/api/import", json={"tekst": CSV}).status_code == 401


def test_caly_przeplyw_import_alert_wybor_i_wykres(klient):
    c, _ = klient
    w = c.post("/api/import", json={"tekst": CSV}).json()
    assert w["nowe"] == 3 and w["przypisane_ai"] == 2 and w["alerty"] == 1
    again = c.post("/api/import", json={"tekst": CSV}).json()
    assert again["nowe"] == 0 and again["juz_byly"] == 3          # drugi raz nic się nie dubluje
    al = c.get("/api/alerty").json()
    assert len(al) == 1 and len(al[0]["propozycje"]) == 2 and al[0]["wszystkie_grupy"]
    zabka = next(a for a in al if "ZABKA" in a["opis"])
    gid = zabka["propozycje"][0]["id"]
    assert c.post(f"/api/transakcje/{zabka['id']}/grupa", json={"grupa_id": gid}).status_code == 200
    s = c.get("/api/stan?miesiac=2026-12").json()
    assert s["wydatki"]["razem"] == 36.39 and s["alerty"] == 0 and s["wplywy"]["razem"] == 5000
    assert s["bilans"] == round(5000 - 36.39, 2)
    assert {k["nazwa"] for k in s["kolo_obowiazkowosc"]} <= {"Obowiązkowe", "Nieobowiązkowe", "Do przypisania"}


def test_zly_plik_daje_czytelny_blad(klient):
    c, _ = klient
    r = c.post("/api/import", json={"tekst": "a;b\n1;2"})
    assert r.status_code == 422 and "kolumn" in r.json()["detail"]


def test_grupy_budzet_i_edycja(klient):
    c, _ = klient
    g = c.get("/api/grupy").json()
    uber = next(x for x in g if x["nazwa"] == "Uber")
    assert c.put(f"/api/grupy/{uber['id']}", json={"budzet": 150, "obowiazkowa": True}).status_code == 200
    assert next(x for x in c.get("/api/grupy").json() if x["id"] == uber["id"])["budzet"] == 150
    assert c.post("/api/grupy", json={"nazwa": "Uber", "typ": "wydatek"}).status_code == 409
    assert c.post("/api/grupy", json={"nazwa": "Kosmetyki", "typ": "wydatek"}).status_code == 200
    assert c.put(f"/api/grupy/{uber['id']}", json={"bez_budzetu": True}).status_code == 200
    assert c.put("/api/grupy/nie-ma", json={"nazwa": "x"}).status_code == 404


def test_dane_sa_osobne_dla_kazdej_osoby(klient):
    c, repo = klient
    c.post("/api/import", json={"tekst": CSV})
    main.app.dependency_overrides[wymagaj_zalogowanego] = lambda: {"uid": "ktos-inny", "email": "x@y"}
    assert c.get("/api/transakcje?miesiac=2026-12").json() == []
    assert c.get("/api/alerty").json() == []


def test_regula_reczna(klient):
    c, _ = klient
    c.post("/api/import", json={"tekst": CSV})
    g = {x["nazwa"]: x["id"] for x in c.get("/api/grupy").json()}
    r = c.post("/api/reguly", json={"fraza": "ZABKA", "grupa_id": g["Jedzenie na mieście"]}).json()
    assert r["rozwiazane"] == 1
    assert c.get("/api/reguly").json()[0]["aktywna"] is True


def test_zly_miesiac(klient):
    c, _ = klient
    assert c.get("/api/stan?miesiac=2026-13").status_code == 422
