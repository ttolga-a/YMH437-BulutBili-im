import os
from pathlib import Path

from dotenv import load_dotenv

# .env dosyasi varsa ortam degiskenlerini yukle (yerel ve EC2 kurulumu icin)
load_dotenv()


def _normalize_database_url(raw_url: str) -> str:
    """
    Standart postgresql:// veya postgres:// baglanti adreslerini
    saf Python surucusu olan postgresql+pg8000:// bicimine cevirir.
    Boylece hem EC2 hem Elastic Beanstalk uzerinde C derleyicisi gerekmez.
    """
    if raw_url.startswith("postgres://"):
        return raw_url.replace("postgres://", "postgresql+pg8000://", 1)
    if raw_url.startswith("postgresql://"):
        return raw_url.replace("postgresql://", "postgresql+pg8000://", 1)
    return raw_url


class Settings:
    APP_NAME: str = "CloudShort"
    APP_VERSION: str = "1.0.0"

    # Uygulamanin hangi bulut modelinde calistigini gosterir
    DEPLOYMENT_MODEL: str = os.getenv("DEPLOYMENT_MODEL", "Local")
    APP_ENV_NOTE: str = os.getenv("APP_ENV_NOTE", "Yerel Gelistirme Ortami")

    # Veritabani baglantisi (varsayilan: yerelde SQLite, bulutta PostgreSQL)
    RAW_DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./cloudshort.db")
    DATABASE_URL: str = _normalize_database_url(RAW_DATABASE_URL)

    # Analitik CSV raporlarinin kaydedilecegi depolama dizini
    # IaaS (EC2) ortaminda ek EBS diskine (/mnt/cloudshort-storage) yonlendirilir
    STORAGE_DIR: Path = Path(os.getenv("STORAGE_DIR", "./storage")).resolve()


settings = Settings()
