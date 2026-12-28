"""REST API (FastAPI) va phuc vu giao dien web tinh.

Chay:  uvicorn logicsynth_api.app:app --port 8000   roi mo http://localhost:8000
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from logicsynth import __version__

from . import handlers

app = FastAPI(title="LogicSynth API", version=__version__,
              description="Tong hop mach logic to hop: Quine-McCluskey, Petrick, nhanh can, "
                          "anh xa NAND/NOR, xuat Verilog.")
WEB = Path(__file__).resolve().parent.parent / "web"


def _run(fn: Any, req: dict) -> dict:
    try:
        return fn(req)
    except (ValueError, KeyError, ArithmeticError) as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "version": __version__}


@app.post("/api/synthesize")
def synthesize(req: dict) -> dict:
    return _run(handlers.synthesize, req)


@app.post("/api/simulate")
def simulate(req: dict) -> dict:
    return _run(handlers.simulate, req)


if WEB.exists():
    app.mount("/static", StaticFiles(directory=WEB), name="static")

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(WEB / "index.html")
