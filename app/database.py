from collections.abc import Generator
import os
import ssl

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings

# SQLite icin ayni is parcacigi kisitini kaldir; PostgreSQL/RDS icin TLS ve pool ayarla
connect_args: dict = {}
engine_kwargs: dict = {"pool_pre_ping": True}

if settings.DATABASE_URL.startswith("sqlite"):
    connect_args = {"check_same_thread": False}
    engine_kwargs.pop("pool_pre_ping", None)
elif os.getenv("RDS_HOSTNAME") or os.getenv("DB_SSL", "").lower() == "true":
    # AWS RDS PostgreSQL 15+ varsayilan olarak sifreli (SSL/TLS) baglanti ister
    ssl_context = ssl.create_default_context()
    ssl_context.check_hostname = False
    ssl_context.verify_mode = ssl.CERT_NONE
    connect_args = {"ssl_context": ssl_context}

engine = create_engine(
    settings.DATABASE_URL,
    connect_args=connect_args,
    **engine_kwargs,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    """Her HTTP istegi icin veritabani oturumu acar ve istek bitince kapatir."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_database_engine_name() -> str:
    """Saglik kontrolunde kullanilan veritabani turunu (sqlite / postgresql) doner."""
    return engine.dialect.name
