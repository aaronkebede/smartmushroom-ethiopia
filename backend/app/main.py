from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import AUTO_SEED_DEMO, CORS_ORIGINS
from app.database import Base, SessionLocal, engine
from app.routers import admin, auth, finance, iot, production, reports, sms, waste
from app.services.seed import seed_database


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    if AUTO_SEED_DEMO:
        db = SessionLocal()
        try:
            seed_database(db, force=False)
        finally:
            db.close()
    yield


app = FastAPI(
    title="SmartMushroom-Ethiopia API (SCBM-PMS)",
    description=(
        "IoT-enabled circular bioeconomy monitoring backend for coffee-processing waste valorization "
        "and community oyster mushroom production — ECUSTA-HLI / GEF SGP OP8 Prototype."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(admin.router)
app.include_router(iot.router)
app.include_router(waste.router)
app.include_router(production.router)
app.include_router(sms.router)
app.include_router(finance.router)
app.include_router(reports.router)


@app.get("/api/health", tags=["Health"])
def health():
    return {
        "status": "ok",
        "service": "SmartMushroom-Ethiopia API",
        "version": "1.0.0",
    }


# Serve built React frontend if present (single-server local demo mode!)
FRONTEND_DIST = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
if FRONTEND_DIST.exists():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str):
        target = FRONTEND_DIST / full_path
        if full_path and target.exists() and target.is_file():
            return FileResponse(str(target))
        return FileResponse(str(FRONTEND_DIST / "index.html"))
