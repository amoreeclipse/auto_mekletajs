# Auto meklētājs — tehniskais apraksts

## Palaišana

Windows PowerShell projekta mapē (Python 3.13 ar Tkinter):

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

Pirmajā palaišanas reizē, ja `cars.csv` nav pieejams, sākas tā izveide.
Pēc tam tiek izmantoti lokālie dati. Poga **Atjaunot datubāzi** no jauna
nolasa sludinājumus; lapu skaitu katram avotam var izvēlēties (1–20).
Noklusējums ir 2. Atjaunošana notiek atsevišķā pavedienā, un to var
pārtraukt. Pārtraukuma vai tīkla kļūdas gadījumā vecais CSV netiek aizstāts.

## Moduļi

| Fails | Uzdevums |
| --- | --- |
| `main.py` | Programmas palaišana un Tk loga izveide. |
| `gui.py` | Filtri, attēlu priekšskatījumi, rezultātu lapas, kartītes un fona darbi. |
| `search.py` | CSV ielāde, filtrēšana, kārtošana un precīzo filtru pārbaude. |
| `scrapper.py` | SS.COM sarakstu nolasīšana, normalizēšana, dublikātu apvienošana, atomāra CSV saglabāšana. |
| `details.py` | Viena sludinājuma detalizēta informācija un JSON kešatmiņa. |
| `tests/` | Pārbaudes ar lokāliem testa datiem un imitētām tīkla atbildēm. |

## Datu līgums

`update_database(max_pages=MAX_PAGES, progress=None, cancel=None)` atgriež
sludinājumu sarakstu un atomāri saglabā UTF-8 `cars.csv`. CSV lauki:
`brand,model,year,engine,mileage,price,url,fuel,engine_volume,image_url`.
Gads un nobraukums ir veseli skaitļi, cena var saturēt centus, tilpums ir
skaitlis litros. Tukšs skaitlis nozīmē nezināmu vērtību. Vecāki CSV faili
bez `image_url` ir lasāmi; priekšskatījumi parādīsies pēc atjaunošanas.

`details.get_details(url, refresh=False)` atgriež kartītes vārdnīcu.
Kešatmiņas derīguma laiks ir 24 stundas; `refresh=True` atkārto pieprasījumu.
Jaunus kartīšu datus iegūst tikai pēc vajadzības. Sarakstā nobraukums paliek
no CSV, kartītē parādās precīzā vērtība, ja tā pieejama.

## Filtri un ierobežojumi

- Sarakstā var atlasīt degvielu, marku, vairākus modeļus, cenu, gadu,
  nobraukumu un dzinēja tilpumu. Rezultātus kārto ar klikšķi uz kolonnas.
- `petrol_or_gas` ir provizorisks veids: sarakstā SS.COM neatšķir benzīnu
  no benzīna/gāzes. Precīzu veidu, kārbu un virsbūvi pārbauda kartītē tikai
  pēc sākotnējiem CSV filtriem. Pirms tīkla pieprasījumiem lietotāju brīdina.
- Pārbaudes laikā nezināma vērtība netiek uzskatīta par apstiprinātu
  atbilstību. Ja lietotājs pārtrauc pārbaudi, tiek rādīti daļēji rezultāti.
- Sludinājumu pieejamību un precizitāti nosaka datu avots. Dati nav
  reāllaika plūsma: saraksts ir pēdējās veiksmīgās atjaunošanas momentuzņēmums.
  Kartīti var atjaunot atsevišķi. Tajā attēls tiek meklēts sludinājuma galerijā, bet, ja tas nav pieejams, izmanto saraksta priekšskatījumu.
- SS.COM sludinājumiem bez strukturēta aprīkojuma vai foto parādās tikai
  pieejamie dati. Zināmās uzlādes ierīču markas un modeļus filtrē arī ielādējot vecu CSV. VIN un tālruņu aizsardzība netiek apieta.
- Starp sarakstu un precizēšanas pieprasījumiem ievēro pauzi, katram ir
  15 sekunžu taimauts. Attēlus ielādē tikai redzamās rezultātu lapas 30 rindām.

## Pārbaudes bez interneta

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Pārbaudes ietver CSV formātu (arī veco shēmu), cenu, degvielu, dublikātus,
kešatmiņu, filtrus, kārtošanu, priekšskatījuma URL un neveiksmīgas vai
pārtrauktas atjaunošanas gadījumus. Pēc automātiskajiem testiem nepieciešams
palaist grafisko saskarni uz datora ar internetu un pārbaudīt dzīvos datus.
