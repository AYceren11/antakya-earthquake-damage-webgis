"""
BLM4559 UZAKTAN ALGILAMA - GEOSERVER REST API OTOMATIK YAYIN BETIGI
- Workspace olusturma: antakya_gis
- PostGIS DataStore baglantisi: postgis_antakya (container: postgis:5432)
- 6 adet SLD stil yukleme (Vektor + Raster ColorMap)
- 5 adet PostGIS Vektor Katmani (OGC WMS + WFS)
- 3 adet Sentinel-2 GeoTIFF Raster Katmani (OGC WMS: Pre TCI, Post TCI, Delta Albedo)
- Canli OGC WMS GetMap & WFS GetFeature dogrulamasi
"""

import os
import time
import requests

GS_URL = os.getenv("GEOSERVER_URL", "http://localhost:8080/geoserver").rstrip("/")
GS_USER = os.getenv("GEOSERVER_ADMIN_USER", "admin")
GS_PASS = os.getenv("GEOSERVER_ADMIN_PASSWORD", "geoserver")
AUTH = (GS_USER, GS_PASS)

WORKSPACE = "antakya_gis"
DATASTORE = "postgis_antakya"


def wait_for_geoserver(timeout_s=180):
    print(f"[GeoServer] Hazir olmasi bekleniyor ({GS_URL})...")
    start = time.time()
    while time.time() - start < timeout_s:
        try:
            r = requests.get(f"{GS_URL}/rest/about/version.json", auth=AUTH, timeout=5)
            if r.status_code == 200:
                print("[GeoServer] REST API hazir! (HTTP 200)")
                return
        except Exception:
            pass
        time.sleep(3)
    raise RuntimeError("GeoServer zaman asimina ugradi.")


def ensure_workspace():
    r = requests.get(f"{GS_URL}/rest/workspaces/{WORKSPACE}.json", auth=AUTH)
    if r.status_code == 200:
        print(f"  Workspace mevcut: {WORKSPACE}")
        return
    r = requests.post(
        f"{GS_URL}/rest/workspaces",
        auth=AUTH,
        json={"workspace": {"name": WORKSPACE}},
        headers={"Content-Type": "application/json"},
    )
    r.raise_for_status()
    print(f"  Workspace olusturuldu: {WORKSPACE}")


def ensure_postgis_datastore():
    payload = {
        "dataStore": {
            "name": DATASTORE,
            "type": "PostGIS",
            "enabled": True,
            "connectionParameters": {
                "entry": [
                    {"@key": "dbtype", "$": "postgis"},
                    {"@key": "host", "$": os.getenv("GS_PG_HOST", "postgis")},
                    {"@key": "port", "$": os.getenv("GS_PG_PORT", "5432")},
                    {"@key": "database", "$": os.getenv("POSTGRES_DB", "antakya_gis")},
                    {"@key": "user", "$": os.getenv("POSTGRES_USER", "gis_admin")},
                    {"@key": "passwd", "$": os.getenv("POSTGRES_PASSWORD", "antakya2023")},
                    {"@key": "schema", "$": "public"},
                    {"@key": "Expose primary keys", "$": "true"},
                    {"@key": "validate connections", "$": "true"},
                    {"@key": "Estimated extends", "$": "false"},
                ]
            },
        }
    }
    url_get = f"{GS_URL}/rest/workspaces/{WORKSPACE}/datastores/{DATASTORE}.json"
    if requests.get(url_get, auth=AUTH).status_code == 200:
        r = requests.put(
            f"{GS_URL}/rest/workspaces/{WORKSPACE}/datastores/{DATASTORE}",
            auth=AUTH,
            json=payload,
            headers={"Content-Type": "application/json"},
        )
        r.raise_for_status()
        print(f"  PostGIS DataStore guncellendi: {DATASTORE}")
    else:
        r = requests.post(
            f"{GS_URL}/rest/workspaces/{WORKSPACE}/datastores",
            auth=AUTH,
            json=payload,
            headers={"Content-Type": "application/json"},
        )
        r.raise_for_status()
        print(f"  PostGIS DataStore olusturuldu: {DATASTORE}")


def upload_sld_style(style_name: str, sld_path: str):
    with open(sld_path, "rb") as f:
        sld_bytes = f.read()

    check = requests.get(f"{GS_URL}/rest/workspaces/{WORKSPACE}/styles/{style_name}.json", auth=AUTH)
    if check.status_code != 200:
        r = requests.post(
            f"{GS_URL}/rest/workspaces/{WORKSPACE}/styles",
            auth=AUTH,
            json={"style": {"name": style_name, "filename": f"{style_name}.sld"}},
            headers={"Content-Type": "application/json"},
        )
        r.raise_for_status()

    r = requests.put(
        f"{GS_URL}/rest/workspaces/{WORKSPACE}/styles/{style_name}",
        auth=AUTH,
        data=sld_bytes,
        headers={"Content-Type": "application/vnd.ogc.sld+xml; charset=UTF-8"},
    )
    r.raise_for_status()
    print(f"  SLD stil yuklendi: {WORKSPACE}:{style_name}")


def publish_vector_layer(view_name: str, title: str, style_name: str):
    ft_url = f"{GS_URL}/rest/workspaces/{WORKSPACE}/datastores/{DATASTORE}/featuretypes/{view_name}.json"
    payload = {
        "featureType": {
            "name": view_name,
            "nativeName": view_name,
            "title": title,
            "srs": "EPSG:4326",
            "projectionPolicy": "FORCE_DECLARED",
            "enabled": True,
        }
    }
    if requests.get(ft_url, auth=AUTH).status_code == 200:
        r = requests.put(
            f"{GS_URL}/rest/workspaces/{WORKSPACE}/datastores/{DATASTORE}/featuretypes/{view_name}?recalculate=nativebbox,latlonbbox",
            auth=AUTH,
            json=payload,
            headers={"Content-Type": "application/json"},
        )
        r.raise_for_status()
    else:
        r = requests.post(
            f"{GS_URL}/rest/workspaces/{WORKSPACE}/datastores/{DATASTORE}/featuretypes",
            auth=AUTH,
            json=payload,
            headers={"Content-Type": "application/json"},
        )
        r.raise_for_status()
        # BBox hesaplat
        requests.put(
            f"{GS_URL}/rest/workspaces/{WORKSPACE}/datastores/{DATASTORE}/featuretypes/{view_name}?recalculate=nativebbox,latlonbbox",
            auth=AUTH,
            json=payload,
            headers={"Content-Type": "application/json"},
        )

    # Varsayilan SLD stili ata
    layer_payload = {
        "layer": {
            "defaultStyle": {"name": f"{WORKSPACE}:{style_name}"},
            "enabled": True,
            "queryable": True,
        }
    }
    r = requests.put(
        f"{GS_URL}/rest/layers/{WORKSPACE}:{view_name}",
        auth=AUTH,
        json=layer_payload,
        headers={"Content-Type": "application/json"},
    )
    r.raise_for_status()
    print(f"  Vektor katmani yayinlandi (WMS/WFS): {WORKSPACE}:{view_name} [SLD: {style_name}]")


def publish_geotiff_layer(store_name: str, layer_name: str, title: str, container_file_path: str, style_name: str = None):
    # Temiz yeniden yayinlama (CRS / Alpha band degisikliklerinin aninda yansimasi icin)
    cs_check = requests.get(f"{GS_URL}/rest/workspaces/{WORKSPACE}/coveragestores/{store_name}.json", auth=AUTH)
    if cs_check.status_code == 200:
        requests.delete(
            f"{GS_URL}/rest/workspaces/{WORKSPACE}/coveragestores/{store_name}?recurse=true",
            auth=AUTH,
        )

    cs_payload = {
        "coverageStore": {
            "name": store_name,
            "type": "GeoTIFF",
            "enabled": True,
            "workspace": WORKSPACE,
            "url": f"file://{container_file_path}",
        }
    }
    r = requests.post(
        f"{GS_URL}/rest/workspaces/{WORKSPACE}/coveragestores",
        auth=AUTH,
        json=cs_payload,
        headers={"Content-Type": "application/json"},
    )
    r.raise_for_status()

    cov_payload = {
        "coverage": {
            "name": layer_name,
            "title": title,
            "enabled": True,
        }
    }
    r = requests.post(
        f"{GS_URL}/rest/workspaces/{WORKSPACE}/coveragestores/{store_name}/coverages",
        auth=AUTH,
        json=cov_payload,
        headers={"Content-Type": "application/json"},
    )
    r.raise_for_status()

    if style_name:
        r = requests.put(
            f"{GS_URL}/rest/layers/{WORKSPACE}:{layer_name}",
            auth=AUTH,
            json={"layer": {"defaultStyle": {"name": f"{WORKSPACE}:{style_name}"}, "enabled": True}},
            headers={"Content-Type": "application/json"},
        )
        r.raise_for_status()

    print(f"  Raster GeoTIFF katmani yayinlandi (WMS): {WORKSPACE}:{layer_name}")


def verify_ogc_services():
    print("\n=== OGC WMS & WFS CANLI SERVIS DOGRULAMASI ===")
    # 1. WMS GetCapabilities
    r_cap = requests.get(f"{GS_URL}/{WORKSPACE}/wms?service=WMS&version=1.3.0&request=GetCapabilities", timeout=15)
    assert r_cap.status_code == 200 and "WMS_Capabilities" in r_cap.text, f"WMS GetCapabilities basarisiz: {r_cap.status_code}"
    print("  [OK] WMS GetCapabilities -> HTTP 200")

    # 2. WMS GetMap (Vektor Binalar)
    r_map = requests.get(
        f"{GS_URL}/{WORKSPACE}/wms",
        params={
            "service": "WMS",
            "version": "1.1.1",
            "request": "GetMap",
            "layers": f"{WORKSPACE}:v_gs_binalar",
            "styles": "",
            "bbox": "36.155,36.195,36.175,36.215",
            "width": 512,
            "height": 512,
            "srs": "EPSG:4326",
            "format": "image/png",
            "transparent": "true",
        },
        timeout=20,
    )
    assert r_map.status_code == 200 and "image/png" in r_map.headers.get("Content-Type", ""), f"WMS GetMap (binalar) hatasi: {r_map.status_code}"
    print(f"  [OK] WMS GetMap (v_gs_binalar) -> HTTP 200 ({len(r_map.content)} byte PNG)")

    # 3. WMS GetMap (Raster Sentinel-2 Post TCI)
    r_ras = requests.get(
        f"{GS_URL}/{WORKSPACE}/wms",
        params={
            "service": "WMS",
            "version": "1.1.1",
            "request": "GetMap",
            "layers": f"{WORKSPACE}:sentinel2_post_tci",
            "styles": "",
            "bbox": "36.155,36.195,36.175,36.215",
            "width": 512,
            "height": 512,
            "srs": "EPSG:4326",
            "format": "image/png",
        },
        timeout=20,
    )
    assert r_ras.status_code == 200 and "image/png" in r_ras.headers.get("Content-Type", ""), f"WMS GetMap (raster) hatasi: {r_ras.status_code}"
    print(f"  [OK] WMS GetMap (sentinel2_post_tci) -> HTTP 200 ({len(r_ras.content)} byte PNG)")

    # 4. WFS GetFeature (GeoJSON - Operasyonel Sektorler)
    r_wfs = requests.get(
        f"{GS_URL}/{WORKSPACE}/ows",
        params={
            "service": "WFS",
            "version": "1.0.0",
            "request": "GetFeature",
            "typeName": f"{WORKSPACE}:v_gs_operasyonel_sektorler",
            "outputFormat": "application/json",
        },
        timeout=20,
    )
    assert r_wfs.status_code == 200, f"WFS GetFeature hatasi: {r_wfs.status_code}"
    fc = r_wfs.json()
    print(f"  [OK] WFS GetFeature (v_gs_operasyonel_sektorler) -> HTTP 200 ({len(fc.get('features', []))} GeoJSON oge)")


def main():
    wait_for_geoserver()

    print("\n=== 1. WORKSPACE & POSTGIS DATASTORE ===")
    ensure_workspace()
    ensure_postgis_datastore()

    print("\n=== 2. SLD STILLERININ YUKLENMESI ===")
    styles = [
        ("antakya_binalar_hasar", "data/processed/antakya_binalar_hasar.sld"),
        ("antakya_yollar_durum", "data/processed/antakya_yollar_durum.sld"),
        ("antakya_moloz_tampon", "data/processed/antakya_moloz_tampon.sld"),
        ("antakya_acil_tesisler", "data/processed/antakya_acil_tesisler.sld"),
        ("antakya_sektorler", "data/processed/antakya_sektorler.sld"),
        ("antakya_delta_albedo", "data/processed/antakya_delta_albedo.sld"),
    ]
    for sname, spath in styles:
        upload_sld_style(sname, spath)

    print("\n=== 3. POSTGIS VEKTOR KATMANLARININ YAYINLANMASI (WMS/WFS) ===")
    vector_layers = [
        ("v_gs_binalar", "Antakya Bina Hasar Sınıfları (Sentinel-2 Zonal Analiz)", "antakya_binalar_hasar"),
        ("v_gs_yollar", "Antakya Yol Ulaşılabilirlik Durumu (12m Moloz Çakışması)", "antakya_yollar_durum"),
        ("v_gs_moloz_tampon", "12m Çökme Molozu Etki Tamponları (ST_Buffer)", "antakya_moloz_tampon"),
        ("v_gs_acil_tesisler", "Acil Sağlık, İtfaiye ve Toplanma Tesisleri", "antakya_acil_tesisler"),
        ("v_gs_operasyonel_sektorler", "Öncelikli Arama-Kurtarma Sektörleri (DBSCAN)", "antakya_sektorler"),
    ]
    for vname, title, sname in vector_layers:
        publish_vector_layer(vname, title, sname)

    print("\n=== 4. SENTINEL-2 GEOTIFF RASTER KATMANLARININ YAYINLANMASI (WMS) ===")
    publish_geotiff_layer(
        "cs_s2_pre_tci",
        "sentinel2_pre_tci",
        "Sentinel-2 L2A Deprem Öncesi TCI (25 Ocak 2023 - RGBA)",
        "/opt/antakya_data/processed/s2_pre_tci_rgba.tif",
    )
    publish_geotiff_layer(
        "cs_s2_post_tci",
        "sentinel2_post_tci",
        "Sentinel-2 L2A Deprem Sonrası TCI (9 Şubat 2023 - RGBA)",
        "/opt/antakya_data/processed/s2_post_tci_rgba.tif",
    )
    publish_geotiff_layer(
        "cs_s2_pre_swir",
        "sentinel2_pre_swir",
        "Sentinel-2 L2A Öncesi SWIR Kompozit (B12-B11-B4, 25 Ocak 2023)",
        "/opt/antakya_data/processed/s2_pre_swir_rgba.tif",
    )
    publish_geotiff_layer(
        "cs_s2_post_swir",
        "sentinel2_post_swir",
        "Sentinel-2 L2A Sonrası SWIR Kompozit (B12-B11-B4, 9 Şubat 2023)",
        "/opt/antakya_data/processed/s2_post_swir_rgba.tif",
    )
    publish_geotiff_layer(
        "cs_delta_albedo",
        "delta_albedo",
        "Sentinel-2 ΔAlbedo Yüzey Yansıma Değişimi (t1 - t0)",
        "/opt/antakya_data/processed/delta_albedo.tif",
        style_name="antakya_delta_albedo",
    )

    verify_ogc_services()
    print("\n=== GEOSERVER YAYINLAMA VE DOGRULAMA BASARIYLA TAMAMLANDI! ===")


if __name__ == "__main__":
    main()
