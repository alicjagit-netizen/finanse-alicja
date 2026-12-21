"""Szablon aplikacji: FastAPI + Firestore + statyczny front.

Skopiuj ten katalog do apps/<nazwa-aplikacji>/ i zmień APP.
Kolekcje w Firestore ZAWSZE zaczynaj od prefiksu aplikacji (APP + "_"),
bo wszystkie aplikacje dzielą jedną bazę.
"""
import os
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from google.cloud import firestore

APP = "test_notatki"
app = FastAPI(title=APP)
_db = None


def db() -> firestore.Client:
    global _db
    if _db is None:  # klient powstaje dopiero przy pierwszym użyciu
        _db = firestore.Client()
    return _db


@app.get("/api/zdrowie")
def zdrowie():
    return {"ok": True, "app": APP}


@app.get("/api/notatki")
def lista():
    docs = db().collection(f"{APP}_notatki").order_by("kiedy").stream()
    return [{"id": d.id, **d.to_dict()} for d in docs]


@app.post("/api/notatki")
def dodaj(tresc: str):
    tresc = tresc.strip()[:2000]
    ref = db().collection(f"{APP}_notatki").document()
    ref.set({"tresc": tresc, "kiedy": firestore.SERVER_TIMESTAMP})
    return {"id": ref.id}


app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/")
def index():
    return FileResponse("static/index.html")
