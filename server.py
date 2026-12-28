"""Loopback-only dashboard and event stream. Run with python server.py."""

import argparse
import asyncio
from contextlib import suppress
from pathlib import Path

import aiohttp
from aiohttp import web

from engine import Engine
from mesh import encode
from policy import preview
from safety import suite
from verify import inspect_run

WEB = Path(__file__).parent / "web"


def application(engine, offline=False):
    @web.middleware
    async def local_only(request, handler):
        if request.host.split(":")[0] not in {"localhost", "127.0.0.1"}:
            raise web.HTTPForbidden()
        if request.method == "POST":
            if request.headers.get("X-Mesh") != "local":
                raise web.HTTPForbidden()
            if (
                request.headers.get("Origin", "http://" + request.host)
                != "http://" + request.host
            ):
                raise web.HTTPForbidden()
        return await handler(request)

    app = web.Application(middlewares=[local_only], client_max_size=8192)
    routes = web.RouteTableDef()

    async def monitor():
        while True:
            await engine.probe()
            await asyncio.sleep(10)

    async def lifetime(_app):
        async with aiohttp.ClientSession() as session:
            engine.session = session
            watcher = None if offline else asyncio.create_task(monitor())
            yield
            engine.stop()
            if watcher:
                watcher.cancel()
                with suppress(asyncio.CancelledError):
                    await watcher
            engine.db.close()

    app.cleanup_ctx.append(lifetime)

    @routes.get("/api/events")
    async def stream(request):
        response = web.StreamResponse(
            headers={"Content-Type": "text/event-stream", "Cache-Control": "no-cache"}
        )
        await response.prepare(request)
        signal = asyncio.Event()
        engine.listeners.add(signal)
        try:
            while True:
                signal.clear()
                await response.write(b"data: " + encode(engine.snapshot()) + b"\n\n")
                try:
                    await asyncio.wait_for(signal.wait(), 12)
                except TimeoutError:
                    await response.write(b": ping\n\n")
        except ConnectionError:
            pass
        finally:
            engine.listeners.discard(signal)
        return response

    @routes.get("/api/runs/{id}")
    async def lookup(request):
        for run in engine.history:
            if run["id"] == request.match_info["id"]:
                return web.json_response(run)
        raise web.HTTPNotFound()

    @routes.get("/api/verify/{id}")
    async def verify(request):
        for run in engine.history:
            if run["id"] == request.match_info["id"]:
                return web.json_response(inspect_run(run))
        raise web.HTTPNotFound()

    @routes.post("/api/run")
    async def start(request):
        try:
            data = await request.json()
            run_id = engine.start(
                data["scenario"], data["batch"], bool(data["ai"]), data.get("options")
            )
        except (TypeError, KeyError, ValueError):
            raise web.HTTPBadRequest(text="Unknown task or input")
        except RuntimeError as exc:
            raise web.HTTPConflict(text=str(exc))
        return web.json_response({"id": run_id})

    @routes.post("/api/control")
    @routes.post("/api/configure")
    @routes.post("/api/preview")
    @routes.post("/api/safety")
    async def operate(request):
        try:
            data = await request.json()
            if request.path == "/api/safety":
                return web.json_response(await suite())
            if request.path == "/api/preview":
                return web.json_response(preview("custom", data))
            if request.path == "/api/configure":
                return web.json_response(
                    {
                        "detail": engine.configure(
                            data["name"], data["action"], data.get("permission")
                        )
                    }
                )
            engine.control(data["id"], data["action"], data.get("token"))
            return web.json_response({"ok": True})
        except (KeyError, TypeError, ValueError, AttributeError) as exc:
            raise web.HTTPBadRequest(text=str(exc)) from exc

    @routes.post("/api/stop")
    async def stop(request):
        data = await request.json()
        if engine.current and engine.current["id"] == data.get("id"):
            engine.stop()
        return web.json_response({"stopped": True})

    @routes.get("/")
    async def index(request):
        return web.FileResponse(WEB / "index.html")

    app.add_routes(routes)
    app.router.add_static("/", WEB)
    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument(
        "--offline", action="store_true", help="Disable local Ollama inference"
    )
    parser.add_argument(
        "--demo", action="store_true", help="Keep history in memory only"
    )
    args = parser.parse_args()
    engine = Engine(":memory:" if args.demo else "trustmesh.sqlite3")
    web.run_app(
        application(engine, args.offline),
        host="127.0.0.1",
        port=args.port,
        handler_cancellation=True,
    )
