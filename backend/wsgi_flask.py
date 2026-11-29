"""API Jangkar Coffee versi WSGI murni (Flask), untuk PythonAnywhere.

Server web PythonAnywhere tidak menjalankan thread Python, sehingga FastAPI (lewat adapter ASGI→WSGI) macet di sana.
Versi ini memakai logika yang sama (layanan.py) dan membalas dengan bentuk JSON yang sama seperti api.py.

Berkas WSGI di PythonAnywhere (/var/www/<username>_pythonanywhere_com_wsgi.py):

    import sys
    sys.path.insert(0, "/home/<username>/jangkar/backend")
    from wsgi_flask import app as application  # noqa: E402,F401
"""
from flask import Flask, Response, jsonify, request, send_file

import admin_layanan
import layanan
from layanan import ASAL_CORS, MAKS_EXCEL, MAKS_FOTO, MAKS_JUMLAH_FOTO, GalatLayanan

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAKS_EXCEL * 3 + MAKS_JUMLAH_FOTO * MAKS_FOTO + 1024 * 1024
app.json.ensure_ascii = False


@app.after_request
def _cors(resp):
    asal = request.headers.get("Origin")
    if "*" in ASAL_CORS:
        resp.headers["Access-Control-Allow-Origin"] = "*"
    elif asal in ASAL_CORS:
        resp.headers["Access-Control-Allow-Origin"] = asal
        resp.headers["Vary"] = "Origin"
    resp.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    resp.headers["Access-Control-Allow-Headers"] = request.headers.get("Access-Control-Request-Headers", "*")
    return resp


@app.errorhandler(GalatLayanan)
def _galat(e: GalatLayanan):
    return jsonify(detail=e.pesan), e.status


@app.errorhandler(413)
def _terlalu_besar(_):
    return jsonify(detail="Unggahan terlalu besar."), 413


def _angka(nama, bawaan, jenis=float):
    nilai = request.form.get(nama)
    if nilai is None or nilai == "":
        if bawaan is None:
            raise GalatLayanan(422, f"Input tidak valid: {nama} wajib diisi.")
        return bawaan
    try:
        return jenis(nilai)
    except ValueError:
        raise GalatLayanan(422, f"Input tidak valid: {nama} harus angka.") from None


def _bool(nama, bawaan):
    nilai = request.form.get(nama)
    return bawaan if nilai is None else nilai.strip().lower() in ("true", "1", "ya", "on")


@app.get("/api/health")
def health():
    return jsonify(status="ok")


@app.get("/api/meta")
def meta():
    return jsonify(layanan.ringkasan_meta())


@app.route("/api/rekomendasi", methods=["POST", "OPTIONS"])
def rekomendasi():
    if request.method == "OPTIONS":
        return "", 204
    berkas = request.files.get("berkas")
    excel = (berkas.filename, berkas.stream.read(MAKS_EXCEL + 1)) if berkas and berkas.filename else None
    gambar = [(f.filename, f.mimetype, f.stream.read(MAKS_FOTO + 1)) for f in request.files.getlist("foto")]
    return jsonify(layanan.hitung_rekomendasi(
        lat=_angka("lat", None),
        lng=_angka("lng", None),
        hemat=_bool("hemat", True),
        maks_km=_angka("maks_km", 10.0),
        kecamatan=request.form.getlist("kecamatan"),
        jenis=request.form.getlist("jenis"),
        hanya_24=_bool("hanya_24", False),
        limit=_angka("limit", 10, int),
        berkas=excel,
        foto=gambar,
        kabupaten=request.form.getlist("kabupaten"),
        pilihan=request.form.getlist("pilihan"),
        min_ulasan=_angka("min_ulasan", 0, int),
    ))


@app.get("/api/simulasi")
def simulasi():
    nilai = {}
    for nama in ("jarak_km", "rating", "harga", "rata"):
        try:
            nilai[nama] = float(request.args[nama])
        except (KeyError, ValueError):
            raise GalatLayanan(422, f"Input tidak valid: {nama} harus angka.") from None
    hemat = request.args.get("hemat", "true").strip().lower() in ("true", "1", "ya", "on")
    return jsonify(layanan.simulasi(**nilai, hemat=hemat))


@app.get("/api/scraper/status")
def scraper_status():
    # Versi server: scraping hanya bisa di laptop sendiri (butuh Chrome dan login Google). Admin bisa, dengan login.
    adm = admin_layanan.status_admin()
    return jsonify(aktif=False, admin=adm["tersedia"], login=adm["login"], pekerjaan=None, gemini=None, ocr=False)


@app.get("/foto/<nama>")
def foto(nama):
    berkas = layanan.cari_foto(nama)  # menolak nama yang berisi path
    if berkas is None:
        raise GalatLayanan(404, "Foto tidak ditemukan.")
    return send_file(berkas)


# ---------- Admin (login wajib bila ADMIN_PASSWORD_HASH diisi) ----------

def _admin():
    admin_layanan.wajib_admin(request.headers.get("Authorization"))


def _json():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise GalatLayanan(422, "Badan permintaan harus JSON.")
    return data


@app.post("/api/admin/login")
def admin_login():
    ip = request.headers.get("X-Real-IP") or request.remote_addr or "-"
    return jsonify(admin_layanan.login(str(_json().get("password") or ""), ip))


@app.get("/api/admin/sesi")
def admin_sesi():
    _admin()
    return jsonify(ok=True, **admin_layanan.status_admin())


@app.get("/api/admin/kafe")
def admin_kafe():
    _admin()
    q = request.args
    try:
        offset, limit = int(q.get("offset", 0)), int(q.get("limit", 30))
    except ValueError:
        raise GalatLayanan(422, "offset dan limit harus angka.") from None
    return jsonify(layanan.daftar_admin(q.get("kabupaten", ""), q.get("kecamatan", ""), q.get("cari", ""),
                                        q.get("status", "kosong"), max(0, offset), min(100, max(1, limit))))


@app.post("/api/admin/harga")
def admin_harga():
    _admin()
    b = _json()

    def harga(k):
        v = b.get(k)
        if v is None or v == "":
            return None
        try:
            return float(v)
        except (TypeError, ValueError):
            raise GalatLayanan(422, f"{k} harus angka.") from None

    return jsonify(layanan.simpan_harga_admin(str(b.get("id") or ""), harga("harga_americano"), harga("harga_latte")))


@app.post("/api/admin/koreksi")
def admin_koreksi():
    _admin()
    b = _json()
    if not isinstance(b.get("ubah"), dict):
        raise GalatLayanan(422, "ubah harus objek.")
    return jsonify(layanan.simpan_koreksi(str(b.get("id") or ""), b["ubah"]))


@app.get("/api/admin/sinkron")
def admin_sinkron():
    _admin()
    return jsonify(admin_layanan.status_sinkron())


def _berkas_wajib():
    f = request.files.get("berkas")
    if f is None or not f.filename:
        raise GalatLayanan(422, "Berkas wajib diunggah.")
    return f


@app.post("/api/admin/sinkron/data")
def admin_sinkron_data():
    _admin()
    f = _berkas_wajib()
    return jsonify(admin_layanan.unggah_data(f.filename, f.stream.read(MAKS_EXCEL * 3 + 1)))


@app.post("/api/admin/sinkron/csv")
def admin_sinkron_csv():
    _admin()
    f = _berkas_wajib()
    return jsonify(admin_layanan.unggah_csv(f.filename, f.stream.read(MAKS_EXCEL + 1)))


@app.post("/api/admin/sinkron/foto")
def admin_sinkron_foto():
    _admin()
    return jsonify(admin_layanan.unggah_foto([(f.filename, f.stream.read(MAKS_FOTO + 1)) for f in request.files.getlist("foto")]))


@app.get("/api/admin/sinkron/unduh/<nama>")
def admin_sinkron_unduh(nama):
    _admin()
    isi, tipe, berkas = admin_layanan.unduh(nama)
    return Response(isi, mimetype=tipe.split(";")[0], headers={"Content-Disposition": f'attachment; filename="{berkas}"'})
