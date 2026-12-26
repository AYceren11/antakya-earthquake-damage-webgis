"""
BLM4559 UZAKTAN ALGILAMA - CANLI WEB GIS SUNUCUSU VE POSTGIS MEKANSAL API
- Statik Leaflet Web GIS Portalini sunar (http://localhost:5000)
- Canli PostgreSQL/PostGIS sorgularini (/api/stats, /api/identify, /api/search, /api/health) servis eder
- GeoServer WMS/WFS katmanlari dogrudan istemci tarafindan (veya /geoserver proxy uzerinden) tuketilir
"""

import os
import json
import requests
import psycopg2
from psycopg2.extras import RealDictCursor
from flask import Flask, jsonify, request, send_from_directory

app = Flask(__name__, static_folder="static", static_url_path="/static")

DB_HOST = os.getenv("POSTGRES_HOST", "localhost")
DB_PORT = int(os.getenv("POSTGRES_PORT", "5433"))
DB_NAME = os.getenv("POSTGRES_DB", "antakya_gis")
DB_USER = os.getenv("POSTGRES_USER", "gis_admin")
DB_PASS = os.getenv("POSTGRES_PASSWORD", "antakya2023")
GEOSERVER_URL = os.getenv("GEOSERVER_URL", "http://localhost:8080/geoserver").rstrip("/")


def get_db():
    return psycopg2.connect(
        host=DB_HOST, port=DB_PORT, dbname=DB_NAME, user=DB_USER, password=DB_PASS
    )


@app.route("/")
def index():
    resp = send_from_directory(app.static_folder, "index.html")
    resp.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    return resp


@app.route("/api/health")
def api_health():
    pg_ok, pg_ver = False, ""
    gs_ok = False
    try:
        with get_db() as conn, conn.cursor() as cur:
            cur.execute("SELECT PostGIS_Lib_Version();")
            pg_ver = cur.fetchone()[0]
            pg_ok = True
    except Exception as e:
        pg_ver = str(e)

    try:
        r = requests.get(
            f"{GEOSERVER_URL}/antakya_gis/wms?service=WMS&version=1.3.0&request=GetCapabilities",
            timeout=4,
        )
        gs_ok = r.status_code == 200
    except Exception:
        gs_ok = False

    return jsonify({
        "postgis": {"ok": pg_ok, "version": pg_ver},
        "geoserver": {"ok": gs_ok, "url": GEOSERVER_URL, "workspace": "antakya_gis"},
    })


@app.route("/api/stats")
def api_stats():
    with get_db() as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute("""
            SELECT
                COUNT(*)::int AS toplam_bina,
                COUNT(*) FILTER (WHERE hasar_sinifi = 'Ağır Hasarlı / Yıkık')::int AS yikik_bina,
                COUNT(*) FILTER (WHERE hasar_sinifi = 'Kısmi Hasarlı')::int AS kismi_bina,
                COUNT(*) FILTER (WHERE hasar_sinifi = 'Hasarsız / Az Hasarlı')::int AS hasarsiz_bina,
                ROUND(AVG(tahliye_mesafe_m) FILTER (WHERE hasar_sinifi = 'Ağır Hasarlı / Yıkık')::numeric, 1)::float AS ort_tahliye_m
            FROM v_gs_binalar;
        """)
        bld = cur.fetchone()

        cur.execute("""
            SELECT
                COUNT(*)::int AS toplam_yol,
                COUNT(*) FILTER (WHERE kapali_mi)::int AS kapali_yol,
                ROUND((SUM(uzunluk_m) FILTER (WHERE kapali_mi) / 1000.0)::numeric, 2)::float AS kapali_km,
                ROUND((SUM(uzunluk_m) / 1000.0)::numeric, 2)::float AS toplam_km
            FROM v_gs_yollar;
        """)
        roads = cur.fetchone()

        cur.execute("SELECT COUNT(*)::int AS toplam_tesis FROM v_gs_acil_tesisler;")
        pois = cur.fetchone()

        cur.execute("""
            SELECT
                id,
                cluster_id,
                sektor_adi,
                enkaz_bina_sayisi,
                ST_Y(ST_Centroid(geom))::float AS lat,
                ST_X(ST_Centroid(geom))::float AS lon
            FROM v_gs_operasyonel_sektorler
            ORDER BY enkaz_bina_sayisi DESC;
        """)
        sectors = cur.fetchall()

    return jsonify({
        "buildings": bld,
        "roads": roads,
        "facilities": pois,
        "sectors": sectors,
        "geoserver_url": GEOSERVER_URL,
    })


@app.route("/api/identify")
def api_identify():
    try:
        lat = float(request.args["lat"])
        lon = float(request.args["lon"])
    except (KeyError, ValueError):
        return jsonify({"error": "Gecerli lat ve lon parametreleri gereklidir."}), 400

    with get_db() as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
        # 1. Tiklanan noktadaki veya 18m icindeki en yakin binayi bul (PostGIS GIST)
        cur.execute("""
            WITH pt AS (
                SELECT ST_Transform(ST_SetSRID(ST_MakePoint(%s, %s), 4326), 32636) AS g
            )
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
                b.en_yakin_tesis,
                b.en_yakin_tesis_turu,
                b.tahliye_mesafe_m,
                b.tesis_lon,
                b.tesis_lat,
                ST_X(ST_Transform(ST_Centroid(b.geom), 4326))::float AS bina_lon,
                ST_Y(ST_Transform(ST_Centroid(b.geom), 4326))::float AS bina_lat,
                ST_AsGeoJSON(ST_Transform(b.geom, 4326)) AS geom_json
            FROM mv_bina_acil_sevk b, pt
            WHERE ST_DWithin(b.geom, pt.g, 18.0)
            ORDER BY ST_Distance(b.geom, pt.g) ASC
            LIMIT 1;
        """, (lon, lat))
        bld = cur.fetchone()
        if bld:
            bld["geometry"] = json.loads(bld.pop("geom_json"))
            return jsonify({"type": "building", "feature": bld})

        # 2. Bina yoksa 20m icindeki en yakin yol segmentini bul
        cur.execute("""
            WITH pt AS (
                SELECT ST_Transform(ST_SetSRID(ST_MakePoint(%s, %s), 4326), 32636) AS g
            )
            SELECT
                y.id,
                y.osm_id,
                y.yol_adi,
                y.yol_tipi,
                y.uzunluk_m,
                y.kapali_mi,
                y.status,
                ST_AsGeoJSON(ST_Transform(y.geom, 4326)) AS geom_json
            FROM mv_yol_durumu y, pt
            WHERE ST_DWithin(y.geom, pt.g, 20.0)
            ORDER BY ST_Distance(y.geom, pt.g) ASC
            LIMIT 1;
        """, (lon, lat))
        road = cur.fetchone()
        if road:
            road["geometry"] = json.loads(road.pop("geom_json"))
            return jsonify({"type": "road", "feature": road})

    return jsonify({"type": "none", "feature": None})


@app.route("/api/search")
def api_search():
    q = (request.args.get("q") or "").strip()
    if len(q) < 2:
        return jsonify({"results": []})

    like_q = f"%{q}%"
    with get_db() as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute("""
            SELECT
                'building' AS kind,
                osm_id,
                bina_adi AS title,
                COALESCE(NULLIF(sokak_adi, 'N/A'), hasar_sinifi) AS subtitle,
                hasar_sinifi,
                hasar_olasiligi,
                en_yakin_tesis,
                tahliye_mesafe_m,
                ST_Y(ST_Centroid(geom))::float AS lat,
                ST_X(ST_Centroid(geom))::float AS lon,
                ST_AsGeoJSON(geom) AS geom_json
            FROM v_gs_binalar
            WHERE osm_id ILIKE %s OR bina_adi ILIKE %s OR sokak_adi ILIKE %s
            ORDER BY hasar_olasiligi DESC
            LIMIT 10;
        """, (like_q, like_q, like_q))
        rows = cur.fetchall()
        for r in rows:
            r["geometry"] = json.loads(r.pop("geom_json"))

        if len(rows) < 10:
            cur.execute("""
                SELECT
                    'road' AS kind,
                    osm_id,
                    yol_adi AS title,
                    status AS subtitle,
                    status AS hasar_sinifi,
                    uzunluk_m AS hasar_olasiligi,
                    NULL::text AS en_yakin_tesis,
                    uzunluk_m AS tahliye_mesafe_m,
                    ST_Y(ST_Centroid(geom))::float AS lat,
                    ST_X(ST_Centroid(geom))::float AS lon,
                    ST_AsGeoJSON(geom) AS geom_json
                FROM v_gs_yollar
                WHERE yol_adi ILIKE %s OR osm_id ILIKE %s
                LIMIT %s;
            """, (like_q, like_q, 10 - len(rows)))
            r_rows = cur.fetchall()
            for r in r_rows:
                r["geometry"] = json.loads(r.pop("geom_json"))
            rows.extend(r_rows)

    return jsonify({"results": rows})


if __name__ == "__main__":
    port = int(os.getenv("PORT", "5050"))
    print(f"=== Antakya Canli Web GIS Portali baslatiliyor: http://localhost:{port} ===")
    print(f"    PostGIS:   {DB_HOST}:{DB_PORT}/{DB_NAME}")
    print(f"    GeoServer: {GEOSERVER_URL}/antakya_gis/wms")
    app.run(host="0.0.0.0", port=port, debug=False)
