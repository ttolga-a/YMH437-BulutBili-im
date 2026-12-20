import os
from pathlib import Path
import tempfile

# Testler ana veritabanina veya yerel storage klasorune dokunmasin
_test_dir = Path(tempfile.mkdtemp(prefix="cloudshort_test_"))
os.environ["DATABASE_URL"] = f"sqlite:///{(_test_dir / 'test.db').as_posix()}"
os.environ["STORAGE_DIR"] = str(_test_dir / "storage")
os.environ["DEPLOYMENT_MODEL"] = "Test"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


def test_full_link_analytics_and_storage_flow():
    with TestClient(app) as client:
        # 0. Ana sayfa HTML arayuzu
        home = client.get("/")
        assert home.status_code == 200
        assert "CloudShort" in home.text

        # 1. Saglik kontrolu
        health = client.get("/health")
        assert health.status_code == 200
        health_data = health.json()
        assert health_data["status"] == "ok"
        assert health_data["storage_writable"] is True

        # 2. Link kisaltma
        create_res = client.post(
            "/api/links",
            json={
                "original_url": "https://www.ankara.edu.tr/",
                "title": "Ankara Universitesi",
                "custom_code": "ankara",
            },
        )
        assert create_res.status_code == 201
        created = create_res.json()
        assert created["short_code"] == "ankara"
        assert created["click_count"] == 0

        # 2b. Ayni ozel kodla ikinci kayit 409 donmeli
        dup_res = client.post(
            "/api/links",
            json={
                "original_url": "https://www.ankara.edu.tr/",
                "custom_code": "ankara",
            },
        )
        assert dup_res.status_code == 409

        # 3. Yonlendirme ve tiklama kaydi
        redirect_res = client.get(
            "/r/ankara",
            headers={"User-Agent": "Mozilla/5.0 Chrome/125.0"},
            follow_redirects=False,
        )
        assert redirect_res.status_code == 307
        assert redirect_res.headers["location"] == "https://www.ankara.edu.tr/"

        # 4. Analitik kontrolu
        analytics_res = client.get("/api/links/ankara/analytics")
        assert analytics_res.status_code == 200
        analytics = analytics_res.json()
        assert analytics["total_clicks"] == 1
        assert analytics["browser_breakdown"]["Chrome"] == 1

        # 5. Depolama alanina CSV rapor uretimi ve indirme
        export_res = client.post("/api/reports/export")
        assert export_res.status_code == 201
        report_info = export_res.json()
        assert report_info["filename"].endswith(".csv")

        download_res = client.get(f"/api/reports/{report_info['filename']}")
        assert download_res.status_code == 200
        assert "ankara" in download_res.text

        # 6. Link silme
        del_res = client.delete("/api/links/ankara")
        assert del_res.status_code == 204
