from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker
from app.core.config import settings

db_url = (settings.DATABASE_URL or "").strip()
# Normaliza prefixo legado postgres:// para postgresql:// (exigido pelo SQLAlchemy 2.0)
if db_url.startswith("postgres://"):
    db_url = db_url.replace("postgres://", "postgresql://", 1)
# Usa driver psycopg v3 (compatível com Python 3.11..3.14 no Render) quando disponível
if db_url.startswith("postgresql://") and "+psycopg" not in db_url:
    try:
        import psycopg  # noqa: F401
        db_url = db_url.replace("postgresql://", "postgresql+psycopg://", 1)
    except ImportError:
        pass

connect_args = {}
engine_kwargs = {"pool_pre_ping": True}

if db_url.startswith("sqlite"):
    connect_args["check_same_thread"] = False
else:
    # Compatibilidade total com Supabase Pooler / PostgreSQL em produção (SSL + pool quente reutilizável)
    if "sslmode=" not in db_url and "supabase" in db_url:
        connect_args["sslmode"] = "require"
    engine_kwargs["pool_size"] = 5
    engine_kwargs["max_overflow"] = 10
    engine_kwargs["pool_timeout"] = 30
    engine_kwargs["pool_recycle"] = 300

engine = create_engine(
    db_url,
    connect_args=connect_args,
    **engine_kwargs
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

