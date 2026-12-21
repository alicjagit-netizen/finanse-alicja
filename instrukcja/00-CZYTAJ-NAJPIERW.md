# Finanse Alicji: instrukcja (przeczytaj raz, potem już tylko rozmawiasz)

Masz własną aplikację do budżetu. Działa na telefonie, a Ty zmieniasz w niej wszystko **zwykłymi zdaniami**,
pisząc do swojego Claude'a. Nie musisz niczego programować ani klikać w ustawienia techniczne.

## Co dostałaś
- **Aplikację** pod adresem https://finanse-alicja.web.app (na telefonie: „Dodaj do ekranu głównego”, wtedy otwiera się jak zwykła aplikacja).
- **Swoje konto**: e-mail i hasło dostaniesz od osoby, która Ci to postawiła (osobną wiadomością, nie w tej paczce).
- **Claude'a jako swojego programistę**: prosisz, a on zmienia aplikację albo Twoje ustawienia.

## Pierwszy raz: trzy kroki
1. Rozpakuj ten plik ZIP.
2. Otwórz Claude'a i wklej mu **całą zawartość pliku `01-PROMPT-STARTOWY.txt`**.
3. Rób to, o co Cię poprosi (zainstaluje potrzebne rzeczy, poprowadzi Cię przez logowanie). To trwa kilka minut i robisz to tylko raz.

## Codziennie
- **Wgrywanie danych z banku:** dajesz Claude'owi plik z banku (CSV, Excel, PDF, nawet zrzut ekranu) i mówisz „wgraj to do budżetu”.
  Claude pokaże podsumowanie i zapyta, czy wgrywać. Aplikacja sama przypisze, co jest pewne, a resztę zostawi Ci w **Alertach**.
- **Alerty:** przy każdej niepewnej operacji masz dwa przyciski z najbardziej prawdopodobnymi grupami (albo wybierasz inną).
  Jeśli dwa razy wybierzesz to samo dla tego samego sklepu, aplikacja to zapamięta.
- **Ustawienia:** „ustaw na Wyjścia budżet 400 zł”, „dodaj grupę Zdrowie”, „zrób z Uber wydatek obowiązkowy”. Działa od razu.
- **Zmiany wyglądu i nowe funkcje:** „zrób wykres większy”, „dodaj ekran z celami oszczędnościowymi”. Claude to zrobi i wprowadzi na stronę,
  a Ty odświeżysz aplikację na telefonie.

Więcej gotowych zdań do wklejania: plik `02-JAK-ROZMAWIAC.md`. Gdy coś nie działa: `04-GDY-COS-NIE-DZIALA.md`.

## Zasady bezpieczeństwa (ważne)
- Dane z banku nie trafiają do żadnych publicznych miejsc. Są tylko w Twojej aplikacji, po zalogowaniu.
- Nigdy nikomu nie podawaj hasła do aplikacji. Claude też go nie potrzebuje: wpisujesz je sama, w terminalu, raz.
- Kod aplikacji jest publiczny (to normalne), ale zawiera tylko program, nigdy Twoje dane.
