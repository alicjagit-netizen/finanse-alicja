"""Liczenie stanu miesiąca: koło obowiązkowe/nieobowiązkowe, sumy grup, budżety."""
import re


def poprawny_miesiac(m: str) -> bool:
    return bool(re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", m or ""))


def _proc(czesc, calosc):
    return round(100 * czesc / calosc, 1) if calosc else 0.0


def stan(grupy, transakcje, miesiac):
    po_id = {g["id"]: g for g in grupy}
    sumy = {g["id"]: 0.0 for g in grupy}
    bez_grupy = 0.0
    alerty = 0
    for t in transakcje:
        if t.get("status") == "alert":
            alerty += 1
        gid = t.get("grupa_id")
        kwota = abs(t["kwota"])
        if gid in sumy and (t["kwota"] > 0) == (po_id[gid]["typ"] == "wplyw"):
            sumy[gid] += kwota
        elif t["kwota"] < 0:
            bez_grupy += kwota
    def wiersz(g):
        b = g.get("budzet")
        return {"id": g["id"], "nazwa": g["nazwa"], "obowiazkowa": bool(g.get("obowiazkowa")), "suma": round(sumy[g["id"]], 2),
                "budzet": b, "procent_budzetu": _proc(sumy[g["id"]], b) if b else None}
    wyd = [wiersz(g) for g in grupy if g["typ"] == "wydatek"]
    wpl = [wiersz(g) for g in grupy if g["typ"] == "wplyw"]
    obow = round(sum(g["suma"] for g in wyd if g["obowiazkowa"]), 2)
    nieobow = round(sum(g["suma"] for g in wyd if not g["obowiazkowa"]), 2)
    bez_grupy = round(bez_grupy, 2)
    razem_wyd = round(obow + nieobow + bez_grupy, 2)
    razem_wpl = round(sum(g["suma"] for g in wpl), 2)
    zaplanowane = round(sum(g["budzet"] or 0 for g in wyd), 2)
    kolo_ob = [("Obowiązkowe", obow), ("Nieobowiązkowe", nieobow), ("Do przypisania", bez_grupy)]
    kolo_gr = [(g["nazwa"], g["suma"]) for g in wyd if g["suma"] > 0] + ([("Do przypisania", bez_grupy)] if bez_grupy else [])
    return {
        "miesiac": miesiac, "alerty": alerty,
        "wydatki": {"razem": razem_wyd, "obowiazkowe": obow, "nieobowiazkowe": nieobow, "do_przypisania": bez_grupy, "grupy": wyd},
        "wplywy": {"razem": razem_wpl, "grupy": wpl},
        "bilans": round(razem_wpl - razem_wyd, 2),
        "zaplanowane": zaplanowane, "do_rozdysponowania": round(razem_wpl - zaplanowane, 2),
        "kolo_obowiazkowosc": [{"nazwa": n, "kwota": k, "procent": _proc(k, razem_wyd)} for n, k in kolo_ob if k > 0],
        "kolo_grupy": [{"nazwa": n, "kwota": k, "procent": _proc(k, razem_wyd)} for n, k in kolo_gr],
    }


def tydzien(grupy, transakcje, od, do):
    """Podział tego, co odłożono w tygodniu (grupy z flagą „odkładanie”), w procentach."""
    po_id = {g["id"]: g for g in grupy}
    sumy = {g["id"]: 0.0 for g in grupy if g["typ"] == "wydatek" and g.get("odkladanie")}
    wplywy = 0.0
    for t in transakcje:
        if t["kwota"] > 0:
            wplywy += t["kwota"]
        elif t.get("grupa_id") in sumy and po_id[t["grupa_id"]]["typ"] == "wydatek":
            sumy[t["grupa_id"]] += -t["kwota"]
    razem = round(sum(sumy.values()), 2)
    wplywy = round(wplywy, 2)
    return {
        "od": od, "do": do, "razem": razem, "wplywy": wplywy, "procent_wplywow": _proc(razem, wplywy),
        "grupy_odkladania": [g["nazwa"] for g in grupy if g["id"] in sumy],
        "kawalki": [{"nazwa": po_id[i]["nazwa"], "kwota": round(k, 2), "procent": _proc(k, razem)} for i, k in sumy.items() if k > 0],
    }
