"""API Jangkar Coffee (FastAPI). Semua perhitungan fuzzy dijalankan di Python; frontend hanya menampilkan hasilnya.

Jalankan dari folder backend/:  uvicorn api:app --reload --port 8000
Logikanya ada di layanan.py, dipakai juga oleh wsgi_flask.py (versi WSGI untuk PythonAnywhere).
"""
import threading
import time
import uuid
from typing import Annotated, Optional

from fastapi import FastAPI, File, Form, Header, Request, UploadFile
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

import admin_layanan
import layanan
from layanan import ASAL_CORS, FOLDER_MENU, MAKS_EXCEL, MAKS_FOTO, GalatLayanan

app = FastAPI(title="Jangkar Coffee API", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=ASAL_CORS, allow_methods=["GET", "POST"], allow_headers=["*"])
FOLDER_MENU.mkdir(parents=True, exist_ok=True)
app.mount("/menu", StaticFiles(directory=FOLDER_MENU), name="menu")


@app.exception_handler(GalatLayanan)
def _galat(_, e: GalatLayanan):
    return JSONResponse({"detail": e.pesan}, status_code=e.status)


@app.get("/foto/{nama}")
def foto(nama: str):
    """Foto kafe dari DATA_DIR (hasil sinkronisasi) atau folder repo."""
    berkas = layanan.cari_foto(nama)
    if berkas is None:
        raise GalatLayanan(404, "Foto tidak ditemukan.")
    return FileResponse(berkas)


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/meta")
def meta():
    return layanan.ringkasan_meta()


@app.post("/api/rekomendasi")
def rekomendasi(
    lat: Annotated[float, Form()],
    lng: Annotated[float, Form()],
    hemat: Annotated[bool, Form()] = True,
    maks_km: Annotated[float, Form()] = 10,
    kecamatan: Annotated[list[str], Form()] = [],
    jenis: Annotated[list[str], Form()] = [],
    hanya_24: Annotated[bool, Form()] = False,
    limit: Annotated[int, Form()] = 10,
    berkas: Annotated[Optional[UploadFile], File()] = None,
    foto: Annotated[list[UploadFile], File()] = [],
    kabupaten: Annotated[list[str], Form()] = [],
    pilihan: Annotated[list[str], Form()] = [],
    min_ulasan: Annotated[int, Form()] = 0,
):
    excel = (berkas.filename, berkas.file.read(MAKS_EXCEL + 1)) if berkas is not None and berkas.filename else None
    gambar = [(f.filename, f.content_type, f.file.read(MAKS_FOTO + 1)) for f in foto]
    return layanan.hitung_rekomendasi(lat, lng, hemat, maks_km, kecamatan, jenis, hanya_24, limit, excel, gambar,
                                      kabupaten, pilihan, min_ulasan)


@app.get("/api/simulasi")
def simulasi(jarak_km: float, rating: float, harga: float, rata: float, hemat: bool = True):
    return layanan.simulasi(jarak_km, rating, harga, rata, hemat)


# ---------- Menu Scraping (hanya di laptop sendiri: SCRAPER_AKTIF=1, lihat scraper/) ----------
# Satu pekerjaan sekaligus, karena profil Chrome hanya bisa dipakai satu proses. Hasilnya masuk data induk.

class CariBody(BaseModel):
    desa: str = ""
    kecamatan: str = ""
    kabupaten: str = ""
    lat: Optional[float] = None
    lng: Optional[float] = None
    radius_km: float = 3.0
    maks: Optional[int] = None
    saring: bool = True
    ambil_menu: bool = True  # unduh semua foto tab Menu (tampil di Admin, kolom foto_menu)
    baca_harga: Optional[str] = "ocr"  # "ocr" (lokal, tanpa kuota), "gemini", atau null


class IsiHargaBody(BaseModel):
    nama: Optional[str] = None  # None = data induk
    maks: Optional[int] = None
    baca_harga: str = "ocr"


_pekerjaan: dict[str, dict] = {}
_kunci = threading.Lock()


def _ringkas(job):
    return {k: job[k] for k in ("id", "jenis", "status", "progress", "log", "hasil", "error", "mulai")}


def _mulai(jenis: str, fungsi, **kw):
    if not layanan.SCRAPER_AKTIF:
        raise GalatLayanan(403, "Scraping hanya bisa di laptop sendiri. Jalankan backend dengan SCRAPER_AKTIF=1.")
    with _kunci:
        if any(j["status"] == "berjalan" for j in _pekerjaan.values()):
            raise GalatLayanan(409, "Masih ada scraping yang berjalan. Tunggu sampai selesai.")
        job = {"id": uuid.uuid4().hex[:10], "jenis": jenis, "status": "berjalan", "progress": "Memulai...", "log": [],
               "hasil": None, "error": None, "mulai": time.strftime("%Y-%m-%d %H:%M:%S")}
        _pekerjaan[job["id"]] = job

    def lapor(teks):
        job["progress"] = teks
        job["log"] = (job["log"] + [teks])[-300:]
        if teks.startswith("Tersimpan dan masuk data induk"):
            layanan.muat_ulang()  # hasil sementara langsung terlihat di menu Fuzzy

    def jalan():
        try:
            job["hasil"] = fungsi(lapor=lapor, **kw)
            job["status"] = "selesai"
        except Exception as e:  # pesan galat ditampilkan di web
            job["status"], job["error"] = "gagal", (str(e).splitlines() or [type(e).__name__])[0]
        finally:
            layanan.muat_ulang()

    threading.Thread(target=jalan, daemon=True, name=f"scraper-{jenis}").start()
    return _ringkas(job)


@app.get("/api/scraper/status")
def scraper_status():
    adm = admin_layanan.status_admin()
    status = {"aktif": layanan.SCRAPER_AKTIF, "admin": adm["tersedia"], "login": adm["login"], "pekerjaan": None, "gemini": None, "ocr": False}
    if layanan.SCRAPER_AKTIF:
        from scraper import gemini

        from scraper import ocr

        status["gemini"] = {"ada_kunci": gemini.ada_kunci(), "model": gemini.MODEL, **gemini.status_kuota()}
        status["ocr"] = ocr.tersedia()
        terakhir = max(_pekerjaan.values(), key=lambda j: j["mulai"], default=None)
        status["pekerjaan"] = _ringkas(terakhir) if terakhir else None
    return status


@app.post("/api/scraper/cari")
def scraper_cari(b: CariBody):
    from scraper import tugas

    lokasi = (b.lat, b.lng) if b.lat is not None and b.lng is not None else None
    if not lokasi and not (b.kecamatan.strip() or b.kabupaten.strip()):
        raise GalatLayanan(422, "Isi kecamatan atau kabupaten (desa opsional), atau ambil lokasi."
                           if not b.desa.strip() else
                           "Isi desa bersama kecamatan atau kabupaten supaya tidak tertukar dengan desa bernama sama.")
    return _mulai("cari", tugas.cari, desa=b.desa.strip(), kecamatan=b.kecamatan.strip(), kabupaten=b.kabupaten.strip(),
                  lokasi=lokasi, radius_km=min(50.0, max(0.5, b.radius_km)), maks=b.maks or None, saring=b.saring,
                  ambil_menu=b.ambil_menu, baca_harga=b.baca_harga if b.baca_harga in ("ocr", "gemini") else None)


@app.post("/api/scraper/isi-harga")
def scraper_isi_harga(b: IsiHargaBody):
    from scraper import tugas

    return _mulai("isi-harga", tugas.isi_harga, nama=b.nama, maks=b.maks or None,
                  baca_harga=b.baca_harga if b.baca_harga in ("ocr", "gemini") else "ocr")


@app.get("/api/scraper/pekerjaan/{id_}")
def scraper_pekerjaan(id_: str):
    job = _pekerjaan.get(id_)
    if not job:
        raise GalatLayanan(404, "Pekerjaan tidak ditemukan.")
    return _ringkas(job)


# ---------- Menu Admin (hanya di laptop sendiri): isi harga Americano/Latte secara manual, tanpa Gemini ----------

class HargaBody(BaseModel):
    id: str
    harga_americano: Optional[float] = None
    harga_latte: Optional[float] = None


class FotoMenuBody(BaseModel):
    id: str


_kunci_browser = threading.Lock()
_kunci_induk = threading.Lock()


def _perbarui_induk_latar():
    """Susun ulang data/kafe.xlsx di latar supaya kolom foto_menu memuat foto yang baru diambil."""
    def jalan():
        with _kunci_induk:
            try:
                from scraper.gabung import gabung

                gabung()
            except Exception as e:  # Excel sedang dibuka di Excel, dsb.; foto tetap tersimpan
                print(f"Gagal memperbarui data induk: {e}")
            finally:
                layanan.muat_ulang()

    threading.Thread(target=jalan, daemon=True, name="perbarui-induk").start()


Otorisasi = Annotated[Optional[str], Header()]


def _wajib_admin(authorization: Optional[str]):
    admin_layanan.wajib_admin(authorization)


class LoginBody(BaseModel):
    password: str


class KoreksiBody(BaseModel):
    id: str
    ubah: dict


@app.post("/api/admin/login")
def admin_login(b: LoginBody, request: Request):
    return admin_layanan.login(b.password, request.client.host if request.client else "-")


@app.get("/api/admin/sesi")
def admin_sesi(authorization: Otorisasi = None):
    _wajib_admin(authorization)
    return {"ok": True, **admin_layanan.status_admin()}


@app.post("/api/admin/koreksi")
def admin_koreksi(b: KoreksiBody, authorization: Otorisasi = None):
    _wajib_admin(authorization)
    return layanan.simpan_koreksi(b.id, b.ubah)


@app.get("/api/admin/sinkron")
def admin_sinkron(authorization: Otorisasi = None):
    _wajib_admin(authorization)
    return admin_layanan.status_sinkron()


@app.post("/api/admin/sinkron/data")
def admin_sinkron_data(berkas: Annotated[UploadFile, File()], authorization: Otorisasi = None):
    _wajib_admin(authorization)
    return admin_layanan.unggah_data(berkas.filename, berkas.file.read(MAKS_EXCEL * 3 + 1))


@app.post("/api/admin/sinkron/csv")
def admin_sinkron_csv(berkas: Annotated[UploadFile, File()], authorization: Otorisasi = None):
    _wajib_admin(authorization)
    return admin_layanan.unggah_csv(berkas.filename, berkas.file.read(MAKS_EXCEL + 1))


@app.post("/api/admin/sinkron/foto")
def admin_sinkron_foto(foto: Annotated[list[UploadFile], File()], authorization: Otorisasi = None):
    _wajib_admin(authorization)
    return admin_layanan.unggah_foto([(f.filename, f.file.read(MAKS_FOTO + 1)) for f in foto])


@app.get("/api/admin/sinkron/unduh/{nama}")
def admin_sinkron_unduh(nama: str, authorization: Otorisasi = None):
    _wajib_admin(authorization)
    isi, tipe, berkas = admin_layanan.unduh(nama)
    return Response(isi, media_type=tipe, headers={"Content-Disposition": f'attachment; filename="{berkas}"'})


@app.get("/api/admin/kafe")
def admin_kafe(kabupaten: str = "", kecamatan: str = "", cari: str = "", status: str = "kosong", offset: int = 0, limit: int = 30,
               authorization: Otorisasi = None):
    _wajib_admin(authorization)
    return layanan.daftar_admin(kabupaten, kecamatan, cari, status, max(0, offset), min(100, max(1, limit)))


@app.post("/api/admin/harga")
def admin_harga(b: HargaBody, authorization: Otorisasi = None):
    _wajib_admin(authorization)
    return layanan.simpan_harga_admin(b.id, b.harga_americano, b.harga_latte)


@app.post("/api/admin/foto-menu")
def admin_foto_menu(b: FotoMenuBody, authorization: Otorisasi = None):
    """Buka kafe di Google Maps (Chrome scraper), unduh foto tab Menu, simpan ke data/menu/admin-<id>-<n>.jpg."""
    _wajib_admin(authorization)
    if not layanan.SCRAPER_AKTIF:
        raise GalatLayanan(403, "Mengambil foto menu butuh Chrome scraper: jalankan backend dengan SCRAPER_AKTIF=1.")
    if any(j["status"] == "berjalan" for j in _pekerjaan.values()):
        raise GalatLayanan(409, "Scraping sedang berjalan dan memakai Chrome. Tunggu sampai selesai.")
    if not _kunci_browser.acquire(blocking=False):
        raise GalatLayanan(409, "Masih mengambil foto menu kafe lain. Tunggu sebentar.")
    try:
        from scraper.peramban import foto_menu_kafe

        nama, link = layanan.tautan_kafe(b.id)
        fotos = foto_menu_kafe(link)
    except GalatLayanan:
        raise
    except Exception as e:  # Chrome terkunci, Maps lambat, dsb.
        raise GalatLayanan(502, f"Gagal membuka Google Maps: {(str(e).splitlines() or [type(e).__name__])[0]}") from e
    finally:
        _kunci_browser.release()
    from scraper.pengaturan import simpan_foto_menu

    simpan_foto_menu(link, fotos)
    _perbarui_induk_latar()  # kolom foto_menu di Excel data induk
    return {"id": b.id, "nama": nama, "menu": [f"/menu/{n}" for n in layanan.berkas_menu(b.id)],
            "pesan": None if fotos else "Kafe ini tidak punya tab Menu berfoto di Google Maps. Buka Maps untuk melihat foto lain."}


@app.post("/api/admin/baca-harga")
def admin_baca_harga(b: FotoMenuBody, authorization: Otorisasi = None):
    """Usulan harga Americano/Latte dari foto menu kafe ini (OCR lokal). Tidak disimpan: admin memeriksa lalu Simpan."""
    _wajib_admin(authorization)
    from scraper import ocr

    if not ocr.tersedia():
        raise GalatLayanan(501, "OCR belum terpasang. Jalankan: pip install -r requirements-scraper.txt")
    berkas = [FOLDER_MENU / n for n in layanan.berkas_menu(b.id)]
    if not berkas:
        raise GalatLayanan(404, "Belum ada foto menu. Klik Ambil foto menu dulu.")
    hasil = ocr.baca([p.read_bytes() for p in berkas]) or {}
    usul = {}
    for item in ("americano", "latte"):
        h = hasil.get(item)
        usul[item] = h and {"harga": h["harga"], "teks": h["teks"], "foto": f"/menu/{berkas[h['foto_ke'] - 1].name}"}
    return {"id": b.id, **usul}
