"""Sinkronkan data laptop ↔ server lewat API admin (butuh password admin server).

Dari folder backend/:

    python sinkron.py --server https://mnbls.pythonanywhere.com            # kirim yang berubah
    python sinkron.py --server https://mnbls.pythonanywhere.com --coba     # lihat rencananya saja

Yang dilakukan:
- data induk (data/kafe.xlsx): dikirim bila isinya berbeda dengan server (laptop = sumber hasil scraping);
- harga_manual.csv dan koreksi.csv: digabung dua arah, per kafe perubahan terbaru yang menang, lalu kedua sisi
  menyimpan hasil gabungannya (koreksi yang dibuat admin di web online ikut turun ke laptop);
- foto kafe (data/foto): yang belum ada di server dikirim bertahap.
Hanya memakai pustaka standar Python.
"""
import argparse
import getpass
import hashlib
import json
import os
import secrets
import sys
import urllib.error
import urllib.request
from pathlib import Path

BASE = Path(__file__).parent
DATA = Path(os.getenv("DATA_DIR", BASE / "data"))
FOTO_PER_KIRIM = 20
BAYTE_PER_KIRIM = 12 * 1024 * 1024


def _multipart(berkas: list[tuple[str, str, bytes]], batas: str) -> bytes:
    bagian = []
    for medan, nama, isi in berkas:
        bagian.append(
            f'--{batas}\r\nContent-Disposition: form-data; name="{medan}"; filename="{nama}"\r\n'
            f"Content-Type: application/octet-stream\r\n\r\n".encode() + isi + b"\r\n"
        )
    return b"".join(bagian) + f"--{batas}--\r\n".encode()


class Klien:
    def __init__(self, server: str):
        self.server = server.rstrip("/")
        self.token = None

    def minta(self, path, metode="GET", json_=None, berkas=None, mentah=False):
        kepala = {"User-Agent": "jangkar-coffee-sinkron"}
        badan = None
        if json_ is not None:
            badan = json.dumps(json_).encode()
            kepala["Content-Type"] = "application/json"
        if berkas:
            batas = secrets.token_hex(12)
            badan = _multipart(berkas, batas)
            kepala["Content-Type"] = f"multipart/form-data; boundary={batas}"
        if self.token:
            kepala["Authorization"] = f"Bearer {self.token}"
        req = urllib.request.Request(self.server + path, data=badan, method=metode, headers=kepala)
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                isi = r.read()
        except urllib.error.HTTPError as e:
            try:
                pesan = json.loads(e.read()).get("detail")
            except Exception:  # bukan JSON
                pesan = e.reason
            raise SystemExit(f"Gagal ({e.code}) {path}: {pesan}") from None
        except urllib.error.URLError as e:
            raise SystemExit(f"Server tidak terjangkau: {e.reason}") from None
        return isi if mentah else json.loads(isi or b"null")


def _sha1(p: Path) -> str:
    return hashlib.sha1(p.read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser(description="Sinkronkan data laptop ke server Jangkar Coffee.")
    ap.add_argument("--server", required=True, help="mis. https://mnbls.pythonanywhere.com")
    ap.add_argument("--coba", action="store_true", help="tampilkan rencana tanpa mengirim apa pun")
    ap.add_argument("--tanpa-data", action="store_true", help="jangan kirim data/kafe.xlsx")
    ap.add_argument("--tanpa-foto", action="store_true", help="jangan kirim foto")
    a = ap.parse_args()

    k = Klien(a.server)
    sandi = os.getenv("ADMIN_PASSWORD") or getpass.getpass("Password admin server: ")
    k.token = k.minta("/api/admin/login", "POST", {"password": sandi})["token"]
    s = k.minta("/api/admin/sinkron")
    print(f"Server: {s['data']['nama'] if s['data'] else 'tanpa data'}"
          f" ({s['data']['jumlah_kafe'] if s['data'] else 0} kafe), {len(s['foto'])} foto,"
          f" {s['harga_manual']} harga manual, {s['koreksi']} koreksi")

    # 1. Data induk
    lokal = DATA / "kafe.xlsx"
    if a.tanpa_data:
        print("Data induk: dilewati (--tanpa-data)")
    elif not lokal.is_file():
        print(f"Data induk: {lokal} tidak ada, dilewati")
    elif s["data"] and s["data"]["sha1"] == _sha1(lokal):
        print("Data induk: sudah sama")
    elif a.coba:
        print(f"Data induk: akan dikirim ({lokal.stat().st_size // 1024} KB)")
    else:
        r = k.minta("/api/admin/sinkron/data", "POST", berkas=[("berkas", "kafe.xlsx", lokal.read_bytes())])
        print(f"Data induk: terkirim, {r['jumlah_kafe']} kafe")

    # 2. CSV harga manual dan koreksi: gabung dua arah
    for nama in ("harga_manual.csv", "koreksi.csv"):
        p = DATA / nama
        if a.coba:
            print(f"{nama}: akan digabung dua arah" + ("" if p.is_file() else " (laptop belum punya, akan diunduh)"))
            continue
        if p.is_file():
            r = k.minta("/api/admin/sinkron/csv", "POST", berkas=[("berkas", nama, p.read_bytes())])
            p.write_text(r["isi"], encoding="utf-8")
            print(f"{nama}: digabung, {r['jumlah']} baris di kedua sisi")
        else:
            isi = k.minta(f"/api/admin/sinkron/unduh/{nama}", mentah=True)
            if isi.count(b"\n") > 1:
                p.write_bytes(isi)
                print(f"{nama}: diunduh dari server")
            else:
                print(f"{nama}: kosong di kedua sisi")

    # 3. Foto yang belum ada di server
    folder = DATA / "foto"
    if a.tanpa_foto or not folder.is_dir():
        print("Foto: dilewati")
        return
    ada = set(s["foto"])
    kirim = sorted(p for p in folder.iterdir() if p.is_file() and p.name not in ada and not p.name.endswith(".tmp"))
    print(f"Foto: {len(kirim)} belum ada di server")
    if a.coba or not kirim:
        return
    terkirim, kelompok, ukuran = 0, [], 0
    for i, p in enumerate(kirim):
        isi = p.read_bytes()
        kelompok.append(("foto", p.name, isi))
        ukuran += len(isi)
        if len(kelompok) >= FOTO_PER_KIRIM or ukuran >= BAYTE_PER_KIRIM or i == len(kirim) - 1:
            r = k.minta("/api/admin/sinkron/foto", "POST", berkas=kelompok)
            terkirim += len(r["tersimpan"])
            if r["dilewati"]:
                print(f"  dilewati (bukan gambar/terlalu besar/nama tidak aman): {', '.join(r['dilewati'])}")
            print(f"  {terkirim}/{len(kirim)} terkirim", flush=True)
            kelompok, ukuran = [], 0
    print("Selesai.")


if __name__ == "__main__":
    sys.exit(main())
