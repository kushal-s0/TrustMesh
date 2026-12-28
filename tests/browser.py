"""Run python tests/browser.py and visit /check on the loopback test server."""

import sys
from pathlib import Path

from aiohttp import web

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import Engine
from server import application


@web.middleware
async def harness(request, handler):
    if request.path == "/check":
        return web.FileResponse(Path(__file__).with_name("browser.html"))
    return await handler(request)


if __name__ == "__main__":
    app = application(Engine(":memory:", 0.15), offline=True)
    app.middlewares.append(harness)
    web.run_app(app, host="127.0.0.1", port=8766, handler_cancellation=True)
