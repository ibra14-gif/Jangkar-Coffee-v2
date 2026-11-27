"""Menu Admin: login, koreksi data, dan sinkronisasi data laptop ↔ server. Dipakai oleh api.py dan wsgi_flask.py.

Aturan akses (`wajib_admin`):
- ADMIN_PASSWORD_HASH diisi (server online, atau laptop yang ingin dikunci): wajib login, token di header Authorization.
- Tidak diisi tetapi ADMIN_AKTIF/SCRAPER_AKTIF=1 (laptop sendiri): admin terbuka tanpa login, seperti sebelumnya.
- Selain itu: admin tertutup.
"""
import hashlib
import io
import os
import re

import layanan
from auth_admin import Auth
from layanan import MAKS_EXCEL, MAKS_FOTO, GalatLayanan

auth = Auth()

MAKS_FOTO_PER_KIRIM = 40
_NAMA_FOTO = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,150}\.(jpe?g|png|webp)$", re.I)
CSV_SINKRON = {"harga_manual.csv": layanan.KOLOM_MANUAL, "koreksi.csv": layanan.KOLOM_KOREKSI_CSV}


def status_admin() -> dict:
    return {"tersedia": auth.aktif or layanan.ADMIN_AKTIF, "login": auth.aktif, "scraper": layanan.SCRAPER_AKTIF}


def wajib_admin(authorization: str | None):
    if auth.aktif:
        h = (authorization or "").strip()
        token = h[7:].strip() if h.lower().startswith("bearer ") else ""
        if not auth.periksa(token):
            raise GalatLayanan(401, "Sesi admin habis atau belum login. Silakan login lagi.")
        return
    if layanan.ADMIN_AKTIF:
        return
    raise GalatLayanan(403, "Admin belum diatur di server ini. Isi ADMIN_PASSWORD_HASH (lihat README bagian Admin).")


def login(sandi: str, ip: str) -> dict:
    return auth.login(sandi or "", ip or "-")


# ---------- Sinkronisasi ----------

def _sha1(isi: bytes) -> str:
    return hashlib.sha1(isi).hexdigest()


def status_sinkron() -> dict:
    """Ringkasan data di sisi ini (untuk dibandingkan dengan laptop/server)."""
    berkas = layanan.berkas_data_aktif()
    nama, df = layanan.data_bawaan(mentah=True)
    data = None
    if berkas is not None:
        isi = berkas.read_bytes()
        data = {"nama": berkas.name, "ukuran": len(isi), "sha1": _sha1(isi), "diubah": int(berkas.stat().st_mtime),
                "jumlah_kafe": int(len(df)) if df is not None else 0}
    foto = sorted({p.name for f in layanan._FOLDER_BACA if (f / "foto").is_dir() for p in (f / "foto").iterdir() if p.is_file()})
    return {
        "data": data,
        "harga_manual": len(layanan.baca_harga_manual()),
        "koreksi": len(layanan.baca_koreksi()),
        "foto": foto,
    }


def unggah_data(nama: str, isi: bytes) -> dict:
    """Ganti data induk (kafe.xlsx) di DATA_DIR dengan berkas dari laptop, setelah dipastikan bisa dibaca."""
    if not (nama or "").lower().endswith(".xlsx"):
        raise GalatLayanan(400, "Data induk harus berkas .xlsx.")
    if len(isi) > MAKS_EXCEL * 3:
        raise GalatLayanan(413, "Berkas Excel terlalu besar (maksimal 30 MB).")
    try:
        df = layanan.muat_data(io.BytesIO(isi))
    except layanan.DataTidakValid as e:
        raise GalatLayanan(400, str(e)) from e
    except Exception as e:  # bukan xlsx
        raise GalatLayanan(400, "Berkas tidak bisa dibaca. Pastikan formatnya .xlsx dengan sheet Data.") from e
    layanan.FOLDER_DATA.mkdir(parents=True, exist_ok=True)
    tujuan = layanan.FOLDER_DATA / "kafe.xlsx"
    sementara = tujuan.with_suffix(".xlsx.tmp")
    sementara.write_bytes(isi)
    os.replace(sementara, tujuan)
    layanan.muat_ulang()
    return {"nama": tujuan.name, "jumlah_kafe": int(len(df)), "sha1": _sha1(isi)}


def unggah_csv(nama: str, isi: bytes) -> dict:
    """Gabungkan CSV harga manual/koreksi dari sisi lain: per kafe, perubahan terbaru (`diperbarui`) yang menang.
    Mengembalikan isi gabungan supaya sisi pengirim bisa menyimpannya juga (kedua sisi jadi sama)."""
    if nama not in CSV_SINKRON:
        raise GalatLayanan(400, "Hanya harga_manual.csv atau koreksi.csv.")
    if len(isi) > MAKS_EXCEL:
        raise GalatLayanan(413, "Berkas CSV terlalu besar.")
    try:
        teks = isi.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise GalatLayanan(400, "CSV harus UTF-8.") from None
    import csv

    baca = csv.DictReader(io.StringIO(teks))
    if "id" not in (baca.fieldnames or []):
        raise GalatLayanan(400, "CSV tidak punya kolom id.")
    masuk = {r["id"]: r for r in baca if r.get("id")}
    tujuan = layanan.FOLDER_DATA / nama
    semua = layanan.gabung_csv(layanan._csv_semua(nama), masuk)
    layanan.tulis_csv(tujuan, CSV_SINKRON[nama], semua)
    layanan.muat_ulang()
    return {"nama": nama, "jumlah": len(semua), "isi": tujuan.read_text(encoding="utf-8")}


def _jenis_gambar(isi: bytes) -> str | None:
    if isi[:3] == b"\xff\xd8\xff":
        return "jpeg"
    if isi[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if isi[:4] == b"RIFF" and isi[8:12] == b"WEBP":
        return "webp"
    return None


def unggah_foto(daftar) -> dict:
    """`daftar` = [(nama, isi bytes)]. Disimpan ke DATA_DIR/foto dengan nama aslinya (nama sama = ditimpa)."""
    if len(daftar) > MAKS_FOTO_PER_KIRIM:
        raise GalatLayanan(413, f"Maksimal {MAKS_FOTO_PER_KIRIM} foto per kiriman.")
    folder = layanan.FOLDER_DATA / "foto"
    folder.mkdir(parents=True, exist_ok=True)
    tersimpan, dilewati = [], []
    for nama, isi in daftar:
        nama = os.path.basename(nama or "")
        if not _NAMA_FOTO.match(nama) or len(isi) > MAKS_FOTO or not _jenis_gambar(isi):
            dilewati.append(nama)
            continue
        sementara = folder / (nama + ".tmp")
        sementara.write_bytes(isi)
        os.replace(sementara, folder / nama)
        tersimpan.append(nama)
    return {"tersimpan": tersimpan, "dilewati": dilewati}


def unduh(nama: str) -> tuple[bytes, str, str]:
    """(isi, tipe, nama berkas) untuk kafe.xlsx (data aktif) atau CSV gabungan."""
    if nama == "kafe.xlsx":
        berkas = layanan.berkas_data_aktif()
        if berkas is None:
            raise GalatLayanan(404, "Belum ada data induk.")
        return berkas.read_bytes(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "kafe.xlsx"
    if nama in CSV_SINKRON:
        semua = layanan._csv_semua(nama)
        buf = io.StringIO()
        import csv

        tulis = csv.DictWriter(buf, fieldnames=CSV_SINKRON[nama], extrasaction="ignore", lineterminator="\n")
        tulis.writeheader()
        for r in semua.values():
            tulis.writerow({k: r.get(k) or "" for k in CSV_SINKRON[nama]})
        return buf.getvalue().encode("utf-8"), "text/csv; charset=utf-8", nama
    raise GalatLayanan(404, "Berkas tidak dikenal.")
