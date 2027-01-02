import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from backend.routers.jobs import router
from backend.routers import ai
from backend.routers import cv
from backend.routers import auth
from backend.routers import interview
from backend.database.database import init_db

__all__ = ["app"]

app = FastAPI()

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"

FRONTEND_URL = os.getenv("FRONTEND_URL", "")

allowed_origins = [
    "http://127.0.0.1:5500",
    "http://localhost:5500",
    "http://127.0.0.1:8000",
    "http://localhost:8000",
    "https://kariera-plus-ai.onrender.com",
]

if FRONTEND_URL:
    allowed_origins.append(FRONTEND_URL.rstrip("/"))

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
def startup():
    init_db()

app.include_router(router, prefix="/jobs")
app.include_router(ai.router)
app.include_router(cv.router)
app.include_router(auth.router)
app.include_router(interview.router)

@app.get("/sw.js", include_in_schema=False)
async def service_worker():
    return FileResponse(FRONTEND_DIR / "sw.js", media_type="application/javascript")

@app.get("/", include_in_schema=False)
async def serve_index():
    return FileResponse(FRONTEND_DIR / "index.html")

app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")


from fastapi import Request
from backend.careerjet_service import visitor


@app.middleware("http")
async def remember_visitor(request: Request, call_next):
    forwarded = request.headers.get("x-forwarded-for", "")
    ip = forwarded.split(",")[0].strip() or request.client.host
    visitor.set((ip, request.headers.get("user-agent", "Mozilla/5.0")))
    return await call_next(request)