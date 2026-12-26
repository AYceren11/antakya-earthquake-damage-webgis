-- ========================================================================================
-- PROJE: Optik Uydu Yansima Degisimi ve PostGIS Mekansal Analizi ile Deprem Sonrasi Hasar Tespiti
-- CALISMA ALANI: Hatay / Antakya Merkez (6 Subat 2023 Depremleri)
-- GERCEK POSTGRESQL 16 + POSTGIS 3.4 MEKANSAL ANALIZ VE GEOSERVER KATMAN GORUNUMLERI
-- ========================================================================================

-- Eski gorunum ve materialized view'lari temizle (yeniden calistirilabilir / idempotent)
DROP VIEW IF EXISTS v_gs_binalar CASCADE;
DROP VIEW IF EXISTS v_gs_moloz_tampon CASCADE;
DROP VIEW IF EXISTS v_gs_yollar CASCADE;
DROP VIEW IF EXISTS v_gs_acil_tesisler CASCADE;
DROP VIEW IF EXISTS v_gs_operasyonel_sektorler CASCADE;

DROP MATERIALIZED VIEW IF EXISTS mv_operasyonel_sektorler CASCADE;
DROP MATERIALIZED VIEW IF EXISTS mv_bina_acil_sevk CASCADE;
DROP MATERIALIZED VIEW IF EXISTS mv_yol_durumu CASCADE;
DROP MATERIALIZED VIEW IF EXISTS mv_moloz_tampon_12m CASCADE;

-- ========================================================================================
-- 1. ANALIZ A: 12 METRELIK MOLOZ VE COKME ETKI ALANI (ST_Buffer - EPSG:32636 Metre)
-- ========================================================================================
CREATE MATERIALIZED VIEW mv_moloz_tampon_12m AS
SELECT
    id,
    osm_id,
    bina_adi,
    hasar_olasiligi,
    ST_Multi(ST_Buffer(geom, 12.0))::geometry(MultiPolygon, 32636) AS geom
FROM tbl_antakya_binalar
WHERE hasar_sinifi = 'Ağır Hasarlı / Yıkık';

CREATE INDEX sidx_mv_moloz_tampon_geom ON mv_moloz_tampon_12m USING GIST (geom);

-- ========================================================================================
-- 2. ANALIZ B: MOLOZ NEDENIYLE TIKANAN YOLLARIN TESPITI (ST_Intersects & ST_Length)
-- ========================================================================================
CREATE MATERIALIZED VIEW mv_yol_durumu AS
SELECT
    y.id,
    y.osm_id,
    y.yol_adi,
    y.yol_tipi,
    y.oneway,
    ROUND(ST_Length(y.geom)::numeric, 1)::double precision AS uzunluk_m,
    CASE
        WHEN EXISTS (
            SELECT 1
            FROM mv_moloz_tampon_12m m
            WHERE ST_Intersects(y.geom, m.geom)
        ) THEN TRUE
        ELSE FALSE
    END AS kapali_mi,
    CASE
        WHEN EXISTS (
            SELECT 1
            FROM mv_moloz_tampon_12m m
            WHERE ST_Intersects(y.geom, m.geom)
        ) THEN 'MOLOZ NEDENİYLE KAPALI'
        ELSE 'ULAŞIMA AÇIK'
    END AS status,
    y.geom::geometry(LineString, 32636) AS geom
FROM tbl_antakya_yollar y;

CREATE INDEX sidx_mv_yol_durumu_geom ON mv_yol_durumu USING GIST (geom);

-- ========================================================================================
-- 3. ANALIZ C: EN YAKIN ACIL SAGLIK / ITFAIYE TESISI VE TAHLIYE MESAFESI (K-NN <-> & ST_Distance)
-- ========================================================================================
CREATE MATERIALIZED VIEW mv_bina_acil_sevk AS
SELECT
    b.id,
    b.osm_id,
    b.bina_adi,
    b.bina_tipi,
    b.kat_sayisi,
    b.sokak_adi,
    b.delta_albedo,
    b.delta_swir,
    b.hasar_olasiligi,
    b.hasar_sinifi,
    t.tesis_id AS en_yakin_tesis_id,
    t.tesis_adi AS en_yakin_tesis,
    t.tesis_turu AS en_yakin_tesis_turu,
    ROUND(ST_Distance(ST_Centroid(b.geom), t.geom)::numeric, 1)::double precision AS tahliye_mesafe_m,
    ST_X(ST_Transform(t.geom, 4326))::double precision AS tesis_lon,
    ST_Y(ST_Transform(t.geom, 4326))::double precision AS tesis_lat,
    b.geom::geometry(MultiPolygon, 32636) AS geom
FROM tbl_antakya_binalar b
CROSS JOIN LATERAL (
    SELECT tesis_id, tesis_adi, tesis_turu, geom
    FROM tbl_acil_tesisler
    ORDER BY b.geom <-> geom
    LIMIT 1
) t;

CREATE INDEX sidx_mv_bina_sevk_geom ON mv_bina_acil_sevk USING GIST (geom);
CREATE INDEX idx_mv_bina_sevk_sinif ON mv_bina_acil_sevk (hasar_sinifi);

-- ========================================================================================
-- 4. ANALIZ D: ONCELIKLI ARAMA-KURTARMA SEKTORLERI (ST_ClusterDBSCAN & ST_ConvexHull)
-- ========================================================================================
CREATE MATERIALIZED VIEW mv_operasyonel_sektorler AS
WITH kumeleme AS (
    SELECT
        id,
        ST_ClusterDBSCAN(ST_Centroid(geom), eps := 75.0, minpoints := 25) OVER () AS cluster_id,
        ST_Centroid(geom) AS merkez_nokta
    FROM tbl_antakya_binalar
    WHERE hasar_sinifi = 'Ağır Hasarlı / Yıkık'
)
SELECT
    (cluster_id + 1)::integer AS id,
    cluster_id::integer AS cluster_id,
    ('Operasyonel Sektör ' || CHR(65 + cluster_id))::varchar(64) AS sektor_adi,
    'YÜKSEK ÖNCELİKLİ ARAMA-KURTARMA SEKTÖRÜ'::varchar(80) AS oncelik_seviyesi,
    COUNT(id)::integer AS enkaz_bina_sayisi,
    ST_Multi(ST_Buffer(ST_ConvexHull(ST_Collect(merkez_nokta)), 25.0))::geometry(MultiPolygon, 32636) AS geom
FROM kumeleme
WHERE cluster_id IS NOT NULL
GROUP BY cluster_id
ORDER BY enkaz_bina_sayisi DESC;

CREATE INDEX sidx_mv_sektorler_geom ON mv_operasyonel_sektorler USING GIST (geom);

-- ========================================================================================
-- 5. GEOSERVER OGC WMS / WFS YAYIN GORUNUMLERI (WGS84 - EPSG:4326)
-- ========================================================================================

CREATE OR REPLACE VIEW v_gs_binalar AS
SELECT
    id,
    osm_id,
    bina_adi,
    bina_tipi,
    kat_sayisi,
    sokak_adi,
    delta_albedo,
    delta_swir,
    hasar_olasiligi,
    hasar_sinifi,
    en_yakin_tesis,
    en_yakin_tesis_turu,
    tahliye_mesafe_m,
    tesis_lon,
    tesis_lat,
    ST_Transform(geom, 4326)::geometry(MultiPolygon, 4326) AS geom
FROM mv_bina_acil_sevk;

CREATE OR REPLACE VIEW v_gs_moloz_tampon AS
SELECT
    id,
    osm_id,
    bina_adi,
    hasar_olasiligi,
    '12m Moloz ve Çökme Etki Alanı'::varchar(64) AS aciklama,
    ST_Transform(geom, 4326)::geometry(MultiPolygon, 4326) AS geom
FROM mv_moloz_tampon_12m;

CREATE OR REPLACE VIEW v_gs_yollar AS
SELECT
    id,
    osm_id,
    yol_adi,
    yol_tipi,
    uzunluk_m,
    kapali_mi,
    status,
    ST_Transform(geom, 4326)::geometry(LineString, 4326) AS geom
FROM mv_yol_durumu;

CREATE OR REPLACE VIEW v_gs_acil_tesisler AS
SELECT
    id,
    tesis_id,
    tesis_adi,
    tesis_turu,
    operator,
    ST_Transform(geom, 4326)::geometry(Point, 4326) AS geom
FROM tbl_acil_tesisler;

CREATE OR REPLACE VIEW v_gs_operasyonel_sektorler AS
SELECT
    id,
    cluster_id,
    sektor_adi,
    oncelik_seviyesi,
    enkaz_bina_sayisi,
    ST_Transform(geom, 4326)::geometry(MultiPolygon, 4326) AS geom
FROM mv_operasyonel_sektorler;
