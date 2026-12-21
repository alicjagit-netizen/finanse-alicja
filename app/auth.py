"""Logowanie: weryfikacja tokenu Firebase (e-mail + hasło). Konta zakłada właściciel środowiska."""
import os
from fastapi import Header, HTTPException
from google.auth.transport import requests as g_requests
from google.oauth2 import id_token

_req = g_requests.Request()


def wymagaj_zalogowanego(authorization: str = Header(default="")) -> dict:
    if not authorization.startswith("Bearer "):
        raise HTTPException(401, "Zaloguj się")
    try:
        dane = id_token.verify_firebase_token(
            authorization[7:], _req, audience=os.environ.get("GOOGLE_CLOUD_PROJECT", "")
        )
    except Exception:
        raise HTTPException(401, "Sesja wygasła, zaloguj się ponownie")
    if not dane or not dane.get("user_id"):
        raise HTTPException(401, "Zaloguj się")
    return {"uid": dane["user_id"], "email": dane.get("email", "")}
