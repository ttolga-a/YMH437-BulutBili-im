import csv
from datetime import datetime, timezone
from pathlib import Path

from app.config import settings
from app.models import ShortLink


def ensure_storage_dir() -> Path:
    """Depolama dizininin var oldugundan emin olur."""
    settings.STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    return settings.STORAGE_DIR


def is_storage_writable() -> bool:
    """Depolama dizinine yazma yetkisi olup olmadigini test eder."""
    try:
        storage_dir = ensure_storage_dir()
        probe_file = storage_dir / ".write_probe"
        probe_file.write_text("ok", encoding="utf-8")
        probe_file.unlink(missing_ok=True)
        return True
    except OSError:
        return False


def export_analytics_csv(links: list[ShortLink]) -> Path:
    """
    Tum kisaltilmis linklerin ve tiklama sayilarinin CSV raporunu olusturur
    ve yapilandirilan depolama alanina (IaaS'ta ek EBS diski) kaydeder.
    """
    storage_dir = ensure_storage_dir()
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    filename = f"cloudshort_rapor_{timestamp}.csv"
    file_path = storage_dir / filename

    with file_path.open("w", newline="", encoding="utf-8-sig") as csv_file:
        writer = csv.writer(csv_file)
        writer.writerow(["short_code", "title", "original_url", "created_at_utc", "total_clicks", "last_click_utc"])
        for link in links:
            last_click = link.clicks[0].clicked_at.isoformat() if link.clicks else "-"
            writer.writerow(
                [
                    link.short_code,
                    link.title or "",
                    link.original_url,
                    link.created_at.isoformat(),
                    len(link.clicks),
                    last_click,
                ]
            )

    return file_path


def list_report_files() -> list[Path]:
    """Depolama dizinindeki CSV rapor dosyalarini yeniden eskiye siralar."""
    storage_dir = ensure_storage_dir()
    files = [p for p in storage_dir.glob("*.csv") if p.is_file()]
    files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return files


def resolve_report_path(filename: str) -> Path | None:
    """Path traversal guvenlik kontrolu yaparak rapor dosya yolunu cozer."""
    safe_name = Path(filename).name
    if safe_name != filename or not safe_name.endswith(".csv"):
        return None
    candidate = (ensure_storage_dir() / safe_name).resolve()
    if candidate.parent != ensure_storage_dir().resolve() or not candidate.is_file():
        return None
    return candidate
