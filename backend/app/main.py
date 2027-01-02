import os
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from app.core.config import settings
from app.core.database import engine, Base
import app.models # Registers all models with Base.metadata
from app.api.v1 import api_router

# Auto-create tables on startup (especially convenient for local SQLite / rapid setup)
Base.metadata.create_all(bind=engine)

# Auto-seed initial demo & test data on startup apenas quando ENABLE_DEMO_SEED != "0"
if os.getenv("ENABLE_DEMO_SEED", "1").strip() != "0":
    try:
        from app.seed import seed_database
        seed_database()
    except Exception as e:
        print(f"[*] Aviso ao semear banco inicial: {e}")

# Inicia o agendador leve de automações em background (fora do pytest)
if "PYTEST_CURRENT_TEST" not in os.environ:
    try:
        from app.services.automation_engine import start_automation_scheduler
        start_automation_scheduler()
    except Exception as e:
        print(f"[*] Aviso ao iniciar agendador de automações: {e}")

is_prod = os.getenv("PRODUCTION", "0").strip() == "1"

app = FastAPI(
    title=settings.PROJECT_NAME,
    description="Sistema 0: Base Starter com Agendamento e Controle Financeiro Multi-tenant",
    version="1.0.0",
    docs_url=None if is_prod else "/docs",
    redoc_url=None if is_prod else "/redoc",
    openapi_url=None if is_prod else "/openapi.json",
)

# CORS configurável via ALLOWED_ORIGINS (ex: "https://sistema-zer0.onrender.com")
raw_origins = os.getenv("ALLOWED_ORIGINS", "").strip()
allowed_origins = [o.strip() for o in raw_origins.split(",") if o.strip()] if raw_origins else ["*"]

app.add_middleware(GZipMiddleware, minimum_size=500)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=(allowed_origins != ["*"]),
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    return response

app.include_router(api_router, prefix=settings.API_V1_STR)

frontend_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "frontend"))
if os.path.exists(frontend_path):
    app.mount("/static", StaticFiles(directory=frontend_path), name="static")

    @app.get("/")
    def serve_frontend_root():
        index_file = os.path.join(frontend_path, "index.html")
        if os.path.exists(index_file):
            return FileResponse(index_file)
        return health_check()

    @app.get("/agendar")
    @app.get("/agendar/{tenant_slug}")
    def serve_public_booking(tenant_slug: str = ""):
        agendar_file = os.path.join(frontend_path, "agendar.html")
        if os.path.exists(agendar_file):
            return FileResponse(agendar_file)
        return serve_frontend_root()

    @app.get("/avaliar")
    @app.get("/avaliar/{tenant_slug}")
    def serve_public_nps(tenant_slug: str = ""):
        avaliar_file = os.path.join(frontend_path, "avaliar.html")
        if os.path.exists(avaliar_file):
            return FileResponse(avaliar_file)
        return serve_frontend_root()

    @app.get("/catalogo")
    @app.get("/revista")
    def serve_catalogo():
        catalogo_file = os.path.join(frontend_path, "catalogo.html")
        if os.path.exists(catalogo_file):
            return FileResponse(
                catalogo_file,
                headers={
                    "Cache-Control": "no-cache, no-store, must-revalidate, max-age=0",
                    "Pragma": "no-cache",
                    "Expires": "0"
                }
            )
        return serve_frontend_root()

    @app.get("/catalogo.pdf")
    @app.get("/docs/CATALOGO_SISTEMA_ZERO_16_PAGINAS.pdf")
    def serve_catalogo_pdf():
        docs_pdf = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "docs", "CATALOGO_SISTEMA_ZERO_16_PAGINAS.pdf"))
        if os.path.exists(docs_pdf):
            return FileResponse(docs_pdf, media_type="application/pdf", filename="CATALOGO_SISTEMA_ZERO_16_PAGINAS.pdf")
        return {"error": "PDF not found"}
else:
    @app.get("/")
    def health_check():
        return {
            "status": "online",
            "app": settings.PROJECT_NAME,
            "docs": "/docs",
            "version": "1.0.0"
        }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)
