"""director: the Director's key over HTTP (ADR 0023). The gateway answers whoever presents it, and them alone: the console's browser
presents it in a cookie, set here when the key is given, which the console relays with every request it makes to the gateway.

GET  /director         {director}: whether the request presents the key (the console asks before it draws a page)
POST /director {key}   the key given (the link `debussy start` prints, or typed on the console's /login): right, its cookie is set
                       (204); wrong, 401

`opens` is the door `app.py` puts before every route: /health and these two answer anyone, the others whoever presents the key.
It makes it harder for a session to speak to the gateway as the Director, never impossible: the key is a file of the Director's
user, which a session runs as (ADR 0018 D3 holds: no boundary)."""

from __future__ import annotations

import hashlib
import hmac

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel

OPEN = ("/health", "/director")  # what answers without the key: whether the gateway is up, and where the key is given
AGE = 400 * 24 * 3600  # the most a browser keeps a cookie: the Director gives the key once per browser
UNAUTHENTICATED = "la passerelle ne répond qu'au Directeur, qui présente sa clé"
WRONG_KEY = "cette clé n'est pas celle du Directeur"


class Director(BaseModel):
    director: bool


class Key(BaseModel):
    key: str = ""


def cookie(key: str) -> str:
    """The cookie's name, drawn from the key: two instances on one machine keep theirs apart (a browser does not tell ports apart)."""
    return "debussy-" + hashlib.sha256(key.encode()).hexdigest()[:12]


def same(given: str, key: str) -> bool:
    return hmac.compare_digest(given.encode(), key.encode())


def presents(request: Request, key: str | None) -> bool:
    """Whether the request carries the key in its cookie. No key asked (`None`: the tests that speak to the gateway), everyone does."""
    return key is None or same(request.cookies.get(cookie(key), ""), key)


def opens(request: Request, key: str | None) -> bool:
    return request.url.path in OPEN or presents(request, key)


def refused(code: str, why: str) -> JSONResponse:
    return JSONResponse({"detail": f"{code}: {why}", "code": code}, status_code=401)


def router(key: str | None) -> APIRouter:
    r = APIRouter(tags=["director"])

    @r.get("/director", response_model=Director)
    def director(request: Request) -> Director:
        return Director(director=presents(request, key))

    @r.post("/director", status_code=204, response_class=Response, responses={401: {}})
    def present(body: Key) -> Response:
        if key is not None and not same(body.key, key):
            return refused("WRONG_KEY", WRONG_KEY)
        done = Response(status_code=204)
        if key is not None:
            done.set_cookie(cookie(key), key, max_age=AGE, httponly=True, samesite="lax")
        return done

    return r
