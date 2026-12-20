import os
from pathlib import Path
from urllib.parse import quote_plus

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


def _build_database_url() -> str:
    """
    Oncelik sirasina gore veritabani baglanti adresini belirler:
    1. Acikca tanimli DATABASE_URL ortam degiskeni
    2. AWS Elastic Beanstalk tarafindan otomatik enjekte edilen RDS_* degiskenleri
    3. Varsayilan yerel SQLite dosyasi
    """
    explicit_url = os.getenv("DATABASE_URL")
    if explicit_url:
        return _normalize_database_url(explicit_url)

    rds_host = os.getenv("RDS_HOSTNAME")
    if rds_host:
        rds_user = quote_plus(os.getenv("RDS_USERNAME", "postgres"))
        rds_pass = quote_plus(os.getenv("RDS_PASSWORD", ""))
        rds_port = os.getenv("RDS_PORT", "5432")
        rds_db = os.getenv("RDS_DB_NAME", "ebdb")
        return f"postgresql+pg8000://{rds_user}:{rds_pass}@{rds_host}:{rds_port}/{rds_db}"

    return "sqlite:///./cloudshort.db"


class Settings:
    APP_NAME: str = "CloudShort"
    APP_VERSION: str = "1.0.0"

    # Uygulamanin hangi bulut modelinde calistigini gosterir
    DEPLOYMENT_MODEL: str = os.getenv("DEPLOYMENT_MODEL", "Local")
    APP_ENV_NOTE: str = os.getenv("APP_ENV_NOTE", "Yerel Gelistirme Ortami")

    # Veritabani baglantisi (varsayilan: yerelde SQLite, bulutta PostgreSQL / AWS RDS)
    DATABASE_URL: str = _build_database_url()

    # Analitik CSV raporlarinin kaydedilecegi depolama dizini
    # IaaS (EC2) ortaminda ek EBS diskine (/mnt/cloudshort-storage) yonlendirilir
    STORAGE_DIR: Path = Path(os.getenv("STORAGE_DIR", "./storage")).resolve()


settings = Settings()
