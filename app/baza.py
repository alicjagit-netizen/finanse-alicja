"""Przechowywanie danych. Każda użytkowniczka ma własne poddokumenty: finanse_uzytkownicy/{uid}/..."""
import hashlib
import itertools

DOMYSLNE_GRUPY = [
    ("Obowiązkowe wydatki", "wydatek", True), ("Ubrania", "wydatek", False),
    ("Oszczędności", "wydatek", False), ("Giełda", "wydatek", False), ("Wspólne konto", "wydatek", False),
    ("Wyjścia", "wydatek", False), ("Uber", "wydatek", False),
    ("Jedzenie na mieście", "wydatek", False),
    ("Wypłata", "wplyw", False), ("Inne wpływy", "wplyw", False),
]


ODKLADANIE = {"Oszczędności", "Giełda", "Wspólne konto"}  # grupy liczone w zakładce „Odkładanie”


class PamiecRepo:
    """To samo co Firestore, ale w pamięci (testy)."""

    def __init__(self):
        self.d = {}
        self.limity = {}
        self._id = itertools.count(1)

    def _u(self, uid):
        return self.d.setdefault(uid, {"grupy": {}, "transakcje": {}, "reguly": {}})

    def grupy(self, uid):
        return sorted(({**v, "id": k} for k, v in self._u(uid)["grupy"].items()), key=lambda g: g["kolejnosc"])

    def zapisz_grupe(self, uid, gid, dane):
        gid = gid or f"g{next(self._id)}"
        self._u(uid)["grupy"][gid] = {**self._u(uid)["grupy"].get(gid, {}), **dane}
        return gid

    def usun_grupe(self, uid, gid):
        self._u(uid)["grupy"].pop(gid, None)
        for t in self._u(uid)["transakcje"].values():
            if t.get("grupa_id") == gid:
                t.update(grupa_id=None, status="alert", propozycje=[])

    def transakcje(self, uid, od=None, do=None, status=None):
        wynik = []
        for k, v in self._u(uid)["transakcje"].items():
            if od and v["data"] < od or do and v["data"] > do or status and v["status"] != status:
                continue
            wynik.append({**v, "id": k})
        return sorted(wynik, key=lambda t: (t["data"], t["id"]), reverse=True)

    def transakcja(self, uid, tid):
        v = self._u(uid)["transakcje"].get(tid)
        return {**v, "id": tid} if v else None

    def dodaj_transakcje(self, uid, tid, dane):
        if tid in self._u(uid)["transakcje"]:
            return False
        self._u(uid)["transakcje"][tid] = dict(dane)
        return True

    def aktualizuj_transakcje(self, uid, tid, **pola):
        self._u(uid)["transakcje"][tid].update(pola)

    def usun_transakcje(self, uid, tid):
        self._u(uid)["transakcje"].pop(tid, None)

    def reguly(self, uid):
        return [{**v, "id": k} for k, v in self._u(uid)["reguly"].items()]

    def zapisz_regule(self, uid, klucz, dane):
        rid = hashlib.sha1(klucz.encode()).hexdigest()[:20]
        self._u(uid)["reguly"][rid] = dict(dane)
        return rid

    def usun_regule(self, uid, rid):
        self._u(uid)["reguly"].pop(rid, None)

    def dostosowania(self, uid):
        return self._u(uid).get("dostosowania", {"wersje": [], "aktywna": None})

    def zapisz_dostosowania(self, uid, dane):
        self._u(uid)["dostosowania"] = dane

    def zuzyj_limit_ai(self, dzien, maks):
        if self.limity.get(dzien, 0) >= maks:
            return False
        self.limity[dzien] = self.limity.get(dzien, 0) + 1
        return True


class FirestoreRepo:
    def __init__(self):
        from google.cloud import firestore
        self.fs = firestore
        self.db = firestore.Client()

    def _u(self, uid):
        return self.db.collection("finanse_uzytkownicy").document(uid)

    def grupy(self, uid):
        g = [{**d.to_dict(), "id": d.id} for d in self._u(uid).collection("grupy").stream()]
        return sorted(g, key=lambda x: x.get("kolejnosc", 0))

    def zapisz_grupe(self, uid, gid, dane):
        ref = self._u(uid).collection("grupy").document(gid) if gid else self._u(uid).collection("grupy").document()
        ref.set(dane, merge=True)
        return ref.id

    def usun_grupe(self, uid, gid):
        for d in self._u(uid).collection("transakcje").where("grupa_id", "==", gid).stream():
            d.reference.update({"grupa_id": None, "status": "alert", "propozycje": []})
        self._u(uid).collection("grupy").document(gid).delete()

    def transakcje(self, uid, od=None, do=None, status=None):
        q = self._u(uid).collection("transakcje")
        if status:
            q = q.where("status", "==", status)
        else:
            if od:
                q = q.where("data", ">=", od)
            if do:
                q = q.where("data", "<=", do)
        wynik = [{**d.to_dict(), "id": d.id} for d in q.stream()]
        return sorted(wynik, key=lambda t: (t["data"], t["id"]), reverse=True)

    def transakcja(self, uid, tid):
        d = self._u(uid).collection("transakcje").document(tid).get()
        return {**d.to_dict(), "id": d.id} if d.exists else None

    def dodaj_transakcje(self, uid, tid, dane):
        from google.api_core.exceptions import AlreadyExists
        try:
            self._u(uid).collection("transakcje").document(tid).create(dane)
            return True
        except AlreadyExists:
            return False

    def aktualizuj_transakcje(self, uid, tid, **pola):
        self._u(uid).collection("transakcje").document(tid).update(pola)

    def usun_transakcje(self, uid, tid):
        self._u(uid).collection("transakcje").document(tid).delete()

    def reguly(self, uid):
        return [{**d.to_dict(), "id": d.id} for d in self._u(uid).collection("reguly").stream()]

    def zapisz_regule(self, uid, klucz, dane):
        rid = hashlib.sha1(klucz.encode()).hexdigest()[:20]
        self._u(uid).collection("reguly").document(rid).set(dane)
        return rid

    def usun_regule(self, uid, rid):
        self._u(uid).collection("reguly").document(rid).delete()

    def dostosowania(self, uid):
        d = self._u(uid).collection("ustawienia").document("dostosowania").get()
        return d.to_dict() if d.exists else {"wersje": [], "aktywna": None}

    def zapisz_dostosowania(self, uid, dane):
        self._u(uid).collection("ustawienia").document("dostosowania").set(dane)

    def zuzyj_limit_ai(self, dzien, maks):
        ref = self.db.collection("finanse_limity").document(dzien)

        @self.fs.transactional
        def _w(tr):
            n = (ref.get(transaction=tr).to_dict() or {}).get("n", 0)
            if n >= maks:
                return False
            tr.set(ref, {"n": n + 1})
            return True
        return _w(self.db.transaction())


def zapewnij_grupy(repo, uid):
    """Pierwsze użycie: wstawia grupy startowe (potem Alicja zmienia je jak chce).
    Konta sprzed zakładki „Odkładanie” dostają jednorazowo flagę i grupę Giełda."""
    g = repo.grupy(uid)
    if g:
        if any("odkladanie" not in x for x in g):
            for x in g:
                if "odkladanie" not in x:
                    repo.zapisz_grupe(uid, x["id"], {"odkladanie": x["nazwa"] in ODKLADANIE and x["typ"] == "wydatek"})
            if not any(x["nazwa"] == "Giełda" and x["typ"] == "wydatek" for x in g):
                repo.zapisz_grupe(uid, None, {"nazwa": "Giełda", "typ": "wydatek", "obowiazkowa": False, "budzet": None,
                                              "kolejnosc": len(g), "odkladanie": True})
            g = repo.grupy(uid)
        return g
    for i, (nazwa, typ, obow) in enumerate(DOMYSLNE_GRUPY):
        repo.zapisz_grupe(uid, None, {"nazwa": nazwa, "typ": typ, "obowiazkowa": obow, "budzet": None, "kolejnosc": i,
                                      "odkladanie": nazwa in ODKLADANIE and typ == "wydatek"})
    return repo.grupy(uid)
