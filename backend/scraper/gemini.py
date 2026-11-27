"""Membaca harga Americano dan Café Latte dari foto menu lewat Gemini API (paket gratis Google AI Studio).

Kunci dibaca dari backend/scraper/.env (GEMINI_API_KEY). Tanpa kunci, fitur ini dilewati dan kolomnya kosong.
Pilihan: GEMINI_MODEL (default gemini-3.5-flash), GEMINI_RPD_LIMIT (batas permintaan per hari dari halaman rate limit AI Studio).

Permintaan dikirim satu per satu lewat satu thread latar (antre()), sehingga browser bisa terus membaca kafe berikutnya.
"""
import base64
import json
import os
import time
import urllib.error
import urllib.request
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import datetime
from zoneinfo import ZoneInfo

from .pengaturan import HITUNG_GEMINI

MODEL = os.getenv("GEMINI_MODEL") or "gemini-3.5-flash"
JEDA_DETIK = 7  # paket gratis dibatasi per menit; jeda ini menjaga di bawah batas
GAGAL = object()  # belum terbaca (kuota habis / model ramai / tanpa kunci): boleh dicoba lagi nanti. Beda dengan None = memang tidak ada harga.

PROMPT = """Berikut foto-foto dari tab Menu sebuah kafe (urutan foto dimulai dari 1). Cari harga DUA menu baku:
1. "americano": menu Americano polos (boleh tertulis "Americano", "Café Americano", "Ice Americano", "Hot Americano"). BUKAN varian campuran seperti Americano Lemon, Peachy Black, atau Americano + sirup/buah.
2. "latte": menu Café Latte polos (boleh tertulis "Café Latte", "Cafe Latte", "Coffee Latte", "Latte", "Ice Latte"). BUKAN latte berperisa atau bernama khusus seperti Caramel Latte, Vanilla Latte, Hazelnut Latte, Aren Latte, Java Latte, Matcha Latte, Butterscotch Latte, Double Shaken Latte.
Aturan untuk keduanya:
- Hanya pakai harga yang TERTULIS di foto. Jangan menebak. Kalau menu itu atau harganya tidak ada di foto, jawab ada_harga=false.
- Bila ada beberapa ukuran (M/L, Reg/Large) atau panas/dingin, ambil harga TERKECIL.
- Bila satu item punya DUA harga karena harga member/promo/diskon (mis. "Normal Price" putih dan "Member Price" merah, harga coret, "17" di samping "19"), ambil harga NORMAL (non-member, non-promo), bukan yang lebih murah. Pemilihan "terkecil" hanya untuk ukuran atau versi menu, tidak untuk harga member.
- Harga dalam rupiah penuh sebagai angka: "18k" atau "18K" = 18000, "18.000" = 18000, "18" pada menu rupiah ringkas = 18000.
- foto_ke = nomor foto tempat harga itu terbaca.
- varian = versi menu untuk harga yang kamu ambil: "panas", "dingin" (iced), "reguler" (tidak dibedakan), atau "tidak_jelas".
Untuk seluruh menu:
- termasuk_pajak: "tidak" bila foto menyebut harga belum termasuk pajak/PPN/service (mis. "belum termasuk pajak 10%"), "ya" bila menyebut sudah termasuk, "tidak_diketahui" bila tidak ada keterangan.
Jawab hanya JSON."""

_ITEM = {
    "type": "OBJECT",
    "properties": {
        "ada_harga": {"type": "BOOLEAN"},
        "harga": {"type": "INTEGER", "nullable": True},
        "foto_ke": {"type": "INTEGER", "nullable": True},
        "varian": {"type": "STRING", "enum": ["panas", "dingin", "reguler", "tidak_jelas"]},
    },
    "required": ["ada_harga"],
}
_SKEMA = {
    "type": "OBJECT",
    "properties": {
        "americano": _ITEM,
        "latte": _ITEM,
        "termasuk_pajak": {"type": "STRING", "enum": ["ya", "tidak", "tidak_diketahui"]},
    },
    "required": ["americano", "latte"],
}

_status = {"kuota_habis": False, "pakai_thinking": True}
_pekerja = ThreadPoolExecutor(max_workers=1, thread_name_prefix="gemini")


def ada_kunci() -> bool:
    return bool((os.getenv("GEMINI_API_KEY") or "").strip())


def _hari_ini() -> str:
    # Kuota harian Google di-reset tengah malam waktu Pasifik (±15.00 WIB).
    return datetime.now(ZoneInfo("America/Los_Angeles")).strftime("%Y-%m-%d")


def _baca_hitung() -> dict:
    try:
        d = json.loads(HITUNG_GEMINI.read_text())
        if d.get("tanggal") == _hari_ini():
            return d
    except (OSError, ValueError):
        pass
    return {"tanggal": _hari_ini(), "jumlah": 0}


def _tambah_hitung():
    d = _baca_hitung()
    d["jumlah"] += 1
    try:
        HITUNG_GEMINI.write_text(json.dumps(d))
    except OSError:
        pass  # hitungan hanya bantuan


def _batas_harian() -> int:
    try:
        return int(os.getenv("GEMINI_RPD_LIMIT") or 0)
    except ValueError:
        return 0


def status_kuota() -> dict:
    return {"dipakai": _baca_hitung()["jumlah"], "batas": _batas_harian(), "habis": _status["kuota_habis"]}


def rapikan_item(o, jumlah_foto):
    """Harga di luar Rp 3.000–150.000 dianggap salah baca."""
    try:
        harga = float((o or {}).get("harga"))
    except (TypeError, ValueError):
        return None
    if not o.get("ada_harga") or not 3000 <= harga <= 150_000:
        return None
    ke = o.get("foto_ke")
    return {
        "harga": int(harga),
        "foto_ke": ke if isinstance(ke, int) and 1 <= ke <= jumlah_foto else None,
        "varian": o.get("varian") or "tidak_jelas",
    }


def _kirim(isi: dict):
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent",
        data=json.dumps(isi).encode(),
        headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"].strip(), "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as res:
            return res.status, res.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(errors="replace")


def baca(fotos: list[bytes]):
    """Hasil: {americano, latte, pajak, model} (item {harga, foto_ke, varian} atau None), None bila tidak ada harga, atau GAGAL."""
    if not ada_kunci() or _status["kuota_habis"]:
        return GAGAL
    if not fotos:
        return None
    parts = [{"text": PROMPT}] + [{"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(b).decode()}} for b in fotos]
    kena_batas = False
    for percobaan in range(3):
        if _batas_harian() and _baca_hitung()["jumlah"] >= _batas_harian():
            _status["kuota_habis"] = True
            return GAGAL
        konfigurasi = {"responseMimeType": "application/json", "responseSchema": _SKEMA, "temperature": 0}
        if _status["pakai_thinking"]:
            # Mematikan "berpikir" mempercepat dan menghemat; model yang tidak mendukungnya menjawab 400.
            konfigurasi["thinkingConfig"] = {"thinkingBudget": 0}
        kode, teks_res = _kirim({"contents": [{"parts": parts}], "generationConfig": konfigurasi})
        _tambah_hitung()
        if kode == 400 and _status["pakai_thinking"]:
            _status["pakai_thinking"] = False
            continue
        if kode == 429 or kode >= 500:
            kena_batas = kena_batas or kode == 429
            time.sleep(15 * (percobaan + 1))
            continue
        if kode != 200:
            raise RuntimeError(f"Gemini {kode}: {teks_res[:160]}")
        j = json.loads(teks_res)
        teks = "".join(p.get("text", "") for p in (j.get("candidates") or [{}])[0].get("content", {}).get("parts", []))
        try:
            keluar = json.loads(teks)
        except ValueError:
            return GAGAL
        americano = rapikan_item(keluar.get("americano"), len(fotos))
        latte = rapikan_item(keluar.get("latte"), len(fotos))
        if not americano and not latte:
            return None
        return {"americano": americano, "latte": latte, "pajak": keluar.get("termasuk_pajak") or "tidak_diketahui", "model": MODEL}
    # Tiga kali gagal. Hanya 429 (kuota) yang menghentikan sisa proses; 5xx (model ramai) cuma melewati kafe ini.
    if kena_batas:
        _status["kuota_habis"] = True
        print(f"Kuota harian Gemini ({MODEL}) habis. Pembacaan harga dihentikan; ulangi setelah reset (±15.00 WIB) atau ganti GEMINI_MODEL.")
    else:
        print("Gemini sedang ramai (5xx): kafe ini dilewati.")
    return GAGAL


def _baca_berjeda(fotos):
    sebelum = _baca_hitung()["jumlah"]
    try:
        return baca(fotos)
    finally:
        if _baca_hitung()["jumlah"] > sebelum and not _status["kuota_habis"]:
            time.sleep(JEDA_DETIK)


def antre(fotos: list[bytes]) -> Future:
    """Masukkan ke antrean latar. Future.result() = sama dengan baca()."""
    return _pekerja.submit(_baca_berjeda, fotos)
