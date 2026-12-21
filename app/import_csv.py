"""Czytanie pliku CSV z operacjami bankowymi. Format docelowy: data;opis;kwota (wydatek ma minus)."""
import csv
import hashlib
import io
import re
import unicodedata
from datetime import datetime

FORMATY_DAT = ("%Y-%m-%d", "%d.%m.%Y", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d", "%Y.%m.%d", "%Y%m%d", "%d.%m.%y")


class BladImportu(ValueError):
    pass


def _bez_ogonkow(t: str) -> str:
    t = t.lower().replace("ł", "l")
    return "".join(c for c in unicodedata.normalize("NFKD", t) if not unicodedata.combining(c))


def parsuj_date(t: str):
    t = (t or "").strip().split(" ")[0].split("T")[0]
    for f in FORMATY_DAT:
        try:
            return datetime.strptime(t, f).strftime("%Y-%m-%d")
        except ValueError:
            pass
    return None


def parsuj_kwote(t: str):
    t = (t or "").strip().replace("\xa0", "").replace(" ", "").replace("−", "-").replace("–", "-")
    t = re.sub(r"(?i)(pln|zł|zl)", "", t)
    if not t or not re.fullmatch(r"[+-]?[\d.,]+", t):
        return None
    if "," in t and "." in t:
        dziesietny = "," if t.rfind(",") > t.rfind(".") else "."
        t = t.replace("." if dziesietny == "," else ",", "").replace(dziesietny, ".")
    elif "," in t:
        t = t.replace(",", ".")
    try:
        return round(float(t), 2)
    except ValueError:
        return None


def _separator(tekst: str) -> str:
    linia = next((l for l in tekst.splitlines() if l.strip()), "")
    return max(";\t,|", key=lambda s: linia.count(s)) if any(s in linia for s in ";\t,|") else ";"


NAZWY_DATA = ("data ksiegowania", "data operacji", "data transakcji", "data", "date")
NAZWY_KWOTA = ("kwota", "amount", "wartosc")
NAZWY_OPIS = ("opis", "tytul", "kontrahent", "odbiorca", "nadawca", "szczegoly", "tresc", "nazwa", "description", "memo")


def _kolumny_z_naglowka(naglowek):
    n = [_bez_ogonkow(x).strip() for x in naglowek]
    data = next((i for nazwa in NAZWY_DATA for i, x in enumerate(n) if x == nazwa), None)
    if data is None:
        data = next((i for i, x in enumerate(n) if "data" in x or "date" in x), None)
    kwota = next((i for nazwa in NAZWY_KWOTA for i, x in enumerate(n) if x == nazwa), None)
    if kwota is None:
        kwota = next((i for i, x in enumerate(n) if "kwota" in x or "amount" in x), None)
    opisy = [i for i, x in enumerate(n) if i not in (data, kwota) and any(s in x for s in NAZWY_OPIS)]
    if data is None or kwota is None or not opisy:
        raise BladImportu("Nie rozpoznaję kolumn. Potrzebne są: data, opis (tytuł) i kwota.")
    return data, kwota, opisy


def parsuj(tekst: str):
    """Zwraca (lista operacji, lista ostrzeżeń). Operacja: {data, opis, kwota}."""
    tekst = tekst.lstrip("\ufeff")
    if not tekst.strip():
        raise BladImportu("Plik jest pusty.")
    wiersze = [w for w in csv.reader(io.StringIO(tekst), delimiter=_separator(tekst)) if any(c.strip() for c in w)]
    pierwszy = wiersze[0]
    ma_naglowek = not any(parsuj_date(c) for c in pierwszy)
    if ma_naglowek:
        data_i, kwota_i, opis_i = _kolumny_z_naglowka(pierwszy)
        wiersze = wiersze[1:]
    else:
        data_i, kwota_i, opis_i = 0, len(pierwszy) - 1, list(range(1, len(pierwszy) - 1)) or [1]
    wynik, ostrzezenia, licznik = [], [], {}
    for nr, w in enumerate(wiersze, start=2 if ma_naglowek else 1):
        try:
            data, kwota = parsuj_date(w[data_i]), parsuj_kwote(w[kwota_i])
        except IndexError:
            data = kwota = None
        if not data or kwota is None or kwota == 0:
            if len(ostrzezenia) < 5:
                ostrzezenia.append(f"Pominięto wiersz {nr}: nie rozpoznaję daty albo kwoty.")
            continue
        opis = re.sub(r"\s+", " ", " | ".join(w[i].strip() for i in opis_i if i < len(w) and w[i].strip()))[:300]
        klucz = (data, kwota, _bez_ogonkow(opis))
        licznik[klucz] = licznik.get(klucz, 0) + 1
        wynik.append({"data": data, "opis": opis or "(bez opisu)", "kwota": kwota, "n": licznik[klucz]})
    if not wynik:
        raise BladImportu("Nie znalazłem żadnych operacji w tym pliku.")
    return wynik, ostrzezenia


def id_operacji(o: dict) -> str:
    surowy = f"{o['data']}|{o['kwota']:.2f}|{_bez_ogonkow(o['opis'])}|{o['n']}"
    return hashlib.sha1(surowy.encode()).hexdigest()[:24]
