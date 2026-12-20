# CloudShort — Link Kısaltıcı & Tıklama Analitiği

**Ankara Üniversitesi — Yazılım Mühendisliği Bölümü**  
**YMH437 – Bulut Bilişim | Dönem Projesi**

CloudShort, aynı Python (FastAPI) web uygulamasının **AWS** üzerinde iki farklı bulut hizmet modelinde — **IaaS (AWS EC2 + EBS)** ve **PaaS (AWS Elastic Beanstalk)** — kurulması, yayımlanması ve sorumluluk paylaşımı açısından karşılaştırılması amacıyla geliştirilmiş bir URL kısaltma ve tıklama analitiği uygulamasıdır.

## Özellikler

- **URL Kısaltma & Yönlendirme:** Rastgele veya özel kısa kod ile link oluşturma ve HTTP `307` yönlendirmesi (`/r/{short_code}`).
- **Tıklama Analitiği:** Her tıklamada zaman damgası (UTC), tarayıcı bilgisi ve anonimleştirilmiş IP özetinin veritabanına kaydedilmesi (`/api/links/{short_code}/analytics`).
- **Depolama & CSV Raporlama:** Tüm link ve tıklama özetlerinin CSV dosyası olarak yapılandırılmış depolama dizinine (`STORAGE_DIR`) kaydedilmesi ve indirilmesi (`/api/reports/export`).
- **Ortam Farkındalığı (`/health`):** Uygulamanın çalıştığı bulut modeli (`Local`, `IaaS`, `PaaS`), sunucu adı (`hostname`), veritabanı motoru (`sqlite` / `postgresql`) ve depolama dizininin yazılabilirlik durumunun canlı olarak raporlanması.
- **Otomatik API Dokümantasyonu:** FastAPI Swagger arayüzü (`/docs`).

## Proje Yapısı

```text
├── app/
│   ├── config.py       # Ortam değişkenleri (DATABASE_URL, STORAGE_DIR, DEPLOYMENT_MODEL)
│   ├── database.py     # SQLAlchemy bağlantısı (Yerelde SQLite, Bulutta PostgreSQL)
│   ├── models.py       # ShortLink ve ClickEvent tabloları
│   ├── schemas.py      # Pydantic doğrulama ve yanıt şemaları
│   ├── storage.py      # CSV rapor üretimi ve depolama dizini yönetimi
│   └── main.py         # FastAPI rotaları ve web arayüzü
├── templates/
│   └── index.html      # Tek sayfalık web arayüzü
├── tests/
│   └── test_api.py     # Otomatik API uçtan uca testleri
├── Procfile            # AWS Elastic Beanstalk (PaaS) başlatma tanımı
├── requirements.txt    # Python bağımlılıkları
└── .env.example        # Örnek ortam değişkenleri
```

## Yerel Kurulum ve Çalıştırma

```powershell
# 1. Sanal ortam oluştur ve etkinleştir
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Bağımlılıkları kur
pip install -r requirements.txt

# 3. Uygulamayı başlat
uvicorn app.main:app --reload --port 8000
```

Uygulama açıldıktan sonra:
- Web Arayüzü: `http://127.0.0.1:8000`
- API Dokümantasyonu: `http://127.0.0.1:8000/docs`
- Sistem Sağlığı: `http://127.0.0.1:8000/health`

## Testleri Çalıştırma

```powershell
pytest -v
```

## Bulut Dağıtım Adresleri

- **Bölüm 1 — IaaS (AWS EC2 + EBS + PostgreSQL + Nginx):** *(Aşama 3'te eklenecek)*
- **Bölüm 2 — PaaS (AWS Elastic Beanstalk):** *(Aşama 4'te eklenecek)*
