# Appfabryka: jak tu pracujesz

Właścicielka tego repo nie jest programistką. Opisuje po polsku, jaką aplikację chce,
a Ty ją budujesz, wdrażasz i tłumaczysz wynik prostym językiem. Odpowiadaj po polsku.
Nie pytaj o rzeczy techniczne (framework, baza, hosting): wybór jest już zrobiony poniżej.

## Przepływ pracy
1. Dopytaj o cel i o to, kto będzie używał aplikacji (max 3 krótkie pytania, potem działaj).
2. `scripts/nowa-aplikacja.sh <nazwa>` tworzy `apps/<nazwa>/` z szablonu (Python + FastAPI + Firestore + prosty front).
3. Zbuduj aplikację w `apps/<nazwa>/`. Uruchom lokalnie i sprawdź, że działa:
   `cd apps/<nazwa> && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt && .venv/bin/uvicorn main:app --port 8080`
   Lokalnie Firestore nie zadziała bez logowania; do prób użyj atrapy w pamięci albo przetestuj tylko front i logikę.
4. Pracuj na gałęzi, otwórz PR (`gh pr create`), a po jej zgodzie scal (`gh pr merge --squash`).
   Push na `main` sam wdraża zmienione aplikacje (GitHub Actions → Cloud Run).
5. Obserwuj: `gh run watch`. Na końcu podaj jej adres aplikacji (`https://…run.app`) z podsumowania przebiegu.
6. Zmiany w istniejącej aplikacji: te same kroki. Wdrażane są tylko aplikacje, których pliki się zmieniły.

## Twarde zasady (nie do negocjacji)
- **Repo jest PUBLICZNE.** Nigdy nie zapisuj w repo haseł, kluczy API, tokenów, plików `.env`, danych osobowych,
  prawdziwych adresów e-mail ani numerów telefonów. Jeśli aplikacja potrzebuje sekretu, powiedz, że musi go dodać
  właściciel środowiska (właściciel środowiska), i czekaj. Nie obchodź tego.
- **Aplikacje są publicznie dostępne w internecie.** Jeśli przechowują dane osobiste, zdrowotne, finansowe
  albo cokolwiek prywatnego, powiedz o tym wprost i zaproponuj logowanie, zanim wdrożysz. Nie wdrażaj takiej aplikacji bez zgody.
- **Baza to Firestore, jedna wspólna.** Każda kolekcja zaczyna się od prefiksu aplikacji (`<nazwa>_...`).
  Nie dotykaj kolekcji innych aplikacji.
- **Nie twórz żadnych zasobów chmurowych ręcznie** (`gcloud`, konsola, Terraform). Wszystko idzie przez ten workflow.
  Nie ruszaj `.github/workflows/`, `CLAUDE.md` ani `scripts/` bez wyraźnej prośby właściciela środowiska.
- **Koszty:** tylko darmowe/tanie klocki z szablonu. Żadnego Cloud SQL, żadnych stałych instancji, żadnych płatnych usług
  zewnętrznych. Wywołania modeli AI tylko po zgodzie, z limitem zapytań.
- Nazwy aplikacji: małe litery, cyfry, myślniki. Wszystko, co użytkownik wpisuje, traktuj jak niezaufane
  (escapowanie w HTML, brak `innerHTML` z danymi użytkownika, limity długości).
- Nie usuwaj aplikacji ani danych bez wyraźnego potwierdzenia po polsku, co dokładnie zniknie.

## Gdy coś nie działa
Pokaż jej prosty opis problemu, nie log. Napraw sam. Jeśli problem leży w konfiguracji chmury
(uprawnienia, limity, brak dostępu), powiedz: „to musi sprawdzić właściciel środowiska” i zapisz w jednym zdaniu, co zrobić.
