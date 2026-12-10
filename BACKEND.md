# Kā palaist projektu un izmantot sludinājumu datus

## Pirmā palaišana Windows PowerShell

Pēc GitHub uzaicinājuma pieņemšanas klonē repozitoriju un izveido savu darba
zaru no aktuālā `main`. Ja repozitorijs jau ir datorā, izmanto esošo kopiju
un pirms darba pārliecinies, ka vietējais `main` ir atjaunināts.

```powershell
git clone https://github.com/amoreeclipse/auto_mekletajs.git
cd auto_mekletajs
git switch -c gui-search origin/main
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Komandas izpildi projekta mapē. Vajadzīgs Git un Python 3.13.

## Darbs Visual Studio Code

1. Atver Visual Studio Code (VS Code) un izvēlies **File → Open Folder**.
   Atver visu mapi `auto_mekletajs`.
2. Sadaļā **Extensions** uzstādi Microsoft paplašinājumu **Python**.
3. Nospied `Ctrl+Shift+P`, izvēlies **Python: Select Interpreter** un norādi
   projekta `.venv\Scripts\python.exe`. Ja `.venv` vēl nav, vispirms izpildi
   iepriekšējās sadaļas komandas.
4. Ar **Terminal → New Terminal** atver PowerShell termināli pašā VS Code.
   Tajā vari palaist testus un izveidot CSV, kā parādīts zemāk.

## Testi un pirmā CSV izveide

Vispirms pārbaudi, vai datu apstrāde darbojas. Testiem internets nav vajadzīgs.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Lai izveidotu `cars.csv`, vari sākt ar vienu sludinājumu lapu katram avotam.
Šai komandai vajag interneta pieslēgumu, un tā apmeklē vairākus SS.com avotus.

```powershell
.\.venv\Scripts\python.exe -X utf8 -c "from scrapper import update_database; update_database(max_pages=1)"
```

Vari arī atvērt `scrapper.py` un augšējā labajā stūrī nospiest
**Run Python File**. Šādi izmanto failā norādīto noklusējumu
`MAX_PAGES = 2` un apstrādā līdz divām lapām katram avotam.

Lai konkrētajā palaišanas reizē mainītu limitu, komandā nomaini, piemēram,
`max_pages=1` uz `max_pages=5`. Tas nozīmē līdz piecām lapām **katram**
avotam. Ja nākamās lapas nav, attiecīgā avota apstrāde beidzas agrāk.
Ja gribi mainīt tieši pogas **Run Python File** noklusējumu, skaitlis
`MAX_PAGES` atrodas `scrapper.py` sākumā. Komanda ar `max_pages` ir ērtāka
vienreizējai palaišanai, jo nav jārediģē fails.

Sākumā pietiek ar vienu lapu no katra avota, lai izmēģinātu meklēšanu un
saskarni. Pirms katras sludinājumu lapas pieprasījuma skripts nogaida
divas sekundes, un klāt nāk arī atbildes gaidīšanas laiks. Pie 40 avotiem
un piecām lapām katrā tikai pauzes vien aizņemtu apmēram septiņas minūtes.
Kad `cars.csv` ir izveidots, izmanto to atkārtoti, kamēr pietiek ar
esošajiem datiem. `cars.csv` un `cache.json` tiek izveidoti lokāli un ir
iekļauti `.gitignore`.

## Faili un to uzdevumi

| Fails | Uzdevums |
| --- | --- |
| `scrapper.py` | Nolasa SS.com sarakstus, apvieno dublikātus un saglabā `cars.csv`. |
| `details.py` | Pēc sludinājuma URL nolasa vienas kartītes datus, piemēram, degvielu un aprīkojumu. Rezultātu glabā `cache.json`. |
| `search.py` | Paredzēts CSV ielādei, meklēšanai un filtrēšanai. |
| `gui.py` | Paredzēts programmas logam, filtru ievadei un rezultātu attēlošanai. |
| `main.py` | Paredzēts kā programmas palaišanas fails, kas savieno saskarni ar meklēšanu. |
| `report.tex` | Paredzēts semestra darba aprakstam LaTeX formātā. |
| `requirements.txt` | Python bibliotēkas un pārbaudītās versijas. |
| `tests/test_backend.py` | Automātiskas pārbaudes datu atjaunošanai, dublikātiem un kešatmiņai bez tīkla pieprasījumiem. |

`scrapper.py` un `details.py` jau darbojas atsevišķi. `search.py`, `gui.py`,
`main.py` un `report.tex` vēl jāaizpilda. Kad `main.py` būs gatavs,
programmu varēs palaist ar `.\.venv\Scripts\python.exe main.py`.

## Kā dati nonāk līdz saskarnei

Meklēšana sākas ar vietējo `cars.csv`, no kura var atlasīt, piemēram, BMW
sludinājumus pēc gada un cenas. Saskarne parāda atrastos rezultātus. Kad
lietotājs atver vienu rezultātu vai filtram vajag precīzu degvielas veidu,
izmanto attiecīgās CSV rindas `url` un izsauc `details.get_details(url)`.
CSV lasīšanai izmanto UTF-8. Ar `csv.DictReader` lauku vērtības saņem
kā tekstu, tāpēc salīdzināšanai gads, cena un citi skaitļi jāpārveido
par skaitļiem. Tukšs skaitliskais lauks nozīmē, ka vērtība nav zināma.

## Backend datu līgums

`scrapper.update_database(max_pages=MAX_PAGES)` atgriež sludinājumu sarakstu un
saglabā to UTF-8 failā `cars.csv`. CSV lauku secība ir
`brand,model,year,engine,mileage,price,url,fuel,engine_volume`. Ja nav iegūts
neviens sludinājums, funkcija izmet `ValueError` un saglabā iepriekšējo CSV.
Tīkla kļūdas arī atstāj iepriekšējo CSV. Dublikātus apvieno pēc URL starp
lapām un avotiem. Precizējot dzinēju, vienlaikus aizstāj `fuel`, `engine`
un `engine_volume`. Pretrunīgu noteiktu vērtību gadījumā paliek pirmā.

`details.get_details(url, refresh=False)` ielādē viena sludinājuma kartīti.
Derīgu kešatmiņas ierakstu izmanto 24 stundas. `refresh=True` ielādē kartīti
no jauna. Nederīgs ieraksts tiek uzskatīts par iztrūkstošu.

CSV vērtība `petrol_or_gas` ir provizoriska. Tā rodas no tilpuma bez degvielas
veida marķējuma. Kartītes `fuel` var precizēt vērtību uz `petrol` vai
`petrol_gas`.

1. Vispirms atlasi ierakstus pēc pārējiem CSV filtriem.
2. Ja nav prasīta precīza atšķirība starp benzīnu un benzīnu/gāzi, kartītes
   degvielas pārbaudei nav jāielādē.
3. Ja prasīts `petrol` vai `petrol_gas`, paturi provizoriskos kandidātus
   `petrol_or_gas` un precizē tikai tiem, izsaucot `get_details(url)`.
   Izmanto kešatmiņu un veic pārbaudi pēc vajadzības, piemēram, līdz
   rezultātu lapas aizpildīšanai. Pārbaudi katru URL vienreiz atlases laikā.
4. Par precīzu atbilstību uzskati kartītē apstiprinātu vērtību. Ja kartīte
   nav pieejama vai atgriež `unknown`, kandidāts paliek neapstiprināts.

Pārbaudītā vide ir Python 3.13.14. Bibliotēku versijas ir fiksētas failā
`requirements.txt`. Bezsaistes pārbaudes palaiž ar
`python -m unittest discover -s tests -v`.
