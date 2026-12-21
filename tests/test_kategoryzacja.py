import baza
import kategoryzacja as kat
from ai import AIKlopot

U = "ala"


class FakeAI:
    def __init__(self, odp=None, blad=False):
        self.odp, self.blad, self.wywolania = odp or {}, blad, 0

    def klasyfikuj(self, ops, grupy):
        self.wywolania += 1
        if self.blad:
            raise AIKlopot("limit")
        return {o["id"]: self.odp[o["id"]] for o in ops if o["id"] in self.odp}


def start():
    r = baza.PamiecRepo()
    g = {x["nazwa"]: x["id"] for x in baza.zapewnij_grupy(r, U)}
    return r, g


def dodaj(r, tid, opis, kwota=-10.0):
    r.dodaj_transakcje(U, tid, {"data": "2026-12-01", "opis": opis, "kwota": kwota, "klucz": kat.klucz_sprzedawcy(opis),
                                "status": "nowa", "grupa_id": None, "propozycje": []})


def test_grupy_startowe():
    r, g = start()
    assert {"Obowiązkowe wydatki", "Ubrania", "Oszczędności", "Wspólne konto", "Wyjścia", "Uber", "Jedzenie na mieście"} <= set(g)
    obow = [x for x in r.grupy(U) if x["obowiazkowa"]]
    assert [x["nazwa"] for x in obow] == ["Obowiązkowe wydatki"]


def test_pewne_ai_przypisuje_a_niepewne_idzie_do_alertow_z_dwiema_propozycjami():
    r, g = start()
    dodaj(r, "a", "UBER TRIP 123")
    dodaj(r, "b", "ZABKA Z5555")
    ai = FakeAI({"a": {"g1": g["Uber"], "g2": None, "pewnosc": 0.97},
                 "b": {"g1": g["Jedzenie na mieście"], "g2": g["Obowiązkowe wydatki"], "pewnosc": 0.5}})
    w = kat.przetworz(r, ai, U)
    assert r.transakcja(U, "a")["grupa_id"] == g["Uber"] and r.transakcja(U, "a")["status"] == "ok"
    b = r.transakcja(U, "b")
    assert b["status"] == "alert" and b["grupa_id"] is None and b["propozycje"] == [g["Jedzenie na mieście"], g["Obowiązkowe wydatki"]]
    assert (w["przypisane_ai"], w["alerty"]) == (1, 1)


def test_ai_nie_dziala_to_alert_bez_propozycji_a_nic_sie_nie_psuje():
    r, g = start()
    dodaj(r, "a", "COS")
    w = kat.przetworz(r, FakeAI(blad=True), U)
    assert r.transakcja(U, "a")["status"] == "alert" and w["komunikat"]


def test_wplyw_idzie_do_grup_wplywow():
    r, g = start()
    dodaj(r, "w", "Wynagrodzenie firma", 5000)
    ai = FakeAI({"w": {"g1": g["Wypłata"], "g2": None, "pewnosc": 0.95}})
    kat.przetworz(r, ai, U)
    assert r.transakcja(U, "w")["grupa_id"] == g["Wypłata"]


def test_uczenie_sie_regula_po_dwoch_takich_samych_wyborach_i_rozwiazuje_otwarte():
    r, g = start()
    for i in "abc":
        dodaj(r, i, f"ZABKA Z{ord(i)}")
        r.aktualizuj_transakcje(U, i, status="alert")
    assert kat.wybierz_grupe(r, U, "a", g["Jedzenie na mieście"]) == 0       # jeden wybór: jeszcze nie reguła
    assert r.transakcja(U, "c")["status"] == "alert"
    assert kat.wybierz_grupe(r, U, "b", g["Jedzenie na mieście"]) == 1       # drugi: reguła + zamyka "c"
    assert r.transakcja(U, "c")["grupa_id"] == g["Jedzenie na mieście"]
    dodaj(r, "d", "ZABKA Z999")
    ai = FakeAI()
    kat.przetworz(r, ai, U)
    assert r.transakcja(U, "d")["zrodlo_grupy"] == "regula" and ai.wywolania == 0


def test_usuniecie_grupy_zwraca_operacje_do_alertow():
    r, g = start()
    dodaj(r, "a", "x")
    kat._przypisz(r, U, "a", g["Ubrania"], "reka")
    r.usun_grupe(U, g["Ubrania"])
    assert r.transakcja(U, "a")["status"] == "alert" and r.transakcja(U, "a")["grupa_id"] is None


def test_opis_do_ai_nie_zawiera_numerow_kont():
    from ai import oczysc_opis
    assert "12345678" not in oczysc_opis("Przelew 12 3456 7890 1234 jan@ex.pl")
    assert "@" not in oczysc_opis("a jan@ex.pl b")
