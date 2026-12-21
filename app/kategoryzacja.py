"""Przypisywanie operacji do grup: najpierw reguły Alicji, potem AI, a przy wątpliwości alert z dwoma przyciskami."""
import re
import unicodedata

from ai import AIKlopot

PROG_AUTO = 0.9          # AI przypisuje samo tylko przy tej pewności
POTWIERDZENIA_REGULY = 2  # reguła z kliknięć działa po dwóch takich samych wyborach
PACZKA = 30
MAKS_PACZEK = 8           # jedno wywołanie obsługuje do 240 operacji, resztę dokończy kolejne
STOP = {"platnosc", "platnosci", "karta", "karty", "karta", "zakup", "przelew", "transakcja", "operacja", "pln",
        "data", "blik", "internetowa", "wychodzacy", "przychodzacy", "zwykly", "dla", "oraz", "tytul", "tytulem"}


def klucz_sprzedawcy(opis: str) -> str:
    t = opis.lower().replace("ł", "l")
    t = "".join(c for c in unicodedata.normalize("NFKD", t) if not unicodedata.combining(c))
    slowa = [s for s in re.findall(r"[a-z]{3,}", re.sub(r"\d+", " ", t)) if s not in STOP]
    return " ".join(slowa[:2])


def _aktywna(r):
    return r.get("reczna") or r.get("potwierdzenia", 0) >= POTWIERDZENIA_REGULY


def _przypisz(repo, uid, tid, gid, zrodlo):
    repo.aktualizuj_transakcje(uid, tid, grupa_id=gid, status="ok", propozycje=[], zrodlo_grupy=zrodlo)


def zastosuj_reguly(repo, uid, operacje):
    """Zwraca operacje, którym żadna reguła nie pasowała."""
    reguly = {r["klucz"]: r for r in repo.reguly(uid) if _aktywna(r)}
    grupy = {g["id"] for g in repo.grupy(uid)}
    reszta = []
    for t in operacje:
        r = reguly.get(t.get("klucz", ""))
        if r and r["grupa_id"] in grupy:
            _przypisz(repo, uid, t["id"], r["grupa_id"], "regula")
        else:
            reszta.append(t)
    return reszta


def przetworz(repo, ai, uid):
    """Przetwarza operacje 'nowa' i alerty bez propozycji. Zwraca podsumowanie."""
    grupy = repo.grupy(uid)
    do_zrobienia = repo.transakcje(uid, status="nowa") + [
        t for t in repo.transakcje(uid, status="alert") if not t.get("propozycje")]
    reszta = zastosuj_reguly(repo, uid, do_zrobienia)
    wynik = {"przypisane_regula": len(do_zrobienia) - len(reszta), "przypisane_ai": 0, "alerty": 0, "pozostalo": 0, "komunikat": ""}
    paczki = 0
    for typ, znak in (("wydatek", -1), ("wplyw", 1)):
        g_typu = [g for g in grupy if g["typ"] == typ]
        ops = [t for t in reszta if (t["kwota"] > 0) == (znak > 0)]
        for i in range(0, len(ops), PACZKA):
            paczka = ops[i:i + PACZKA]
            if paczki >= MAKS_PACZEK:
                wynik["pozostalo"] += len(paczka)
                continue
            paczki += 1
            try:
                if not g_typu:
                    raise ValueError("brak grup")
                odp = ai.klasyfikuj(paczka, g_typu)
            except AIKlopot as e:
                odp = {}
                wynik["komunikat"] = str(e)
            except ValueError:
                odp = {}
            for t in paczka:
                o = odp.get(t["id"])
                if o and o["g1"] and o["pewnosc"] >= PROG_AUTO:
                    _przypisz(repo, uid, t["id"], o["g1"], "ai")
                    wynik["przypisane_ai"] += 1
                else:
                    prop = [g for g in ((o or {}).get("g1"), (o or {}).get("g2")) if g]
                    repo.aktualizuj_transakcje(uid, t["id"], status="alert", propozycje=list(dict.fromkeys(prop))[:2])
                    wynik["alerty"] += 1
    return wynik


def wybierz_grupe(repo, uid, tid, gid):
    """Alicja wskazała grupę: przypisujemy i uczymy się. Po drugim takim samym wyborze reguła działa sama."""
    t = repo.transakcja(uid, tid)
    _przypisz(repo, uid, tid, gid, "reka")
    klucz = t.get("klucz", "")
    if not klucz:
        return 0
    r = next((x for x in repo.reguly(uid) if x["klucz"] == klucz), None)
    if r and r["grupa_id"] == gid:
        r["potwierdzenia"] = r.get("potwierdzenia", 0) + 1
    elif r and r.get("reczna"):
        return 0  # jej własnej reguły jednorazowy wybór nie zmienia
    else:
        r = {"klucz": klucz, "grupa_id": gid, "potwierdzenia": 1, "reczna": False}
    repo.zapisz_regule(uid, klucz, {k: v for k, v in r.items() if k != "id"})
    if _aktywna(r):
        otwarte = [x for x in repo.transakcje(uid, status="alert") if x.get("klucz") == klucz]
        for x in otwarte:
            _przypisz(repo, uid, x["id"], gid, "regula")
        return len(otwarte)
    return 0
