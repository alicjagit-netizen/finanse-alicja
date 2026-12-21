import baza
import raport
from fastapi.testclient import TestClient
import main
from auth import wymagaj_zalogowanego


def _g(repo, u="a"):
    return {x["nazwa"]: x for x in baza.zapewnij_grupy(repo, u)}


def test_nowe_konto_ma_gielde_i_flagi():
    g = _g(baza.PamiecRepo())
    assert {"Oszczędności", "Giełda", "Wspólne konto"} == {n for n, x in g.items() if x["odkladanie"]}


def test_stare_konto_dostaje_gielde_raz_i_flagi():
    r = baza.PamiecRepo()
    for i, n in enumerate(["Oszczędności", "Wspólne konto", "Uber"]):
        r.zapisz_grupe("a", None, {"nazwa": n, "typ": "wydatek", "obowiazkowa": False, "budzet": None, "kolejnosc": i})
    g = _g(r)
    assert g["Giełda"]["odkladanie"] and g["Oszczędności"]["odkladanie"] and not g["Uber"]["odkladanie"]
    assert len(baza.zapewnij_grupy(r, "a")) == 4          # drugie wywołanie niczego nie dokłada
    r.usun_grupe("a", g["Giełda"]["id"])
    assert "Giełda" not in _g(r)                           # usunięta grupa nie wraca


def test_procenty_tygodnia():
    r = baza.PamiecRepo(); g = _g(r)
    ops = [{"kwota": -300, "grupa_id": g["Oszczędności"]["id"]}, {"kwota": -100, "grupa_id": g["Giełda"]["id"]},
           {"kwota": -100, "grupa_id": g["Wspólne konto"]["id"]}, {"kwota": -50, "grupa_id": g["Uber"]["id"]}, {"kwota": 1000, "grupa_id": None}]
    w = raport.tydzien(list(g.values()), ops, "2026-12-14", "2026-12-20")
    assert w["razem"] == 500 and w["procent_wplywow"] == 50.0
    assert {k["nazwa"]: k["procent"] for k in w["kawalki"]} == {"Oszczędności": 60.0, "Giełda": 20.0, "Wspólne konto": 20.0}


def test_api_tygodnia_poniedzialek_niedziela():
    repo = baza.PamiecRepo()
    main.app.dependency_overrides[main.get_repo] = lambda: repo
    main.app.dependency_overrides[wymagaj_zalogowanego] = lambda: {"uid": "a", "email": "x"}
    try:
        c = TestClient(main.app)
        w = c.get("/api/tydzien?data=2026-12-17").json()        # czwartek
        assert (w["od"], w["do"]) == ("2026-12-14", "2026-12-20") and w["razem"] == 0
        assert c.get("/api/tydzien?data=zle").status_code == 422
    finally:
        main.app.dependency_overrides.clear()


def test_klucz_api_ignoruje_atrape(monkeypatch):
    import ai
    monkeypatch.setenv("GEMINI_API_KEY", "brak")
    assert ai.klucz_api() == ""
    monkeypatch.setenv("GEMINI_API_KEY", "x" * 39)
    assert ai.klucz_api()
