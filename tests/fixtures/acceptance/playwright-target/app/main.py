from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse

app = FastAPI()
_STATIC = Path(__file__).resolve().parent / "static"


@app.get("/health")
def health() -> JSONResponse:
    return JSONResponse({"status": "ok"})


@app.get("/ui")
def ui_page() -> FileResponse:
    return FileResponse(_STATIC / "index.html")