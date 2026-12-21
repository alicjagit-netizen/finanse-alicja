#!/usr/bin/env python3
"""Narzędzie dla Claude'a Alicji: ustawianie grup, budżetów i import danych w jej aplikacji.
Nie wymaga instalacji niczego (tylko Python 3). Logowanie jest zapamiętane w pliku .finanse-logowanie.json
(plik jest w .gitignore, nigdy nie trafia do repozytorium)."""
import getpass
import json
import os
import sys
import subprocess
import tempfile
import urllib.parse

KATALOG = os.path.dirname(os.path.abspath(__file__))
PLIK = os.path.join(KATALOG, "..", ".finanse-logowanie.json")
ADRES = open(os.path.join(KATALOG, "adres-aplikacji.txt")).read().strip()


def http(url, dane=None, metoda=None, naglowki=None, form=False):
    """Zapytania idą przez curl: używa certyfikatów systemu (Python na Macu często ich nie ma)."""
    cialo = None if dane is None else (urllib.parse.urlencode(dane) if form else json.dumps(dane))
    h = {"Content-Type": "application/x-www-form-urlencoded" if form else "application/json", **(naglowki or {})}
    konfig = f'url = "{url}"\nrequest = "{metoda or ("POST" if cialo is not None else "GET")}"\nsilent\nshow-error\nmax-time = 300\n'
    konfig += "".join(f'header = "{k}: {v}"\n' for k, v in h.items())
    konfig += 'write-out = "\\n%{http_code}"\n'
    plik = None
    if cialo is not None:
        plik = tempfile.NamedTemporaryFile("w", delete=False, suffix=".json", encoding="utf-8")
        plik.write(cialo); plik.close()
        konfig += f'data-binary = "@{plik.name.replace(chr(92), "/")}"\n'
    try:
        o = subprocess.run(["curl", "--config", "-"], input=konfig, capture_output=True, text=True, encoding="utf-8")
    except FileNotFoundError:
        raise SystemExit("Brakuje programu curl (jest na Macu i w Windows 10/11).")
    finally:
        if plik:
            os.remove(plik.name)
    if o.returncode != 0:
        raise SystemExit("Brak połączenia z aplikacją: " + (o.stderr.strip() or "sprawdź internet"))
    tresc, _, kod = o.stdout.rpartition("\n")
    try:
        odp = json.loads(tresc or "{}")
    except ValueError:
        odp = {}
    if not kod.startswith("2"):
        raise SystemExit(f"Błąd {kod}: {odp.get('detail') if isinstance(odp.get('detail'), str) else odp.get('error', {}).get('message') or 'coś poszło nie tak'}")
    return odp


def klucz_api():
    return http(ADRES + "/api/konfiguracja")["apiKey"]


def zaloguj():
    email = input("E-mail do aplikacji: ").strip()
    haslo = getpass.getpass("Hasło (nie będzie widoczne): ")
    d = http(f"https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key={klucz_api()}",
             {"email": email, "password": haslo, "returnSecureToken": True})
    with open(PLIK, "w") as f:
        json.dump({"refresh": d["refreshToken"]}, f)
    os.chmod(PLIK, 0o600)
    print("Zalogowano. Możesz teraz prosić o ustawienia i import.")


def token():
    if not os.path.exists(PLIK):
        raise SystemExit("Najpierw trzeba się zalogować: python3 scripts/finanse.py zaloguj")
    s = json.load(open(PLIK))
    d = http(f"https://securetoken.googleapis.com/v1/token?key={klucz_api()}",
             {"grant_type": "refresh_token", "refresh_token": s["refresh"]}, form=True)
    s["refresh"] = d["refresh_token"]
    json.dump(s, open(PLIK, "w"))
    return d["id_token"]


def api(sciezka, dane=None, metoda=None):
    return http(ADRES + sciezka, dane, metoda, {"Authorization": "Bearer " + token()})


def grupa(nazwa, typ=None):
    zgodne = [g for g in api("/api/grupy") if g["nazwa"].lower() == nazwa.strip().lower() and (typ is None or g["typ"] == typ)]
    if not zgodne:
        raise SystemExit(f"Nie ma grupy „{nazwa}”. Dostępne: " + ", ".join(g["nazwa"] for g in api("/api/grupy")))
    if len(zgodne) > 1:
        raise SystemExit(f"Jest kilka grup „{nazwa}” (wydatek i wpływ). Dopisz na końcu: wydatek albo wplyw.")
    return zgodne[0]


def zl(x):
    return f"{x:,.2f} zł".replace(",", " ").replace(".", ",")


def main(a):
    if not a or a[0] in ("-h", "--help", "pomoc"):
        print(__doc__ + """
Polecenia:
  zaloguj
  stan [RRRR-MM]                      podsumowanie miesiąca
  grupy                               lista grup z budżetami
  budzet "Grupa" 500                  ustaw budżet (plan) grupy; "brak" usuwa budżet
  dodaj-grupe "Nazwa" wydatek|wplyw [obowiazkowa]
  zmien-nazwe "Stara" "Nowa"
  obowiazkowa "Grupa" tak|nie
  odkladanie "Grupa" tak|nie          czy grupa liczy się do zakładki Odkładanie (tygodniowy wykres)
  tydzien [RRRR-MM-DD]                podział odkładania w tygodniu (oszczędności, giełda, wspólne konto)
  usun-grupe "Grupa"                  jej operacje wrócą do alertów
  importuj plik.csv                   wgraj operacje z banku (data;opis;kwota)
  operacje [RRRR-MM]                  lista operacji z numerami (do przenoszenia między grupami)
  alerty                              co czeka na decyzję
  przypisz ID "Grupa"                 przypisz albo PRZENIEŚ operację do grupy (ID z listy)
  regula "Sprzedawca" "Grupa"         zawsze przypisuj tego sprzedawcę do grupy
  reguly | usun-regule ID
  przetworz                           poproś agenta AI o podpowiedzi""")
        return
    c, r = a[0], a[1:]
    if c == "zaloguj":
        zaloguj()
    elif c == "stan":
        s = api("/api/stan?miesiac=" + r[0] if r else "/api/stan")
        print(f"{s['miesiac']}: wpływy {zl(s['wplywy']['razem'])}, wydatki {zl(s['wydatki']['razem'])} "
              f"(obowiązkowe {zl(s['wydatki']['obowiazkowe'])}, reszta {zl(s['wydatki']['nieobowiazkowe'])}), zostaje {zl(s['bilans'])}. Alertów: {s['alerty']}")
        for g in s["wydatki"]["grupy"] + s["wplywy"]["grupy"]:
            print(f"  {g['nazwa']}: {zl(g['suma'])}" + (f" z {zl(g['budzet'])}" if g["budzet"] else ""))
    elif c == "grupy":
        for g in api("/api/grupy"):
            print(f"{g['typ']:8} {g['nazwa']}" + (" [obowiązkowa]" if g.get("obowiazkowa") else "") + (f" budżet {zl(g['budzet'])}" if g.get("budzet") else ""))
    elif c == "budzet":
        g = grupa(r[0], r[2] if len(r) > 2 else None)
        brak = r[1].lower() == "brak"
        api("/api/grupy/" + g["id"], {"bez_budzetu": True} if brak else {"budzet": float(r[1].replace(",", "."))}, "PUT")
        print("Gotowe.")
    elif c == "dodaj-grupe":
        api("/api/grupy", {"nazwa": r[0], "typ": r[1], "obowiazkowa": "obowiazkowa" in r[2:]}); print("Dodano.")
    elif c == "zmien-nazwe":
        api("/api/grupy/" + grupa(r[0])["id"], {"nazwa": r[1]}, "PUT"); print("Gotowe.")
    elif c == "obowiazkowa":
        api("/api/grupy/" + grupa(r[0], "wydatek")["id"], {"obowiazkowa": r[1].lower() in ("tak", "t", "1")}, "PUT"); print("Gotowe.")
    elif c == "odkladanie":
        api("/api/grupy/" + grupa(r[0], "wydatek")["id"], {"odkladanie": r[1].lower() in ("tak", "t", "1")}, "PUT"); print("Gotowe.")
    elif c == "tydzien":
        w = api("/api/tydzien?data=" + r[0] if r else "/api/tydzien")
        print(f"Tydzień {w['od']} – {w['do']}: odłożono {zl(w['razem'])} ({w['procent_wplywow']}% wpływów {zl(w['wplywy'])}).")
        for k in w["kawalki"]:
            print(f"  {k['nazwa']}: {zl(k['kwota'])} ({k['procent']}%)")
    elif c == "usun-grupe":
        api("/api/grupy/" + grupa(r[0])["id"], None, "DELETE"); print("Usunięto.")
    elif c == "importuj":
        w = api("/api/import", {"tekst": open(r[0], encoding="utf-8-sig").read()})
        print(f"Nowych: {w['nowe']}, już były: {w['juz_byly']}. Przypisane same: {w['przypisane_regula'] + w['przypisane_ai']}, do decyzji Alicji: {w['alerty']}."
              + (f" Zostało do przetworzenia: {w['pozostalo']} (uruchom przetworz)." if w["pozostalo"] else "") + (" " + w["komunikat"] if w["komunikat"] else "") + " " + " ".join(w["ostrzezenia"]))
    elif c == "alerty":
        for x in api("/api/alerty"):
            print(f"{x['id']}  {x['data']}  {zl(x['kwota'])}  {x['opis']}  → propozycje: " + (", ".join(p['nazwa'] for p in x["propozycje"]) or "brak"))
    elif c == "operacje":
        for x in api("/api/transakcje?miesiac=" + r[0] if r else "/api/transakcje"):
            print(f"{x['id']}  {x['data']}  {zl(x['kwota'])}  {x['opis']}  [{x['grupa'] or 'do przypisania'}]")
    elif c == "przypisz":
        api(f"/api/transakcje/{r[0]}/grupa", {"grupa_id": grupa(r[1])["id"]}); print("Gotowe.")
    elif c == "regula":
        w = api("/api/reguly", {"fraza": r[0], "grupa_id": grupa(r[1], "wydatek")["id"]}); print(f"Dodano. Od razu rozstrzygnięte alerty: {w['rozwiazane']}.")
    elif c == "reguly":
        for x in api("/api/reguly"):
            print(f"{x['id']}  {x['fraza']} → {x['grupa']}" + ("" if x["aktywna"] else " (jeszcze się uczy)"))
    elif c == "usun-regule":
        api("/api/reguly/" + r[0], None, "DELETE"); print("Usunięto.")
    elif c == "przetworz":
        w = api("/api/przetworz", {}); print(w)
    else:
        raise SystemExit("Nie znam polecenia. Uruchom: python3 scripts/finanse.py pomoc")


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except IndexError:
        raise SystemExit("Brakuje argumentu. Uruchom: python3 scripts/finanse.py pomoc")
