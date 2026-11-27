"""Lokasi folder dan pengaturan scraper. Nilai bisa diubah lewat backend/scraper/.env (lihat .env.example)."""
import hashlib
import os
from pathlib import Path

from .parse import slug

FOLDER = Path(__file__).resolve().parent
BACKEND = FOLDER.parent


def _muat_env(berkas: Path):
    """Pembaca .env sederhana (KUNCI=nilai per baris). Variabel yang sudah ada di lingkungan tidak ditimpa."""
    if not berkas.is_file():
        return
    for baris in berkas.read_text(encoding="utf-8-sig").splitlines():
        baris = baris.strip()
        if not baris or baris.startswith("#") or "=" not in baris:
            continue
        kunci, nilai = baris.split("=", 1)
        os.environ.setdefault(kunci.strip(), nilai.strip().strip('"').strip("'"))


_muat_env(FOLDER / ".env")

# Profil Chrome khusus scraper. Login Google disimpan di sini (lihat `python -m scraper login`).
PROFIL = Path(os.getenv("SCRAPER_PROFIL") or FOLDER / ".browser-profile")
# Hasil pencarian: tiap pencarian satu folder berisi <nama>.xlsx (sheet Data, format SPK), foto/, menu/, data.json.
HASIL = Path(os.getenv("SCRAPER_HASIL") or BACKEND / "data" / "hasil")
HITUNG_GEMINI = FOLDER / ".gemini-hitung.json"
# Data induk yang dibaca SPK: semua kafe dari semua pencarian, tanpa duplikat (dibuat `python -m scraper gabung`).
INDUK = Path(os.getenv("SCRAPER_INDUK") or BACKEND / "data" / "kafe.xlsx")
FOTO_INDUK = INDUK.parent / "foto"
MENU_INDUK = INDUK.parent / "menu"

FOTO_UKURAN = (500, 700)  # piksel, rasio 5:7 untuk kartu di web SPK


def foto_nama(nama: str, link_maps: str) -> str:
    """Nama file foto kafe: <nama>-<6 huruf sha1 dari tautan>.jpg (unik walau nama kafe kembar)."""
    kode = hashlib.sha1(str(link_maps or nama).encode()).hexdigest()[:6]
    return f"{slug(nama)[:40] or 'tempat'}-{kode}.jpg"


def nama_aman(id_: str) -> str:
    """Id kafe (kode tempat Google, mis. 0x2e7a...:0x3877...) jadi aman untuk nama file. Sama dengan layanan.nama_aman."""
    return "".join(c if c.isalnum() else "_" for c in str(id_))


def menu_nama(nama: str, link_maps: str, item: str) -> str:
    """Foto menu sumber harga: <nama>-<kode>-americano.jpg"""
    return foto_nama(nama, link_maps).replace(".jpg", f"-{item}.jpg")


# ---------- Foto menu per kafe: data/menu/menu-<id>-NN.jpg (id = kode tempat Google dari tautan Maps) ----------
# Dipakai bersama oleh scraping, menu Admin, kolom foto_menu di Excel, dan pembacaan harga. Berkas lama dari menu
# Admin bernama admin-<id>-N.jpg tetap dibaca.

def _id_dari_link(link_maps: str) -> str:
    from .parse import kunci_tempat

    return nama_aman(kunci_tempat(link_maps))


def berkas_foto_menu(link_maps: str) -> list[Path]:
    if not link_maps or not MENU_INDUK.is_dir():
        return []
    awal = _id_dari_link(link_maps)
    return sorted(MENU_INDUK.glob(f"menu-{awal}-*.jpg")) or sorted(MENU_INDUK.glob(f"admin-{awal}-*.jpg"))


def foto_menu_tersimpan(link_maps: str) -> list[bytes]:
    return [p.read_bytes() for p in berkas_foto_menu(link_maps)]


def nama_foto_menu(link_maps: str, ke: int) -> str:
    return f"menu-{_id_dari_link(link_maps)}-{ke:02d}.jpg"


def simpan_foto_menu(link_maps: str, fotos) -> list[str]:
    """Ganti semua foto menu kafe ini dengan `fotos` (list kosong = hapus semuanya; None = biarkan). -> nama berkas."""
    if fotos is None or not link_maps:
        return [p.name for p in berkas_foto_menu(link_maps)]
    MENU_INDUK.mkdir(parents=True, exist_ok=True)
    awal = _id_dari_link(link_maps)
    for lama in [*MENU_INDUK.glob(f"menu-{awal}-*.jpg"), *MENU_INDUK.glob(f"admin-{awal}-*.jpg")]:
        lama.unlink()
    nama = []
    for i, isi in enumerate(fotos, start=1):
        n = nama_foto_menu(link_maps, i)
        (MENU_INDUK / n).write_bytes(isi)
        nama.append(n)
    return nama
