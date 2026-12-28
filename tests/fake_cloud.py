"""An S3 for the tests: checks every signature, refuses to overwrite, can be switched off."""
import asyncio
import hashlib
from urllib.parse import unquote

from aiohttp import web

from activity.cloud import sign
from datetime import datetime, UTC


class FakeCloud:
    def __init__(self, bucket="photos", key="K", secret="S"):
        self.bucket, self.key, self.secret = bucket, key, secret
        self.files, self.puts, self.mode, self.port, self.page = {}, [], "ok", 0, 1000

    async def start(self):
        app = web.Application()
        app.router.add_route("*", "/{tail:.*}", self.answer)
        self.runner = web.AppRunner(app, shutdown_timeout=0)
        await self.runner.setup()
        site = web.TCPSite(self.runner, "127.0.0.1", 0)
        await site.start()
        self.port = site._server.sockets[0].getsockname()[1]
        return f"http://127.0.0.1:{self.port}"

    async def stop(self):
        await self.runner.cleanup()

    async def answer(self, request):
        data = await request.read()
        if self.mode == "down":
            return web.Response(status=503)
        if self.mode == "hang":
            await asyncio.sleep(3)
            return web.Response(status=503)
        digest = hashlib.sha256(data).hexdigest()
        names = request.headers.get("Authorization", "").partition("SignedHeaders=")[2].partition(",")[0].split(";")
        want = sign(request.method, request.host, request.raw_path.partition("?")[0], dict(request.query), {n: request.headers.get(n, "") for n in names if n != "host"},
                    digest, self.key, self.secret, datetime.strptime(request.headers["x-amz-date"], "%Y%m%dT%H%M%SZ").replace(tzinfo=UTC))
        if self.mode == "denied" or request.headers.get("Authorization") != want or request.headers["x-amz-content-sha256"] != digest:
            return web.Response(status=403)
        bucket, _, name = unquote(request.path).lstrip("/").partition("/")
        if bucket != self.bucket:
            return web.Response(status=404, text="<Error><Code>NoSuchBucket</Code></Error>")
        tag = lambda body: {"ETag": f'"{hashlib.md5(body).hexdigest()}"'}
        if request.method == "PUT":
            self.puts.append(name)
            if name in self.files:
                return web.Response(status=412 if request.headers.get("If-None-Match") else 409)
            self.files[name] = data
            if self.mode == "lost answer":
                return web.Response(status=500)
            return web.Response(headers=tag(data))
        if not name:
            found = sorted(n for n in self.files if n.startswith(request.query["prefix"]))
            at = int(request.query.get("continuation-token", 0))
            more = f"<NextContinuationToken>{at + self.page}</NextContinuationToken>" if at + self.page < len(found) else ""
            return web.Response(text='<?xml version="1.0"?><ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/">' + "".join(f"<Contents><Key>{n}</Key></Contents>" for n in found[at:at + self.page]) + more + "</ListBucketResult>")
        if name not in self.files:
            return web.Response(status=404)
        return web.Response(body=None if request.method == "HEAD" else self.files[name], headers=tag(self.files[name]))
