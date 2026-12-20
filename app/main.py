from collections import Counter
from contextlib import asynccontextmanager
from datetime import datetime, timezone
import hashlib
from pathlib import Path
import secrets
import socket
import string

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.config import settings
from app.database import Base, engine, get_database_engine_name, get_db
from app.models import ClickEvent, ShortLink
from app.schemas import (
    ClickEventResponse,
    HealthResponse,
    LinkAnalyticsResponse,
    LinkCreateRequest,
    LinkResponse,
    ReportFileInfo,
)
from app.storage import (
    ensure_storage_dir,
    export_analytics_csv,
    is_storage_writable,
    list_report_files,
    resolve_report_path,
)

BASE_DIR = Path(__file__).resolve().parent.parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))
SHORT_CODE_ALPHABET = string.ascii_letters + string.digits


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Uygulama acilirken tablolari ve depolama dizinini hazirlar."""
    Base.metadata.create_all(bind=engine)
    ensure_storage_dir()
    yield


app = FastAPI(
    title="CloudShort — Link Kısaltıcı & Tıklama Analitiği",
    description=(
        "YMH437 Bulut Bilişim Dönem Projesi kapsamında hem IaaS (AWS EC2) "
        "hem de PaaS (AWS Elastic Beanstalk) üzerinde dağıtılmak üzere geliştirilmiş "
        "URL kısaltma, yönlendirme ve tıklama analitiği servisi."
    ),
    version=settings.APP_VERSION,
    lifespan=lifespan,
)


def _generate_short_code(db: Session, length: int = 6) -> str:
    """Veritabaninda cakismayan rastgele kisa kod uretir."""
    for _ in range(10):
        candidate = "".join(secrets.choice(SHORT_CODE_ALPHABET) for _ in range(length))
        exists = db.scalar(select(ShortLink.id).where(ShortLink.short_code == candidate))
        if exists is None:
            return candidate
    raise HTTPException(status_code=500, detail="Benzersiz kısa kod üretilemedi.")


def _detect_browser(user_agent: str) -> str:
    ua = user_agent.lower()
    if "curl" in ua or "httpx" in ua or "python" in ua or "postman" in ua:
        return "API / CLI"
    if "edg" in ua:
        return "Edge"
    if "opr" in ua or "opera" in ua:
        return "Opera"
    if "chrome" in ua or "crios" in ua:
        return "Chrome"
    if "firefox" in ua or "fxios" in ua:
        return "Firefox"
    if "safari" in ua:
        return "Safari"
    return "Diğer"


def _extract_client_ip(request: Request) -> str:
    forwarded_for = request.headers.get("x-forwarded-for")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    if request.client:
        return request.client.host
    return "unknown"


def _hash_ip(ip_address: str) -> str:
    """Gizlilik amaciyla istemci IP adresini kisa SHA-256 ozetine donusturur."""
    return hashlib.sha256(ip_address.encode("utf-8")).hexdigest()[:12]


def _build_base_url(request: Request) -> str:
    """Nginx veya Load Balancer arkasindayken dogru dis erisim adresini kurar."""
    proto = request.headers.get("x-forwarded-proto", request.url.scheme)
    host = request.headers.get("x-forwarded-host", request.headers.get("host", request.url.netloc))
    return f"{proto}://{host}".rstrip("/")


def _serialize_link(link: ShortLink, base_url: str, click_count: int) -> LinkResponse:
    return LinkResponse(
        id=link.id,
        short_code=link.short_code,
        short_url=f"{base_url}/r/{link.short_code}",
        original_url=link.original_url,
        title=link.title,
        created_at=link.created_at,
        click_count=click_count,
    )


@app.get("/", response_class=HTMLResponse, tags=["Web Arayüzü"])
def home(request: Request):
    """Tek sayfalik web arayuzunu sunar."""
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "app_name": settings.APP_NAME,
            "deployment_model": settings.DEPLOYMENT_MODEL,
            "environment_note": settings.APP_ENV_NOTE,
            "database_engine": get_database_engine_name().upper(),
            "storage_dir": str(settings.STORAGE_DIR),
            "hostname": socket.gethostname(),
        },
    )


@app.get("/health", response_model=HealthResponse, tags=["Sistem"])
def health_check(db: Session = Depends(get_db)):
    """Uygulamanin saglik durumunu ve calistigi bulut ortam bilgilerini doner."""
    total_links = db.scalar(select(func.count(ShortLink.id))) or 0
    total_clicks = db.scalar(select(func.count(ClickEvent.id))) or 0
    return HealthResponse(
        status="ok",
        app_name=settings.APP_NAME,
        version=settings.APP_VERSION,
        deployment_model=settings.DEPLOYMENT_MODEL,
        environment_note=settings.APP_ENV_NOTE,
        hostname=socket.gethostname(),
        database_engine=get_database_engine_name(),
        storage_dir=str(settings.STORAGE_DIR),
        storage_writable=is_storage_writable(),
        total_links=total_links,
        total_clicks=total_clicks,
    )


@app.post(
    "/api/links",
    response_model=LinkResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Link Yönetimi"],
)
def create_short_link(payload: LinkCreateRequest, request: Request, db: Session = Depends(get_db)):
    """Yeni bir kisaltilmis link olusturur."""
    if payload.custom_code:
        existing = db.scalar(select(ShortLink).where(ShortLink.short_code == payload.custom_code))
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"'{payload.custom_code}' kısa kodu zaten kullanımda.",
            )
        short_code = payload.custom_code
    else:
        short_code = _generate_short_code(db)

    link = ShortLink(
        short_code=short_code,
        original_url=str(payload.original_url),
        title=payload.title.strip() if payload.title else None,
    )
    db.add(link)
    db.commit()
    db.refresh(link)

    return _serialize_link(link, _build_base_url(request), click_count=0)


@app.get("/api/links", response_model=list[LinkResponse], tags=["Link Yönetimi"])
def list_links(request: Request, db: Session = Depends(get_db)):
    """Tum kisaltilmis linkleri tiklama sayilariyla birlikte listeler."""
    links = db.scalars(
        select(ShortLink).options(selectinload(ShortLink.clicks)).order_by(ShortLink.created_at.desc())
    ).all()
    base_url = _build_base_url(request)
    return [_serialize_link(link, base_url, click_count=len(link.clicks)) for link in links]


@app.get("/r/{short_code}", tags=["Yönlendirme"])
def redirect_to_original(short_code: str, request: Request, db: Session = Depends(get_db)):
    """Kisa linke gelen istegi hedef URL'ye yonlendirir ve tiklama analitigini kaydeder."""
    link = db.scalar(select(ShortLink).where(ShortLink.short_code == short_code))
    if not link:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Kısa link bulunamadı.")

    user_agent = request.headers.get("user-agent", "Bilinmiyor")[:255]
    click = ClickEvent(
        link_id=link.id,
        user_agent=user_agent,
        browser=_detect_browser(user_agent),
        ip_hash=_hash_ip(_extract_client_ip(request)),
    )
    db.add(click)
    db.commit()

    return RedirectResponse(url=link.original_url, status_code=status.HTTP_307_TEMPORARY_REDIRECT)


@app.get("/api/links/{short_code}/analytics", response_model=LinkAnalyticsResponse, tags=["Analitik"])
def get_link_analytics(short_code: str, db: Session = Depends(get_db)):
    """Belirli bir kisa linkin tiklama gecmisini ve tarayici dagilimini doner."""
    link = db.scalar(
        select(ShortLink).options(selectinload(ShortLink.clicks)).where(ShortLink.short_code == short_code)
    )
    if not link:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Kısa link bulunamadı.")

    browser_counts = Counter(click.browser for click in link.clicks)
    recent_clicks = [
        ClickEventResponse(
            id=click.id,
            clicked_at=click.clicked_at,
            browser=click.browser,
            user_agent=click.user_agent,
            ip_hash=click.ip_hash,
        )
        for click in link.clicks[:20]
    ]

    return LinkAnalyticsResponse(
        short_code=link.short_code,
        original_url=link.original_url,
        title=link.title,
        total_clicks=len(link.clicks),
        browser_breakdown=dict(browser_counts),
        recent_clicks=recent_clicks,
    )


@app.delete("/api/links/{short_code}", status_code=status.HTTP_204_NO_CONTENT, tags=["Link Yönetimi"])
def delete_link(short_code: str, db: Session = Depends(get_db)):
    """Belirli bir kisa linki ve ilgili tiklama kayitlarini siler."""
    link = db.scalar(select(ShortLink).where(ShortLink.short_code == short_code))
    if not link:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Kısa link bulunamadı.")
    db.delete(link)
    db.commit()


@app.post(
    "/api/reports/export",
    response_model=ReportFileInfo,
    status_code=status.HTTP_201_CREATED,
    tags=["Depolama & Raporlar"],
)
def create_csv_report(request: Request, db: Session = Depends(get_db)):
    """Tum tiklama analitiklerini CSV olarak diske (depolama alanina) kaydeder."""
    links = db.scalars(
        select(ShortLink).options(selectinload(ShortLink.clicks)).order_by(ShortLink.created_at.desc())
    ).all()
    file_path = export_analytics_csv(list(links))
    stat = file_path.stat()
    base_url = _build_base_url(request)
    return ReportFileInfo(
        filename=file_path.name,
        size_bytes=stat.st_size,
        created_at=datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc),
        download_url=f"{base_url}/api/reports/{file_path.name}",
    )


@app.get("/api/reports", response_model=list[ReportFileInfo], tags=["Depolama & Raporlar"])
def list_csv_reports(request: Request):
    """Depolama alaninda saklanan CSV raporlarini listeler."""
    base_url = _build_base_url(request)
    result: list[ReportFileInfo] = []
    for file_path in list_report_files():
        stat = file_path.stat()
        result.append(
            ReportFileInfo(
                filename=file_path.name,
                size_bytes=stat.st_size,
                created_at=datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc),
                download_url=f"{base_url}/api/reports/{file_path.name}",
            )
        )
    return result


@app.get("/api/reports/{filename}", tags=["Depolama & Raporlar"])
def download_csv_report(filename: str):
    """Depolama alanindaki bir CSV rapor dosyasini indirir."""
    file_path = resolve_report_path(filename)
    if not file_path:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Rapor dosyası bulunamadı.")
    return FileResponse(path=file_path, media_type="text/csv", filename=file_path.name)
