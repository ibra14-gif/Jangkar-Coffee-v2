"""Login admin: password ter-hash (PBKDF2-SHA256), token sesi bertanda tangan HMAC, dan batas percobaan login.

Password tidak pernah disimpan apa adanya. Server hanya menyimpan hash-nya di variabel lingkungan ADMIN_PASSWORD_HASH.
Membuat hash (di laptop, dari folder backend/):

    python auth_admin.py

Token tidak disimpan di server: isinya waktu kedaluwarsa + tanda tangan HMAC dengan kunci yang diturunkan dari hash
password. Mengganti password otomatis membatalkan semua sesi lama.
"""
import base64
import hashlib
import hmac
import os
import secrets
import threading
import time

from layanan import GalatLayanan

ITERASI = 260_000
MASA_SESI = 8 * 3600  # detik
MAKS_GAGAL = 5  # per alamat IP dalam JENDELA_GAGAL
JENDELA_GAGAL = 15 * 60


def _b64e(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


def _b64d(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def buat_hash(sandi: str, iterasi: int = ITERASI) -> str:
    garam = secrets.token_bytes(16)
    h = hashlib.pbkdf2_hmac("sha256", sandi.encode(), garam, iterasi)
    return f"pbkdf2_sha256${iterasi}${_b64e(garam)}${_b64e(h)}"


def cocok(sandi: str, simpanan: str) -> bool:
    try:
        algo, iterasi, garam, h = simpanan.split("$")
        if algo != "pbkdf2_sha256":
            return False
        hitung = hashlib.pbkdf2_hmac("sha256", sandi.encode(), _b64d(garam), int(iterasi))
        return hmac.compare_digest(hitung, _b64d(h))
    except (ValueError, TypeError):
        return False


class Auth:
    def __init__(self, hash_sandi: str | None = None):
        self.hash = (hash_sandi if hash_sandi is not None else os.getenv("ADMIN_PASSWORD_HASH", "")).strip() or None
        self._gagal: dict[str, list[float]] = {}
        self._kunci = threading.Lock()

    @property
    def aktif(self) -> bool:
        return self.hash is not None

    def _kunci_token(self) -> bytes:
        return hashlib.sha256(b"jangkar-coffee-token|" + self.hash.encode()).digest()

    def _tanda(self, isi: str) -> str:
        return hmac.new(self._kunci_token(), isi.encode(), hashlib.sha256).hexdigest()

    def login(self, sandi: str, ip: str = "-") -> dict:
        if not self.aktif:
            raise GalatLayanan(403, "Login admin belum diatur di server ini (ADMIN_PASSWORD_HASH).")
        sekarang = time.time()
        with self._kunci:
            gagal = [t for t in self._gagal.get(ip, []) if sekarang - t < JENDELA_GAGAL]
            self._gagal[ip] = gagal
            if len(gagal) >= MAKS_GAGAL:
                sisa = int(JENDELA_GAGAL - (sekarang - gagal[0])) // 60 + 1
                raise GalatLayanan(429, f"Terlalu banyak percobaan. Coba lagi dalam {sisa} menit.")
        if not sandi or not cocok(sandi, self.hash):
            with self._kunci:
                self._gagal.setdefault(ip, []).append(sekarang)
            raise GalatLayanan(401, "Password salah.")
        with self._kunci:
            self._gagal.pop(ip, None)
        habis = int(sekarang) + MASA_SESI
        isi = f"{habis}.{secrets.token_hex(8)}"
        return {"token": f"{isi}.{self._tanda(isi)}", "kedaluwarsa": habis}

    def periksa(self, token: str | None) -> bool:
        if not self.aktif or not token:
            return False
        try:
            habis, acak, tanda = token.split(".")
            return int(habis) > time.time() and hmac.compare_digest(tanda, self._tanda(f"{habis}.{acak}"))
        except ValueError:
            return False


if __name__ == "__main__":
    from getpass import getpass

    sandi = getpass("Password admin baru: ")
    if len(sandi) < 10:
        raise SystemExit("Password minimal 10 karakter.")
    if getpass("Ulangi password: ") != sandi:
        raise SystemExit("Password tidak sama.")
    print("\nSimpan baris ini sebagai variabel lingkungan ADMIN_PASSWORD_HASH (jangan dimasukkan ke git):\n")
    print(buat_hash(sandi))
