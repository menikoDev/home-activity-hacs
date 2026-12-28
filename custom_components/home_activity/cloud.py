"""A small S3 client for Cloudflare R2: put, look, fetch and list. Knows nothing about photos or Home Assistant.

It never deletes and never overwrites. Whether an upload arrived is decided by the MD5 the cloud reports.
The keys stay in this object: they are in no address, no log line and no error text.
"""
from __future__ import annotations

import hashlib
import hmac
import logging
import time
from collections.abc import Callable
from datetime import UTC, datetime
from urllib.parse import quote, urlsplit
from xml.etree import ElementTree

from aiohttp import ClientError, ClientSession, ClientTimeout
from yarl import URL

_LOGGER = logging.getLogger(__name__)
REGION, SERVICE = "auto", "s3"
FIRST_PAUSE, LONGEST_PAUSE = 5.0, 300.0


class CloudError(Exception):
    """No answer, or none that helps. Worth another try later."""


class CloudDenied(CloudError):
    """The keys or the bucket are wrong. Trying again helps only after somebody changed something."""


class CloudConflict(CloudError):
    """Something else is there under this name."""


def _hmac(key: bytes, text: str) -> bytes:
    return hmac.new(key, text.encode(), hashlib.sha256).digest()


def sign(method: str, host: str, path: str, query: dict[str, str], headers: dict[str, str], digest: str,
         key: str, secret: str, now: datetime, region: str = REGION) -> str:
    """AWS Signature Version 4. path is already quoted. Returns the Authorization header."""
    stamp, day = now.strftime("%Y%m%dT%H%M%SZ"), now.strftime("%Y%m%d")
    all_headers = {**{k.lower(): v.strip() for k, v in headers.items()}, "host": host}
    names = ";".join(sorted(all_headers))
    line = "&".join(f"{quote(k, safe='-_.~')}={quote(v, safe='-_.~')}" for k, v in sorted(query.items()))
    request = "\n".join([method, path, line, *(f"{k}:{all_headers[k]}" for k in sorted(all_headers)), "", names, digest])
    scope = f"{day}/{region}/{SERVICE}/aws4_request"
    text = "\n".join(["AWS4-HMAC-SHA256", stamp, scope, hashlib.sha256(request.encode()).hexdigest()])
    signing = _hmac(_hmac(_hmac(_hmac(b"AWS4" + secret.encode(), day), region), SERVICE), "aws4_request")
    return f"AWS4-HMAC-SHA256 Credential={key}/{scope}, SignedHeaders={names}, Signature={_hmac(signing, text).hex()}"


def read_endpoint(text: str) -> str:
    """The S3 address from the Cloudflare page, with or without the bucket behind it. ValueError when it is none."""
    parts = urlsplit(text.strip())
    local = parts.hostname in ("127.0.0.1", "localhost")
    if not parts.hostname or parts.username or parts.scheme != "https" and not (local and parts.scheme == "http"):
        raise ValueError("not an https address")
    return f"{parts.scheme}://{parts.netloc}"


class Cloud:
    def __init__(self, session: ClientSession, endpoint: str, bucket: str, key: str, secret: str, clock: Callable[[], float] = time.monotonic) -> None:
        self._session, self._base, self._bucket, self._key, self._secret = session, read_endpoint(endpoint), bucket, key, secret
        self._clock = clock
        self._fails, self._again = 0, 0.0
        self.denied = False

    # --- is it worth trying

    @property
    def up(self) -> bool:
        return self._clock() >= self._again

    @property
    def pause(self) -> float:
        return max(0.0, self._again - self._clock())

    @property
    def fine(self) -> bool:
        return self._fails == 0

    def _failed(self) -> None:
        self._again = self._clock() + (LONGEST_PAUSE if self.denied else min(LONGEST_PAUSE, FIRST_PAUSE * 2 ** self._fails))
        self._fails = min(self._fails + 1, 10)

    def _worked(self) -> None:
        self._fails, self._again, self.denied = 0, 0.0, False

    # --- one request

    async def _ask(self, method: str, name: str = "", *, data: bytes = b"", query: dict[str, str] | None = None, limit: float) -> tuple[int, dict, bytes]:
        path = quote(f"/{self._bucket}/{name}" if name else f"/{self._bucket}", safe="/-_.~")
        now, digest, query = datetime.now(UTC), hashlib.sha256(data).hexdigest(), query or {}
        headers = {"x-amz-content-sha256": digest, "x-amz-date": now.strftime("%Y%m%dT%H%M%SZ")}
        if method == "PUT":
            headers["If-None-Match"] = "*"  # never over something that is there
        headers["Authorization"] = sign(method, urlsplit(self._base).netloc, path, query, headers, digest, self._key, self._secret, now)
        line = "&".join(f"{quote(k, safe='-_.~')}={quote(v, safe='-_.~')}" for k, v in sorted(query.items()))
        # The address is quoted already and must not be changed any more
        url = URL(f"{self._base}{path}{'?' + line if line else ''}", encoded=True)
        try:
            async with self._session.request(method, url, data=data or None, headers=headers, timeout=ClientTimeout(total=limit), allow_redirects=False) as answer:
                return answer.status, dict(answer.headers), await answer.read()
        except (ClientError, TimeoutError, OSError) as err:
            raise CloudError(type(err).__name__) from None

    async def _mark(self, name: str, limit: float) -> str | None:
        """The MD5 of what is there. None: nothing is there."""
        status, headers, _body = await self._ask("HEAD", name, limit=limit)
        if status == 404:
            return None
        self._judge(status)
        return headers.get("ETag", headers.get("Etag", "")).strip('"').lower()

    def _judge(self, status: int) -> None:
        if status in (401, 403):
            self.denied = True
            raise CloudDenied("the cloud refuses the keys")
        if status == 404:
            raise CloudDenied("not found")
        if status != 200:
            raise CloudError(f"the cloud answered {status}")

    # --- what the others use

    async def put(self, name: str, data: bytes, limit: float) -> None:
        """Returns only when the cloud has exactly this. Doing it twice is no problem, also when the bucket is locked."""
        mark = hashlib.md5(data, usedforsecurity=False).hexdigest()
        try:
            status, headers, body = await self._ask("PUT", name, data=data, limit=limit)
            if status == 200 and headers.get("ETag", headers.get("Etag", "")).strip('"').lower() == mark:
                return self._worked()
            if status == 404 or b"NoSuchBucket" in body:
                self.denied = True
                raise CloudDenied("there is no such bucket")
            if status >= 500 or status == 429:
                raise CloudError(f"the cloud answered {status}")
            # Refused, perhaps because it is there already and locked
            there = await self._mark(name, limit)
            if there == mark:
                return self._worked()
            if there is not None:
                raise CloudConflict("something else has this name")
            raise CloudError(f"the cloud answered {status}")
        except CloudConflict:
            raise
        except CloudError:
            self._failed()
            raise

    async def get(self, name: str, limit: float = 20) -> bytes | None:
        """None: it is not there (any more)."""
        status, _headers, body = await self._ask("GET", name, limit=limit)
        if status == 404:
            return None
        self._judge(status)
        return body

    async def names(self, prefix: str, limit: float = 20) -> list[str]:
        try:
            return await self._names(prefix, limit)
        except CloudError:
            self._failed()
            raise

    async def _names(self, prefix: str, limit: float) -> list[str]:
        found, more = [], ""
        while True:
            query = {"list-type": "2", "prefix": prefix, **({"continuation-token": more} if more else {})}
            status, _headers, body = await self._ask("GET", query=query, limit=limit)
            self._judge(status)
            try:
                tree = ElementTree.fromstring(body)
            except ElementTree.ParseError:
                raise CloudError("the list cannot be read") from None
            space = tree.tag.partition("}")[0] + "}" if tree.tag.startswith("{") else ""
            found += [item.findtext(f"{space}Key") or "" for item in tree.iter(f"{space}Contents")]
            more = tree.findtext(f"{space}NextContinuationToken") or ""
            if not more:
                return found
