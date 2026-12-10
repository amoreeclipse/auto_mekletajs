# Backend datu līgums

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
