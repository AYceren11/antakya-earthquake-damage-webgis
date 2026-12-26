# =============================================================================
# BLM4559 UZAKTAN ALGILAMA - TEK KOMUTLA UCTAN UCA PROJE BASLATICI
# Kullanim: .\run_project.ps1
# =============================================================================

Write-Host "=== 1. Docker Compose (PostgreSQL 16/PostGIS 3.4 + GeoServer) baslatiliyor ===" -ForegroundColor Cyan
docker compose up -d
if ($LASTEXITCODE -ne 0) {
    Write-Host "HATA: Docker Compose baslatilamadi. Docker Desktop'in acik oldugundan emin olun." -ForegroundColor Red
    exit 1
}

Write-Host "`n=== 2. Sentinel-2 Spektral Analiz + Gercek PostGIS Veri Yukleme & SQL Analizi ===" -ForegroundColor Cyan
python scripts\pipeline_01_spectral_and_load_postgis.py
if ($LASTEXITCODE -ne 0) {
    Write-Host "HATA: PostGIS veri yukleme hattinda sorun olustu." -ForegroundColor Red
    exit 1
}

Write-Host "`n=== 3. GeoServer OGC WMS/WFS Katmanlari ve SLD Stilleri Yayinlaniyor ===" -ForegroundColor Cyan
python scripts\pipeline_02_publish_geoserver.py
if ($LASTEXITCODE -ne 0) {
    Write-Host "HATA: GeoServer yayinlama hattinda sorun olustu." -ForegroundColor Red
    exit 1
}

Write-Host "`n=== 4. Canli Web GIS Portali Baslatiliyor (http://localhost:5050) ===" -ForegroundColor Green
Write-Host "    GeoServer Paneli: http://localhost:8080/geoserver (admin / geoserver)" -ForegroundColor Yellow
Write-Host "    PostGIS Baglanti: localhost:5433 / db: antakya_gis (gis_admin / antakya2023)" -ForegroundColor Yellow
python app\server.py
