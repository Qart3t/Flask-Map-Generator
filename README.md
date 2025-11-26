Analiza zasięgu sieci światłowodowej – aplikacja Flask

Aplikacja webowa w Pythonie służąca do analizy możliwości podłączenia budynków do sieci światłowodowej na podstawie:
• przebiegu magistrali światłowodowej (linie z pliku CSV),
• położenia budynków (współrzędne z pliku CSV, z gov.pl),
• zadanego przez użytkownika promienia zasięgu (w metrach).

Wynikiem analizy jest:
• interaktywna mapa w formacie HTML z zaznaczonymi liniami i budynkami,
• plik CSV z wylistowanymi budynkami możliwymi do podłączenia.

Główne funkcjonalności
• Wczytywanie danych wejściowych z plików CSV:
   o plik z magistralą światłowodową (linie w formacie WKT),
   o plik z budynkami (współrzędne geograficzne).
• Interaktywny interfejs webowy oparty na Flask + Bootstrap:
   o formularz do wgrywania plików,
   o ustawienie promienia zasięgu (w metrach),
   o nadawanie nazw plikom wynikowym (CSV i mapa HTML),
   o walidacja danych wejściowych po stronie przeglądarki (HTML5 + JS).
• Asynchroniczne przetwarzanie w tle:
   o zadanie uruchamiane w osobnym wątku (moduł threading),
   o możliwość śledzenia postępu,
   o możliwość zatrzymania analizy w trakcie działania.
• Wizualizacja na mapie przy użyciu folium:
   o rysowanie linii magistrali światłowodowej,
   o buforowanie linii (obszar zasięgu),
   o grupowanie znaczników budynków przy pomocy MarkerCluster (klastry na mapie),
   o kolorowe oznaczenie budynków:
	zielony – budynek w zasięgu podłączenia (w buforze),
	czerwony – budynek na pograniczu (w rozszerzonym buforze),
	pomarańczowy – budynek poza zasięgiem analizy.
• Eksport wyników:
   o HTML – interaktywna mapa,
   o CSV – lista budynków możliwych do podłączenia (w buforze).

Stos technologiczny
• Backend:
   o Python
   o Flask
   o threading (przetwarzanie w tle)
   o pandas
   o shapely
   o folium (+ folium.plugins.MarkerCluster)
• Frontend:
   o HTML5, CSS3
   o Bootstrap 5
   o jQuery
   o AJAX (asynchroniczna komunikacja z backendem)
