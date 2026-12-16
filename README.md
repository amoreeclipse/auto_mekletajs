# Auto meklētājs

Latvijas Universitātes kursa *Datori un programmēšana* semestra darbs.
Lokāla Python programma automašīnu pārdošanas sludinājumu meklēšanai no SS.COM.

## Ātrā palaišana (Windows)

Nepieciešams Python 3.13 ar Tkinter. PowerShell projekta mapē:

```powershell
py -3.13 -m pip install -r requirements.txt
py -3.13 main.py
```

Pirmajā palaišanas reizē programma izveido `cars.csv`. Nākamajās reizēs
izmanto saglabāto datubāzi; to var atjaunot ar pogu **Atjaunot datubāzi**.
Meklēšanai izmanto filtrus, kārto ar kolonnas virsrakstu, atver kartīti ar
dubultklikšķi un oriģinālo sludinājumu ar kartītes pogu.

Precīzie benzīna/benzīna-gāzes, virsbūves un ātrumkārbas filtri var prasīt
papildu tīkla pieprasījumus. Šo pārbaudi var pārtraukt.

[Tehniskais apraksts un testu palaišana](BACKEND.md).
