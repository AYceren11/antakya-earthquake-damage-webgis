-- ============================================================================
-- BLM4559 UZAKTAN ALGILAMA - POSTGIS VERITABANI BASLATMA BETIGI
-- Hatay / Antakya Deprem Hasar Tespiti ve Acil Mudahale Koordinasyon Sistemi
-- ============================================================================

CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS postgis_raster;

-- 1. Binalar Tablosu (Sentinel-2 Zonal Analiz + OSM Taban Alanlari, UTM 36N)
CREATE TABLE IF NOT EXISTS tbl_antakya_binalar (
    id SERIAL PRIMARY KEY,
    osm_id VARCHAR(64) UNIQUE,
    bina_adi VARCHAR(150),
    bina_tipi VARCHAR(64),
    kat_sayisi VARCHAR(32),
    sokak_adi VARCHAR(150),
    delta_albedo DOUBLE PRECISION,
    delta_swir DOUBLE PRECISION,
    hasar_olasiligi DOUBLE PRECISION,
    hasar_sinifi VARCHAR(64),
    geom GEOMETRY(MultiPolygon, 32636) NOT NULL
);
CREATE INDEX IF NOT EXISTS sidx_tbl_binalar_geom ON tbl_antakya_binalar USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_tbl_binalar_sinif ON tbl_antakya_binalar (hasar_sinifi);

-- 2. Yol Agi Tablosu (OSM Karayolu Segmentleri, UTM 36N)
CREATE TABLE IF NOT EXISTS tbl_antakya_yollar (
    id SERIAL PRIMARY KEY,
    osm_id VARCHAR(64) UNIQUE,
    yol_adi VARCHAR(150),
    yol_tipi VARCHAR(64),
    oneway VARCHAR(16),
    yuzey VARCHAR(64),
    geom GEOMETRY(LineString, 32636) NOT NULL
);
CREATE INDEX IF NOT EXISTS sidx_tbl_yollar_geom ON tbl_antakya_yollar USING GIST (geom);

-- 3. Acil Mudahale ve Saglik Tesisleri (OSM + AFAD/Saglik Bak., UTM 36N)
CREATE TABLE IF NOT EXISTS tbl_acil_tesisler (
    id SERIAL PRIMARY KEY,
    tesis_id VARCHAR(64) UNIQUE,
    tesis_adi VARCHAR(200),
    tesis_turu VARCHAR(64),
    operator VARCHAR(150),
    geom GEOMETRY(Point, 32636) NOT NULL
);
CREATE INDEX IF NOT EXISTS sidx_tbl_tesisler_geom ON tbl_acil_tesisler USING GIST (geom);
