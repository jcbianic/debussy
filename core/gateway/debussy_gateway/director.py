"""director: the Director's credentials over HTTP (ADR 0023, `kernel.director`). The gateway answers the Director alone: the console's
browser presents a session of a day, a cookie set here when the door is opened, which carries its end signed with the key (so the
gateway, not the browser, holds when it ends), and which the console relays with every request it makes to the gateway.

GET  /director         {director, asks}: whether the request presents a session (the console asks before it draws a page), and what
                       opens the door: the Director's login once it is set, else the key
POST /director {name, password} | {key}
                       the door opened: by the login once it is set (typed on the console's /login), else by the key (the link
                       `debussy start` prints): a session's cookie is set (204); wrong, 401, after a pause (`PAUSE`)

`opens` is the door `app.py` puts before every route: /health and these two answer anyone, the others whoever presents a session.
It makes it harder for a session to speak to the gateway as the Director, never impossible: the key is a file of the Director's
user, which a session runs as (ADR 0018 D3 holds: no boundary)."""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import time
from typing import Literal

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from debussy.kernel.director import Credentials

OPEN = ("/health", "/director")  # what answers without the key: whether the gateway is up, and where the key is given
AGE = 24 * 3600  # a session lasts a day: then the Director opens the door again
PAUSE = 1.0  # after a wrong try, so that passwords are not tried by the thousand
UNAUTHENTICATED = "la passerelle ne répond qu'au Directeur"
WRONG_KEY = "cette clé n'est pas celle du Directeur"
WRONG_LOGIN = "identifiant ou mot de passe incorrect"


class Director(BaseModel):
    director: bool
    asks: Literal["key", "login"]


class Opening(BaseModel):
    """What opens the door: the login's name and password once it is set, else the key."""

    name: str = ""
    password: str = ""
    key: str = ""


def cookie(key: str) -> str:
    """The cookie's name, drawn from the key: two instances on one machine keep theirs apart (a browser does not tell ports apart)."""
    return "debussy-" + hashlib.sha256(key.encode()).hexdigest()[:12]


def same(given: str, key: str) -> bool:
    return hmac.compare_digest(given.encode(), key.encode())


def session(key: str, now: float) -> str:
    """A session given at `now`: its end, and the end signed with the key (`<end>.<signature>`), which no one changes without it."""
    end = str(int(now) + AGE)
    return f"{end}.{_signed(key, end)}"


def _signed(key: str, end: str) -> str:
    return hmac.new(key.encode(), end.encode(), hashlib.sha256).hexdigest()


def presents(request: Request, key: str | None) -> bool:
    """Whether the request carries a session the key signed, not yet over. No key asked (`None`: the tests that speak to the gateway),
    everyone does."""
    if key is None:
        return True
    end, _, signature = request.cookies.get(cookie(key), "").partition(".")
    return end.isdigit() and int(end) > time.time() and same(signature, _signed(key, end))


def opens(request: Request, key: str | None) -> bool:
    return request.url.path in OPEN or presents(request, key)


def refused(code: str, why: str) -> JSONResponse:
    return JSONResponse({"detail": f"{code}: {why}", "code": code}, status_code=401)


def router(credentials: Credentials | None) -> APIRouter:
    """The door's routes. No credentials (the tests that speak to the gateway): it is open, and asks for the key."""
    r = APIRouter(tags=["director"])
    key = credentials.key() if credentials else None

    @r.get("/director", response_model=Director)
    def director(request: Request) -> Director:
        return Director(director=presents(request, key), asks="login" if credentials and credentials.login() else "key")

    @r.post("/director", status_code=204, response_class=Response, responses={401: {}})
    async def open_door(body: Opening) -> Response:
        if credentials is None or key is None:
            return Response(status_code=204)
        login = credentials.login()
        right = await asyncio.to_thread(login.opens, body.name, body.password) if login else same(body.key, key)
        if not right:
            await asyncio.sleep(PAUSE)
            return refused("WRONG_LOGIN", WRONG_LOGIN) if login else refused("WRONG_KEY", WRONG_KEY)
        done = Response(status_code=204)
        done.set_cookie(cookie(key), session(key, time.time()), max_age=AGE, httponly=True, samesite="lax")
        return done

    return r
