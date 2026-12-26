# Hatay / Antakya Deprem Hasar Tespiti ve Acil Müdahale Web GIS Portalı

![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![PostGIS](https://img.shields.io/badge/PostGIS-3.4-336791?logo=postgresql&logoColor=white)
![GeoServer](https://img.shields.io/badge/GeoServer-2.25.2-0092C8)
![Flask](https://img.shields.io/badge/Flask-REST_API-000000?logo=flask&logoColor=white)
![Leaflet](https://img.shields.io/badge/Leaflet-1.9-199900?logo=leaflet&logoColor=white)
![Docker](https://img.shields.io/badge/Docker_Compose-Ready-2496ED?logo=docker&logoColor=white)

**6 Şubat 2023 Kahramanmaraş depremleri** sonrasında Hatay / Antakya Merkez için geliştirilmiş, **%100 açık kaynaklı** uçtan uca uzaktan algılama ve mekânsal analiz Web GIS sistemidir.

Çok sensörlü uydu değişim tespiti (**Sentinel-2 L2A + 0.3 m Esri Wayback VHR**), gerçek zamanlı **PostGIS** mekânsal SQL analizleri (**12 m moloz tamponu, kapanan yollar, K-NN en yakın acil tesis tahliye mesafesi, DBSCAN arama-kurtarma sektörleri**) ve **GeoServer OGC WMS/WFS** servislerini canlı bir **Leaflet.js** karar destek portalında birleştirir.

---

## Arayüz Görüntüleri

### Canlı Web GIS Karar Destek Portalı (Antakya Merkez)
Canlı PostGIS KPI özet kartları, GeoServer dinamik `CQL_FILTER` hasar süzme paneli, çoklu uydu/altlık seçici ve `21.499` bina üzerinde renk kodlu hasar sınıflandırması:

![Canlı Web GIS Portalı Genel Görünüm](docs/screenshots/portal_overview.png)

### Mahalle Ölçeğinde Çok Sensörlü Hasar Tespiti (Cebrail & Antakya Merkez)
0.3 m deprem sonrası uydu görüntüsü üzerinde **Ağır Hasarlı / Yıkık (kırmızı)**, **Kısmi Hasarlı (turuncu)** ve **Hasarsız (yeşil)** yapıların doğrulaması ve acil müdahale tesisleri:

![Cebrail ve Antakya Merkez Detaylı Hasar Haritası](docs/screenshots/damage_detail_cebrail.png)

---

## Temel Bulgular (Antakya Merkez — ~4.0 km × 3.8 km)

| Metrik | Değer | Yöntem |
|---|---|---|
| **Analiz Edilen Toplam Bina** | `21.499` | OSM (`15.743`) + Microsoft Global ML Footprints (`+5.756`) |
| **Ağır Hasarlı / Yıkık** | `5.272` (`%24.5`) | Çok Sensörlü Füzyon Skoru `≥ %45` |
| **Kısmi Hasarlı** | `4.490` (`%20.9`) | Çok Sensörlü Füzyon Skoru `%30 – %45` |
| **Hasarsız / Az Hasarlı** | `11.737` (`%54.6`) | Çok Sensörlü Füzyon Skoru `< %30` |
| **Molozla Kapanan Yol Ağı** | `1.446 / 2.016` (`284.59 km`) | PostGIS `ST_Buffer(12m)` × `ST_Intersects` |
| **Ort. En Yakın Acil Tesis Mesafesi** | `262.5 m` | PostGIS `CROSS JOIN LATERAL` + GIST K-NN (`<->`) |
| **Öncelikli Arama-Kurtarma Sektörü** | `22` Sektör | PostGIS `ST_ClusterDBSCAN(eps=75m, minpoints=25)` |
| **Bağımsız HOTOSM Doğrulaması** | `624 / 795` (**`%78.5`**) | Gönüllü saha yıkım etiketlerine karşı yakalama oranı |

---

## Sistem Mimarisi

```text
[1. Açık Veri Kaynakları]
  Sentinel-2 L2A (AWS COG) + 0.3m Esri Wayback + OpenStreetMap API + Microsoft ML Footprints
          │
          ▼
[2. Python Analiz Hattı]  (scripts/expand_antakya_aoi.py → pipeline_01_spectral_and_load_postgis.py)
  Medyan/MAD Radyometrik Normalizasyon → ΔAlbedo / ΔSWIR / 6-Bant CVA + Paralaks-Dayanıklı VHR
          │
          ▼
[3. PostgreSQL 16 + PostGIS 3.4 (Docker :5433)]  (sql/init_postgis.sql + postgis_spatial_analysis.sql)
  EPSG:32636 (UTM 36N) + GIST İndeks → ST_Buffer(12m) → ST_Intersects → K-NN (<->) → ST_ClusterDBSCAN
          │                                                    │
          ▼                                                    ▼
[4. GeoServer 2.25.2 (Docker :8080)]                   [5a. Flask REST API (:5050)]
  5 Vektör WMS/WFS + 5 Raster WMS + 6 SLD               /api/health, /api/stats, /api/identify, /api/search
          │                                                    │
          └──────────────────────────┬─────────────────────────┘
                                     ▼
                    [5b. Leaflet.js Canlı Web GIS Portalı (app/static/index.html)]
```

---

## Kullanılan Açık Veri Kaynakları

| Veri Katmanı | Kaynak | Kapsam / Çözünürlük |
|---|---|---|
| **Multispektral Uydu (Öncesi / Sonrası)** | ESA Copernicus Sentinel-2 L2A (AWS COG Arşivi) | `25 Oca 2023` & `9 Şub 2023` — 10 m (`B02,B03,B04,B08,TCI`) & 20 m (`B11,B12`) |
| **Yüksek Çözünürlüklü Uydu (VHR)** | Esri World Imagery Wayback (`11475` / `37965`) | 0.3 m öncesi/sonrası görsel doğrulama & yapısal değişim |
| **Bina, Yol & Acil Tesis Vektörleri** | OpenStreetMap API v0.6 | `15.743` bina (`destroyed:building` dahil), `2.016` yol, `77` acil tesis |
| **Eksik Bina Ayak İzleri** | Microsoft Global ML Building Footprints (`QuadKey 122112011`) | OSM'de bulunmayan `+5.756` ek yapı poligonu |

---

## Analiz Yöntemi

### 1. Çok Sensörlü Hasar Skorlama
1. **Radyometrik Normalizasyon:** Deprem öncesi ve sonrası görüntüler arasındaki atmosferik pus ve güneş açısı farkını gidermek için bant bazında **Medyan / MAD** normalizasyonu uygulanır.
2. **Sentinel-2 Spektral Değişim (`%25` ağırlık):**
   - Geniş Bant Albedo: `Albedo = 0.356·B2 + 0.130·B4 + 0.373·B8 + 0.085·B11 + 0.072·B12`
   - `ΔAlbedo`, `ΔSWIR (B11–B12)` ve 6-bant Değişim Vektör Büyüklüğü (**CVA**) her bina poligonu içinde vektörize zonal istatistikle hesaplanır.
3. **Paralaks-Dayanıklı 0.3 m VHR Yapısal Değişim (`%75` ağırlık):**
   - Off-nadir uydu bakış açısı kaynaklı bina eğilmesi (paralaks) yanlış pozitiflerini engellemek için çatı kenar yoğunluğu kaybı (**Sobel edge loss**, `%36`), poligon ortalama RGB kayması (`%30`), `3×3` yumuşatılmış renk farkı (`%22`) ve parlaklık artışı (`%12`) birleştirilir.
4. **Füzyon ve Sınıflandırma:** `Final Skor = 0.75 · VHR + 0.25 · S2` (`≥ %45` Ağır Hasarlı/Yıkık, `%30–%45` Kısmi Hasarlı, `< %30` Hasarsız).

### 2. PostGIS Mekânsal SQL Analizleri ([sql/postgis_spatial_analysis.sql](sql/postgis_spatial_analysis.sql))
Tüm geometrik hesaplamalar metre tabanlı **UTM Zone 36N (`EPSG:32636`)** projeksiyonunda **GIST** indeksleri ve **Materialized View**'lar ile gerçekleştirilir:
- `ST_Buffer(geom, 12.0)` → Yıkık yapılar etrafında 12 m çökme molozu etki tamponları
- `ST_Intersects` & `ST_Length` → Moloz tamponuyla kesişen kapalı yol segmentleri ve uzunlukları
- `CROSS JOIN LATERAL ... ORDER BY b.geom <-> t.geom LIMIT 1` → Her bina için en yakın acil tesis ve tahliye mesafesi (K-NN)
- `ST_ClusterDBSCAN(eps := 75, minpoints := 25)` & `ST_ConvexHull` → Öncelikli arama-kurtarma operasyon sektörleri

---

## Web GIS Portalı Özellikleri

- **Öncesi / Sonrası Perde (Swipe) Aracı:** `0.3m VHR`, `Sentinel-2 RGB` ve `Sentinel-2 SWIR` katmanları arasında etkileşimli kaydırma
- **Dinamik GeoServer WMS `CQL_FILTER`:** Hasar sınıflarını sunucu tarafında anlık süzme
- **Tıklayarak Canlı PostGIS Sorgulama (`/api/identify`):** Bina hasar skoru, `ΔAlbedo`, `ΔSWIR` ve en yakın hastaneye kesikli **K-NN tahliye rotası** çizimi
- **Canlı Bina / Sokak Arama (`/api/search`):** PostGIS üzerinde anlık arama ve haritada odaklanma
- **Operasyonel Sektör Hızlı Odaklama:** 22 DBSCAN yıkım odağına tek tıkla uçuş
- **Şeffaf Raster Katman Kontrolü:** `ΔAlbedo` ısı haritası opaklık kaydırıcısı ve `12 m Moloz Tamponları` aç/kapa kontrolü

---

## Kurulum ve Çalıştırma

### Gereksinimler
- **Docker Desktop** (Docker Compose v2)
- **Python 3.11+**

### 1. Bağımlılıkları Yükleyin
```powershell
pip install -r requirements.txt
```

### 2. Ham Verileri İndirin (İlk Kurulumda Bir Kez)
Sentinel-2 L2A (AWS COG), OpenStreetMap ve Microsoft Global ML Building Footprints verilerini otomatik olarak indirip hazırlar:
```powershell
python scripts\expand_antakya_aoi.py
```

### 3. Tüm Sistemi Tek Komutla Başlatın
Docker Desktop açıkken:
```powershell
.\run_project.ps1
```
Bu komut sırasıyla:
1. `docker compose up -d` ile **PostGIS (`5433`)** ve **GeoServer (`8080`)** konteynerlerini başlatır.
2. `scripts/pipeline_01_spectral_and_load_postgis.py` ile hasar analizini çalıştırıp PostGIS'e yükler ve mekânsal SQL analizlerini yürütür.
3. `scripts/pipeline_02_publish_geoserver.py` ile GeoServer workspace, DataStore, 6 SLD stil, 5 vektör (WMS/WFS) ve 5 raster (WMS) katmanını otomatik yayınlar.
4. `app/server.py` ile canlı Web GIS portalını **`http://localhost:5050`** adresinde ayağa kaldırır.

> **Sonraki Çalıştırmalar:** Veriler Docker volume'larında kalıcı olarak saklandığı için sonraki açılışlarda yalnızca `docker compose up -d` ve `python app\server.py` çalıştırmanız yeterlidir.

### Servis Adresleri
- **Canlı Web GIS Portalı:** `http://localhost:5050`
- **GeoServer Yönetim Paneli:** `http://localhost:8080/geoserver/web/` (`admin` / `geoserver`)
- **OGC WMS GetCapabilities:** `http://localhost:8080/geoserver/antakya_gis/wms?service=WMS&version=1.3.0&request=GetCapabilities`
- **PostGIS:** `localhost:5433` — Veritabanı: `antakya_gis` (`gis_admin` / `antakya2023`)

---

## Proje Dizin Yapısı

```text
├── app/
│   ├── server.py                              # Flask REST API & PostGIS sorgu servisi (:5050)
│   └── static/index.html                      # Leaflet.js Web GIS karar destek arayüzü
├── data/processed/
│   └── *.sld                                  # GeoServer SLD harita stil dosyaları (6 adet)
├── docs/screenshots/                          # Portal arayüz görüntüleri
├── scripts/
│   ├── expand_antakya_aoi.py                  # Sentinel-2, OSM & Microsoft ML veri edinimi
│   ├── pipeline_01_spectral_and_load_postgis.py # Çok sensörlü hasar tespiti & PostGIS yükleyici
│   └── pipeline_02_publish_geoserver.py       # GeoServer REST API otomatik yayınlayıcı
├── sql/
│   ├── init_postgis.sql                       # PostGIS tablo & GIST indeks şeması
│   └── postgis_spatial_analysis.sql           # ST_Buffer, ST_Intersects, K-NN, DBSCAN SQL
├── docker-compose.yml                         # PostgreSQL 16/PostGIS 3.4 + GeoServer 2.25.2
├── requirements.txt                           # Python bağımlılıkları
└── run_project.ps1                            # Tek komutla uçtan uca başlatıcı
```

---

## Geliştirici
**Ayşe Ceren Şenel** — Ankara Üniversitesi Bilgisayar Mühendisliği
