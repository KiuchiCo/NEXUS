import asyncio
import logging
from contextlib import asynccontextmanager


from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import events
from .api import (agents, ai, auth, connectors, decisions, documents, gateway, graph, hub, push, insights, memory, projects, search, system, tasks, voice,
                  tokens, workflows)
from .config import ROOT, settings
from .db import SessionLocal
from .security import read_token
from .services import agents as agent_svc, seed, workflows as wf_svc

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("nexus")


@asynccontextmanager
async def lifespan(app: FastAPI):
    events.bind_loop(asyncio.get_running_loop())
    if wf_svc.on_event not in events.subscribers:
        events.subscribers.append(wf_svc.on_event)
    with SessionLocal() as db:
        seed.run(db)
    recovery_stop = asyncio.Event()
    recovery = asyncio.create_task(agent_svc.recovery_loop(recovery_stop))
    scheduler = asyncio.create_task(wf_svc.scheduler_loop()) if settings.scheduler_enabled else None
    try:
        yield
    finally:
        recovery_stop.set()
        if scheduler:
            scheduler.cancel()
        await recovery


app = FastAPI(title="NEXUS API", version="0.1.0", lifespan=lifespan,
              description="Multi-agent intelligence and memory platform. Authenticate via POST /api/auth/login "
                          "and send `Authorization: Bearer <token>`.")
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins.split(","), allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])

for module in (auth, memory, projects, tasks, decisions, documents, search, graph, ai, agents, workflows, system, connectors, insights, hub, gateway, push, voice,
               tokens):
    for name in dir(module):
        obj = getattr(module, name)
        if name == "r" or name.endswith("_r"):
            app.include_router(obj)


@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception):
    log.exception("unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse({"detail": "Internal server error"}, status_code=500)


@app.get("/api/health", tags=["system"])
def health():
    return {"ok": True}


@app.websocket("/api/ws")
async def ws(socket: WebSocket):
    await socket.accept()
    try:
        first = await asyncio.wait_for(socket.receive_json(), timeout=5)
    except Exception:
        first = {}
    with SessionLocal() as db:
        ok = read_token(db, str(first.get("token", ""))) is not None
    if not ok:
        await socket.close(code=4401)
        return
    q = events.add_client()
    try:
        while True:
            await socket.send_json(await q.get())
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        events.remove_client(q)


# Serve the built frontend from the same origin when it exists (production mode).
_dist = ROOT / "frontend" / "dist"
if _dist.is_dir():
    app.mount("/assets", StaticFiles(directory=_dist / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        if path.startswith("api/"):
            raise HTTPException(404, "Not found")
        f = (_dist / path).resolve()
        if f.is_file() and _dist in f.parents and f.name != "index.html":
            return FileResponse(f)
        # Revalidate the page shell so a rebuilt interface shows on the next load (assets are content-hashed).
        return FileResponse(_dist / "index.html", headers={"Cache-Control": "no-cache"})



