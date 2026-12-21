import pytest
import import_csv as ic


def test_standardowy_format():
    ops, _ = ic.parsuj("data;opis;kwota\n2026-12-01;UBER *TRIP;-23,40\n2026-12-02;Wypłata;4 500,00\n")
    assert [(o["data"], o["kwota"]) for o in ops] == [("2026-12-01", -23.4), ("2026-12-02", 4500.0)]


def test_polski_bank_z_przecinkami_i_kropkami():
    ops, _ = ic.parsuj('Data operacji,Kontrahent,Tytuł,Kwota\n01.12.2026,ŻABKA Z5555,Zakup kartą,"-12,99 PLN"\n')
    assert ops[0]["kwota"] == -12.99 and "ŻABKA" in ops[0]["opis"] and "Zakup" in ops[0]["opis"]


def test_bez_naglowka():
    ops, _ = ic.parsuj("2026-12-01;Biedronka;-45.10\n")
    assert ops[0]["opis"] == "Biedronka" and ops[0]["kwota"] == -45.1


def test_formaty_kwot():
    assert ic.parsuj_kwote("1.234,56") == 1234.56
    assert ic.parsuj_kwote("1,234.56") == 1234.56
    assert ic.parsuj_kwote("−5,00") == -5.0
    assert ic.parsuj_kwote("abc") is None


def test_zle_wiersze_sa_pomijane_z_ostrzezeniem():
    ops, ost = ic.parsuj("data;opis;kwota\nnie-data;x;1\n2026-12-01;ok;-1\n")
    assert len(ops) == 1 and ost


def test_brak_kolumn_to_czytelny_blad():
    with pytest.raises(ic.BladImportu):
        ic.parsuj("a;b;c\n1;2;3\n")


def test_identyczne_wiersze_tego_samego_dnia_nie_zlewaja_sie_i_import_jest_powtarzalny():
    t = "data;opis;kwota\n2026-12-01;Kawa;-10\n2026-12-01;Kawa;-10\n"
    a, _ = ic.parsuj(t)
    b, _ = ic.parsuj(t)
    ids = [ic.id_operacji(o) for o in a]
    assert len(set(ids)) == 2 and ids == [ic.id_operacji(o) for o in b]
