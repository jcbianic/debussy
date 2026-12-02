"""http: `HubHttp`, the Hub as a runner sees it across the network (ADR 0106, D6), the port `Hub` spoken to the door of the runners.

The door's certificate is self-signed, so the chain is not judged: the connection is pinned instead. Before any byte of a request leaves, the
sha256 of the certificate the peer shows is compared with the fingerprint taken at `join`; another one is a REFUSED `FINGERPRINT` and the
runner's token has not left. The standard library alone (`http.client`, `ssl`); one connection a request."""

from __future__ import annotations

import contextlib
import hashlib
import http.client
import json
import ssl
import urllib.parse
from collections.abc import Mapping
from typing import Any

from debussy.kernel.errors import DomainError, Kind, refused
from debussy.runners.views import Order, Report, Taken

SLACK = 10.0  # seconds a request may take beyond the wait it asks the door to hold
KIND = {401: Kind.REFUSED, 404: Kind.NOT_FOUND, 409: Kind.REFUSED, 422: Kind.INVALID}


class HubHttp:
    def __init__(self, url: str, fingerprint: str, runner_id: str, token: str):
        """`url`: the door's, `https://host:port`. `fingerprint`: the sha256 (hex) of its certificate, pinned at `join`."""
        parts = urllib.parse.urlsplit(url)
        if parts.scheme != "https" or not parts.hostname:
            raise DomainError(Kind.INVALID, "URL", f"l'adresse de la porte {url!r} doit être https://hôte:port")
        self._host, self._port = parts.hostname, parts.port or 443
        self._fingerprint, self._id, self._token = fingerprint.lower(), runner_id, token
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.check_hostname, context.verify_mode = False, ssl.CERT_NONE  # the pin below is the check
        self._context = context

    def pending(self, after: int, wait: float) -> list[Order]:
        _, body = self._call("GET", f"/runners/{self._id}/orders?after={after}&wait={wait}", timeout=wait + SLACK)
        return [Order.model_validate(o) for o in json.loads(body)]

    def take(self, order: int) -> Taken:
        _, body = self._call("POST", f"/runners/{self._id}/orders/{order}/take", b"{}", {"content-type": "application/json"})
        return Taken.model_validate_json(body)

    def report(self, order: int, report: Report) -> None:
        self._call(
            "POST", f"/runners/{self._id}/orders/{order}/report", report.model_dump_json().encode(), {"content-type": "application/json"}
        )

    def push(self, order: int, offset: int, data: bytes) -> int:
        _, body = self._call(
            "PUT", f"/runners/{self._id}/orders/{order}/stream?offset={offset}", data, {"content-type": "application/octet-stream"}
        )
        return int(json.loads(body)["size"])

    def file(self, key: str) -> tuple[bytes, str]:
        headers, body = self._call("GET", f"/runners/{self._id}/files/{urllib.parse.quote(key, safe=':/')}")
        return body, headers.get("etag", "").strip('"')

    def _call(
        self, method: str, path: str, body: bytes | None = None, headers: Mapping[str, str] | None = None, timeout: float = SLACK
    ) -> tuple[Mapping[str, str], bytes]:
        conn = http.client.HTTPSConnection(self._host, self._port, timeout=timeout, context=self._context)
        try:
            conn.connect()  # the handshake only: nothing of the request has left
            shown = conn.sock.getpeercert(binary_form=True) if isinstance(conn.sock, ssl.SSLSocket) else None
            if shown is None or hashlib.sha256(shown).hexdigest() != self._fingerprint:
                raise refused("FINGERPRINT", "le siège ne montre plus le certificat épinglé à l'inscription : rien n'a été envoyé")
            conn.request(method, path, body, {"authorization": f"Bearer {self._token}", **(headers or {})})
            answer = conn.getresponse()
            data = answer.read()
            if answer.status >= 400:
                raise self._refusal(answer.status, data)
            return {k.lower(): v for k, v in answer.getheaders()}, data
        except OSError as e:
            raise DomainError(Kind.NOT_FOUND, "UNREACHABLE", f"le siège ne répond pas ({e})") from e
        finally:
            conn.close()

    @staticmethod
    def _refusal(status: int, data: bytes) -> DomainError:
        """The door's refusal (`{detail, code}`) as the error the Hub in memory raises."""
        said: Any = {}
        with contextlib.suppress(ValueError):
            said = json.loads(data)
        said = said if isinstance(said, dict) else {}
        why = said.get("detail")
        return DomainError(
            KIND.get(status, Kind.REFUSED), str(said.get("code") or "HTTP"), why if isinstance(why, str) else f"le siège répond {status}"
        )
