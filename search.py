def filtre_autos(auto_saraksts, filtri):
    """Pieliek filtrus auto saraksts"""
    rezultats = []

    for auto in auto_saraksts:
       
        if filtri["marka"]:
            if not auto["brand"].lower() or filtri["marka"] not in auto["brand"].lower():
                continue
        if filtri["modelis"]:
            if not auto["model"].lower() or filtri["modelis"] not in auto["model"].lower():
                continue
        if filtri["dzinejs"]:
            if not auto["engine"].lower() or filtri["dzinejs"] not in auto["engine"].lower():
                continue
        if filtri["cena_min"] is not None:
            if auto["price"] is None or auto["price"] < filtri["cena_min"]:
                continue
        if filtri["cena_max"] is not None:
            if auto["price"] is None or auto["price"] > filtri["cena_max"]:
                continue
        if filtri["gads_min"] is not None:
            if auto["year"] is None or auto["year"] < filtri["gads_min"]:
                continue
        if filtri["gads_max"] is not None:
            if auto["year"] is None or auto["year"] > filtri["gads_max"]:
                continue
        if filtri["nobraukums_max"] is not None:
            if auto["mileage"] is None or auto["mileage"] > filtri["nobraukums_max"]:
                continue

        rezultats.append(auto)

    return rezultats