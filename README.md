# CloudShort — Link Kısaltıcı & Tıklama Analitiği

**Ankara Üniversitesi — Yazılım Mühendisliği Bölümü**  
**YMH437 – Bulut Bilişim | 2026-2027 Güz Dönemi Projesi**

CloudShort, aynı Python (**FastAPI**) web uygulamasının **Amazon Web Services (AWS)** üzerinde, aynı coğrafi bölgede (`Europe (Stockholm) — eu-north-1`) iki farklı bulut hizmet modelinde — **IaaS (AWS EC2 + EBS)** ve **PaaS (AWS Elastic Beanstalk)** — kurulması, yayımlanması ve sorumluluk paylaşımı açısından karşılaştırılması amacıyla geliştirilmiş bir URL kısaltma ve tıklama analitiği uygulamasıdır.

---

## Canlı Erişim Adresleri

| Model | Sağlayıcı & Hizmet | Bölge | Canlı Erişim Adresi | API Dokümantasyonu | Sağlık Kontrolü |
| --- | --- | --- | --- | --- | --- |
| **Bölüm 1 — IaaS** | AWS EC2 + Ek EBS + PostgreSQL + Nginx | `eu-north-1` | `http://13.60.26.101` | `/docs` | `/health` |
| **Bölüm 2 — PaaS** | AWS Elastic Beanstalk (Python 3.12 AL2023) | `eu-north-1` | `http://cloudshort-paas-env.eba-7qe2zjup.eu-north-1.elasticbeanstalk.com` | `/docs` | `/health` |

---

## Uygulama Özellikleri

- **URL Kısaltma & Yönlendirme:** Rastgele veya özel kısa kod ile link oluşturma (`POST /api/links`) ve HTTP `307` yönlendirmesi (`GET /r/{short_code}`).
- **Tıklama Analitiği:** Her tıklamada zaman damgası (UTC), tarayıcı tespiti ve SHA-256 ile anonimleştirilmiş IP özetinin veritabanına kaydedilmesi (`GET /api/links/{short_code}/analytics`).
- **Depolama & CSV Raporlama:** Tüm linklerin ve tıklama özetlerinin CSV raporu olarak yapılandırılmış depolama dizinine (`STORAGE_DIR`) kaydedilmesi ve indirilmesi (`POST /api/reports/export`, `GET /api/reports`).
- **Ortam Farkındalığı (`/health`):** Uygulamanın çalıştığı bulut hizmet modelini (`IaaS` / `PaaS` / `Local`), sunucu adını (`hostname`), veritabanı motorunu ve depolama dizininin yazılabilirliğini canlı JSON yanıtı olarak döner.
- **Minimal Arayüz & Swagger UI:** Siyah-mor Roboto Mono temalı tek sayfalık arayüz (`/`) ve etkileşimli OpenAPI dokümantasyonu (`/docs`).

---

## Mimari Genel Bakış

```mermaid
flowchart LR
    User["Kullanıcı / Tarayıcı"]

    subgraph IAAS["Bölüm 1: IaaS (AWS EC2 - eu-north-1)"]
        N1["Nginx (Elle Kurulum)<br/>Port 80 -> 127.0.0.1:8000"]
        A1["Uvicorn + FastAPI<br/>(systemd: cloudshort.service)"]
        DB1[("PostgreSQL 16<br/>(Elle Kurulum)")]
        EBS1[("Ek EBS Diski 5 GiB gp3<br/>/mnt/cloudshort-storage")]
        N1 --> A1
        A1 --> DB1
        A1 --> EBS1
    end

    subgraph PAAS["Bölüm 2: PaaS (AWS Elastic Beanstalk - eu-north-1)"]
        N2["Yönetilen Nginx Proxy<br/>Port 80 -> 127.0.0.1:8000"]
        A2["Yönetilen Python 3.12 AL2023<br/>(Procfile -> web.service)"]
        DB2[("SQLite / Opsiyonel RDS<br/>(/tmp/cloudshort.db)")]
        ST2[("Platform Depolaması<br/>/tmp/cloudshort-storage")]
        N2 --> A2
        A2 --> DB2
        A2 --> ST2
    end

    User -->|"http://13.60.26.101"| N1
    User -->|"http://*.elasticbeanstalk.com"| N2
```

---

## Bölüm 1 — IaaS Altyapısı (AWS EC2 + EBS)

### Kaynak Seçimleri ve Uygulama İhtiyacıyla İlişkisi

- **Sağlayıcı ve Bölge:** AWS — `Europe (Stockholm) / eu-north-1` (Türkiye'ye yakın Avrupa bölgesi, düşük gecikme ve yüksek maliyet verimliliği).
- **Sanal Sunucu (`t3.micro` — 2 vCPU, 1 GiB RAM):** URL kısaltma ve yönlendirme işlemi CPU-yoğun değil, hafif ağ ve veritabanı I/O odaklı bir iş yüküdür. Giriş seviyesi `t3.micro` bu yükü rahatlıkla taşırken maliyeti en düşük düzeyde tutar.
- **Depolama Alanı (Çift Disk Mimarisi):**
  - **Root Volume (`8 GiB gp3`):** Ubuntu işletim sistemi, Python paketleri, PostgreSQL ve Nginx yazılımları için.
  - **Ek EBS Volume (`5 GiB gp3`, `/dev/nvme1n1`):** `ext4` dosya sistemiyle formatlanıp `/mnt/cloudshort-storage` dizinine bağlandı ve `/etc/fstab` içine UUID ile kalıcı hale getirildi. Üretilen CSV raporlarının işletim sistemi diskinden bağımsız tutulması sayesinde veri büyümesi işletim sistemini kilitlemez ve disk gerektiğinde başka bir sunucuya taşınabilir.
- **Güvenlik Grubu (Firewall):** Yalnızca yönetim için `TCP 22 (SSH)` ve dış erişim için `TCP 80 (HTTP)` portları açıldı; PostgreSQL (`5432`) ve Uvicorn (`8000`) yalnızca `127.0.0.1` üzerinde bırakıldı.

### Sunucuda Elle Kurulan Yazılım Yığını

- **İşletim Sistemi:** Ubuntu Server 24.04 LTS
- **Çalışma Zamanı:** Python 3 (`python3-venv`, `pip`)
- **Uygulama & ASGI Sunucusu:** FastAPI + Uvicorn (`systemd` üzerinde `cloudshort.service`)
- **Web Sunucusu (Ters Vekil):** Nginx (`80 → 127.0.0.1:8000`)
- **Veritabanı:** PostgreSQL (`cloudshort` veritabanı ve `cloudshort` kullanıcısı)

---

## Bölüm 2 — PaaS Altyapısı (AWS Elastic Beanstalk)

- **Sağlayıcı ve Platform:** AWS Elastic Beanstalk — `Python 3.12 running on 64bit Amazon Linux 2023 (v4.15.2)` (`Web server environment`, `Single instance`).
- **Dağıtım Yöntemi:** Proje kodu yalnızca çalışma dosyalarını içerecek şekilde (`Procfile`, `requirements.txt`, `app/`, `templates/`) paketlenip konsoldan yüklendi.
- **Platformun Otomatik Sağladığı Bileşenler:**
  - `requirements.txt` üzerinden izole Python 3.12 sanal ortam kurulumu,
  - `Procfile` (`web: uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1`) okunarak otomatik `web.service` süreç yönetimi,
  - Yönetilen **Nginx** ters vekil sunucusu (`80 → 8000`),
  - Hazır DNS erişim adresi (`*.eu-north-1.elasticbeanstalk.com`),
  - Gelişmiş sağlık izleme (`Enhanced Health Reporting`), konsoldan tek tıkla log inceleme (`Logs → Last 100 lines`) ve `Upload and deploy` ile SSH olmadan sürüm güncelleme.
- **Ortam Yapılandırması:** Sunucuya `.env` dosyası yazmak yerine Elastic Beanstalk konsolundaki **Environment properties** panelinden (`DEPLOYMENT_MODEL`, `APP_ENV_NOTE`, `STORAGE_DIR`, `DATABASE_URL`) tanımlandı.

---

## IaaS ve PaaS Deneyimlerinin Karşılaştırması

### 1. Sorumluluk Paylaşımı (Ekip vs. Bulut Sağlayıcısı)

| Süreç / Bileşen | IaaS (AWS EC2 + EBS) | PaaS (AWS Elastic Beanstalk) |
| --- | --- | --- |
| Fiziksel donanım, ağ, sanallaştırma | AWS | AWS |
| Sanal sunucu ve güvenlik grubu oluşturma | **Ekip** (elle) | **AWS** (otomatik) |
| İşletim sistemi güncellemeleri (`apt upgrade`) | **Ekip** | **AWS** (yönetilen platform) |
| Ek depolama formatlama ve bağlama (`mkfs`, `mount`, `fstab`) | **Ekip** | **AWS** (platform depolaması / yönetilen servis) |
| Python çalışma zamanı ve `venv` kurulumu | **Ekip** | **AWS** (`requirements.txt` ile otomatik) |
| Web sunucusu (Nginx) yapılandırması | **Ekip** (`/etc/nginx/sites-available`) | **AWS** (yerleşik Nginx proxy) |
| Süreç yönetimi (`systemd` servisi) | **Ekip** (`cloudshort.service`) | **AWS** (`Procfile` → `web.service`) |
| Veritabanı kurulumu ve kullanıcı yönetimi | **Ekip** (`PostgreSQL` elle) | **Ekip / AWS** (konsoldan tek tıkla RDS bağlanabilir) |
| Uygulama kodu ve ortam değişkenleri | **Ekip** | **Ekip** |

### 2. Somut Uygulama Deneyimi Farkları

- **Nginx & Süreç Yönetimi:** IaaS bölümünde `nginx` paketini kurup `proxy_pass` dosyasını ve `cloudshort.service` `systemd` tanımını elle yazdık. PaaS bölümünde ise yalnızca 1 satırlık `Procfile` verdik; Elastic Beanstalk hem `web.service`'i hem de Nginx ters vekilini kendisi oluşturdu.
- **Sürüm Güncelleme:** Tasarımı güncellediğimizde IaaS'ta SSH ile sunucuya girip `git pull && sudo systemctl restart cloudshort` komutunu çalıştırdık. PaaS'ta ise SSH kullanmadan yalnızca **`Upload and deploy`** ile yeni sürümü (`v2`) saniyeler içinde devreye aldık.
- **Hata Ayıklama ve Loglama:** PaaS'ta ilk denemede `Procfile` portunun (`5000`) Nginx'in beklediği varsayılan portla (`8000`) uyuşmaması sonucu `502 Bad Gateway` aldık. IaaS'ta `journalctl` için SSH bağlantısı gerekirken, PaaS'ta konsoldan **`Logs → Request logs → Last 100 lines`** ile tek tıkla `/var/log/nginx/error.log` ve `/var/log/web.stdout.log` çıktılarına ulaşıp sorunu anında çözdük.
- **Kontrol vs. Hız Dengesi:** IaaS, ek EBS diskini istediğimiz gibi bölümleme ve tam Linux kök erişimi gibi konularda maksimum esneklik sunarken operasyonel yükü artırır. PaaS ise geliştiricinin yalnızca uygulama koduna odaklanmasını sağlayarak kurulum ve bakım süresini ciddi ölçüde kısaltır.

---

## Proje Yapısı

```text
├── app/
│   ├── config.py       # Ortam değişkenleri (DATABASE_URL, AWS RDS otomatik algılama, STORAGE_DIR)
│   ├── database.py     # SQLAlchemy bağlantısı (SQLite / PostgreSQL / RDS TLS)
│   ├── models.py       # ShortLink ve ClickEvent tabloları
│   ├── schemas.py      # Pydantic istek/yanıt şemaları
│   ├── storage.py      # CSV rapor üretimi ve depolama dizini yönetimi
│   └── main.py         # FastAPI rotaları, yönlendirme (/r/{code}) ve web arayüzü
├── templates/
│   └── index.html      # Siyah-mor Roboto Mono tek sayfalık web arayüzü
├── tests/
│   └── test_api.py     # Uçtan uca otomatik API testleri
├── Procfile            # AWS Elastic Beanstalk (PaaS) başlatma tanımı
├── requirements.txt    # Python bağımlılıkları
└── .env.example        # Örnek ortam değişkenleri
```

## Yerel Kurulum ve Test

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pytest -v
uvicorn app.main:app --reload --port 8000
```
