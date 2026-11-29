# Jangkar Coffee

Sistem pendukung keputusan (SPK) yang merekomendasikan **kafe terbaik** dari data Google Maps dengan metode **Fuzzy Tsukamoto**.
Seluruh perhitungan (jarak, keanggotaan fuzzy, inferensi, defuzzifikasi) ditulis dengan **Python**. Web React hanya menampilkan hasilnya.

```
Data kafe (scraping Google Maps → .xlsx + foto)
        │
        ▼
 Backend Python (FastAPI): baca data → jarak (Haversine) → fuzzifikasi → 6 aturan IF-THEN → defuzzifikasi
        │  JSON
        ▼
 Web React: carousel kartu foto yang bisa digeser, tabel, peta, rincian perhitungan
```

## Struktur

```
.
├── backend/                 Python
│   ├── fuzzy_core.py        inti fuzzy (tanpa dependensi UI): Haversine, keanggotaan harga, Tsukamoto
│   ├── rekomendasi.py       alur data → skor: baca Excel, hitung, saring, rincian perhitungan
│   ├── layanan.py           logika API tanpa kerangka web (validasi, unggahan, bentuk JSON)
│   ├── api.py               API FastAPI untuk lokal (memakai layanan.py)
│   ├── wsgi_flask.py        API yang sama dalam Flask (WSGI murni) untuk PythonAnywhere
│   ├── app.py               aplikasi Streamlit lama (cadangan, memakai rekomendasi.py yang sama)
│   ├── carousel.py, tabel.py, logo.svg, .streamlit/   khusus aplikasi Streamlit
│   ├── requirements-api.txt dependensi API saja; requirements.txt = API + Streamlit; requirements-dev.txt = tes
│   ├── Dockerfile           image API untuk layanan berbasis Docker (Fly.io, Render, dsb.)
│   ├── data/                satu Excel contoh dan foto hasil scraping (ikut git, lihat data/README.md)
│   ├── scraper/             pengambil data kafe dari Google Maps (Playwright), hanya di laptop sendiri; lihat bagian Scraper
│   └── tests/               tes unit: fuzzy_core, API, dan fungsi murni scraper
├── frontend/                Web: Vite + React 19 + TypeScript + Tailwind v4
│   └── src/
│       ├── components/ui/   syntra-hero.tsx (hero beranda)
│       ├── components/app/  CarouselKafe, TabelHasil, PetaKafe, FormPreferensi, fuzzy/ (perhitungan bergrafik)
│       ├── pages/           AplikasiPage.tsx
│       ├── lib/api.ts       klien API
│       └── demo.tsx         pengatur halaman: #/ beranda, #/app aplikasi
├── docs/
│   ├── METODE.md            rumus dan aturan fuzzy secara rinci
│   └── PROGRESS.md          status pekerjaan dan keputusan
├── render.yaml              blueprint Render untuk backend
└── .github/workflows/       deploy web ke GitHub Pages
```

## Menjalankan di lokal

Butuh Python 3.11+ dan Node 22+. Buka dua terminal.

**1. Backend Python** (http://localhost:8000):

```powershell
cd backend
pip install -r requirements.txt
uvicorn api:app --port 8000
```

**2. Web** (http://localhost:5174):

```powershell
cd frontend
npm install
npm run dev
```

Buka http://localhost:5174, lalu klik **Mulai**. Halaman aplikasi ada di `#/app`.
Bila API tidak di `localhost:8000`, set `VITE_API_URL` (mis. `$env:VITE_API_URL = "https://api-kamu.example.com"`) sebelum `npm run dev` atau `npm run build`.

**Tes Python:**

```powershell
cd backend
pip install -r requirements-dev.txt
python -m unittest discover tests
```

**Build web:** `cd frontend; npm run build` (hasilnya di `frontend/dist`).

**Aplikasi Streamlit lama** (opsional): `cd backend; streamlit run app.py`.

## API

| Endpoint | Fungsi |
|---|---|
| `GET /api/health` | cek server hidup |
| `GET /api/meta` | ringkasan data bawaan: sumber, jumlah, kecamatan, titik tengah |
| `POST /api/rekomendasi` | hitung skor tiap kafe dari lokasi pengguna, kembalikan yang terbaik |
| `GET /api/simulasi` | tahap demi tahap Tsukamoto untuk satu masukan (query: jarak_km, rating, harga, rata, hemat): titik grafik, rumus berisi angka, aturan, defuzzifikasi |
| `GET /foto/<nama>` | foto dari `backend/data/foto/` |
| `GET /api/scraper/status` | apakah menu Scraping aktif, pekerjaan terakhir, kuota Gemini |
| `POST /api/scraper/cari` | mulai scraping (JSON: desa, kecamatan, kabupaten, lat, lng, radius_km, maks, saring, ambil_harga); hanya `SCRAPER_AKTIF=1` |
| `POST /api/scraper/isi-harga` | mulai pembacaan harga menu untuk data induk (JSON: maks) |
| `GET /api/scraper/pekerjaan/<id>` | progres dan log pekerjaan scraping |
| `POST /api/admin/login` | login admin (JSON: password) → token sesi 8 jam; dibatasi 5 percobaan salah per 15 menit per IP |
| `GET /api/admin/sesi` | cek token masih berlaku |
| `GET /api/admin/kafe` | daftar kafe untuk diisi harga/dikoreksi (query: kabupaten, kecamatan, cari, status kosong/terisi/manual/koreksi/tersembunyi/semua, offset, limit) |
| `POST /api/admin/harga` | simpan harga manual (JSON: id, harga_americano, harga_latte; keduanya null = hapus) |
| `POST /api/admin/koreksi` | koreksi data scraping (JSON: id, ubah: {nama_maps, kategori, kabupaten, kecamatan, alamat, rating, lat, lng, buka_24_jam, sembunyikan}; nilai "" = kembali ke data scraping; `{reset: true}` = hapus semua koreksi kafe itu) |
| `GET /api/admin/sinkron` | ringkasan data di backend ini: data induk (sha1, jumlah kafe), jumlah harga manual/koreksi, daftar foto |
| `POST /api/admin/sinkron/data` | ganti data induk `kafe.xlsx` (multipart: berkas) |
| `POST /api/admin/sinkron/csv` | gabung `harga_manual.csv` / `koreksi.csv` (multipart: berkas); per kafe perubahan terbaru menang; membalas isi gabungan |
| `POST /api/admin/sinkron/foto` | unggah foto kafe (multipart: foto, maksimal 40 per kiriman; hanya JPEG/PNG/WebP asli) |
| `GET /api/admin/sinkron/unduh/<nama>` | unduh `kafe.xlsx`, `harga_manual.csv`, atau `koreksi.csv` |
| `POST /api/admin/foto-menu` | ambil semua foto tab Menu satu kafe dari Google Maps (JSON: id); butuh `SCRAPER_AKTIF=1` |
| `POST /api/admin/baca-harga` | usulan harga Americano/Latte dari foto menu kafe itu dengan OCR lokal (JSON: id); tidak disimpan |
| `GET /menu/<nama>` | foto menu di `backend/data/menu/` |

`POST /api/rekomendasi` menerima `multipart/form-data`:
`lat`, `lng` (wajib), `hemat` (true/false), `maks_km`, `kabupaten`, `kecamatan`, `jenis`, `pilihan` (id kafe; semuanya boleh berulang), `hanya_24`, `min_ulasan` (0 = tidak diatur), `limit` (1–30),
serta `berkas` (Excel, opsional) dan `foto` (gambar, boleh banyak). Tanpa `berkas`, dipakai data bawaan di `backend/data/`.
Balasannya berisi daftar kafe terurut lengkap dengan skor, tautan Maps dan rute, serta rincian perhitungan tiap aturan.
Dokumentasi interaktif otomatis ada di http://localhost:8000/docs.

Batas unggahan: Excel 10 MB, foto 5 MB per berkas (maksimal 40).
Semua endpoint `/api/admin/*` (kecuali login) butuh header `Authorization: Bearer <token>` bila `ADMIN_PASSWORD_HASH` diisi.

Variabel lingkungan:
- `ADMIN_PASSWORD_HASH`: hash password admin (buat dengan `python auth_admin.py`). Diisi = menu Admin aktif dengan login. Jangan simpan di git.
- `DATA_DIR`: folder yang boleh ditulis (koreksi, harga manual, hasil sinkronisasi). Berkas yang tidak ada di sana dibaca dari `backend/data`. Di server, isi dengan folder di luar repo supaya `git pull` tidak bentrok.
- `CORS_ORIGINS`: asal yang boleh memanggil API, pisahkan dengan koma; bawaannya semua asal.
- `SCRAPER_AKTIF=1` / `ADMIN_AKTIF=1`: hanya di laptop; menyalakan menu Scraping/Admin tanpa password.

## Menu: Rekomendasi, Scraping, dan Admin

**Rekomendasi** (`#/app`): pilih kabupaten/kota dan kecamatan, tentukan lokasi, lalu sistem menilai kafe dengan Fuzzy Tsukamoto.
Dua cara memilih: **Rekomendasi** (semua kafe di wilayah itu dinilai) atau **Pilih sendiri** (centang kafe incaran,
sistem mengurutkan di antaranya; pilihan tersimpan di browser). Filter jarak, jenis, 24 jam, dan jumlah ulasan minimal berlaku di keduanya.
Kriteria harga = harga pas **Americano** dari foto menu (lihat [docs/METODE.md](docs/METODE.md)); kafe tanpa harga tampil tetapi tidak dirangking.

**Scraping** (`#/scraping`): menambah data dari Google Maps bila wilayah belum ada. Hanya muncul bila backend dijalankan di laptop
dengan `SCRAPER_AKTIF=1`, karena butuh Chrome yang terlihat dengan profil login Google (dan CAPTCHA diselesaikan manusia).
Isi desa/kecamatan/kabupaten atau ambil lokasi + jarak jangkauan, lalu **Mulai scraping**. Hasilnya otomatis masuk data induk
`backend/data/kafe.xlsx` dan langsung bisa dinilai. Untuk tiap kafe, scraper mengambil **semua foto tab Menu** (sampai 12, lewat
penampil foto Maps; dikompres ±200 KB per foto, disimpan di `backend/data/menu/`) dan membaca harga Americano/Latte dari foto itu
dengan **OCR lokal** (RapidOCR, tanpa internet dan tanpa kuota) atau Gemini. Yang disimpan per kafe hanya **foto utama kafe**
(`backend/data/foto/`) dan **halaman menu yang memuat Americano/Café Latte** (`backend/data/menu/`); halaman makanan dan minuman lain
dibuang setelah dibaca. Tanpa pembaca harga (OCR belum terpasang, harga dimatikan, atau kuota Gemini habis), semua foto menu disimpan
supaya bisa dibaca nanti. Tombol **Lengkapi harga** melakukan hal yang sama untuk
kafe di data induk yang belum punya harga (foto yang sudah ada dibaca langsung). Hasil OCR adalah tebakan mesin: periksa di menu Admin.

Cara OCR mencari harga: baris yang isinya hanya "Americano", "Long Black", "Black", atau "Kopi Hitam" (boleh + Hot/Ice), dan "Latte",
"Cafe/Caffe Latte" (atau "White" bila tidak ada Latte), lalu angka harga pertama di kanannya pada baris yang sama (kolom Regular).
Varian campuran (Americano Lemon, Caramel Latte, dsb.) dilewati. Bila muncul beberapa kali, diambil yang termurah.

```powershell
cd backend
pip install -r requirements.txt -r requirements-scraper.txt
copy scraper\.env.example scraper\.env       # isi GEMINI_API_KEY untuk harga menu
python -m scraper login                      # sekali: login Google di jendela yang terbuka, lalu tutup jendelanya
$env:SCRAPER_AKTIF="1"; uvicorn api:app --port 8000
```

**Admin** (`#/admin` atau alamat `/admin`): mengisi harga Americano dan Café Latte secara manual, **tanpa Gemini dan tanpa kuota**.
Cari kafe (filter kabupaten, kecamatan, nama/alamat, status "Belum ada harga"), klik **Ambil foto menu** (Chrome scraper mengambil
semua foto tab Menu kafe itu dan menampilkannya, klik untuk memperbesar), klik **Baca harga otomatis** (OCR mengisi kolom sebagai usulan)
atau baca sendiri, periksa, ketik/koreksi (`18000`, `18.000`, atau `18k`), lalu **Simpan**. Kafe itu langsung ikut dirangking. Harga manual disimpan di `backend/data/harga_manual.csv` (ikut git, jadi server
online memakai harga yang sama) dan **menggantikan** harga dari Gemini; kosongkan kedua kolom lalu Simpan untuk menghapusnya.
Di laptop, Admin terbuka tanpa password dengan `SCRAPER_AKTIF=1` (atau `ADMIN_AKTIF=1` untuk mengisi harga tanpa mengambil foto menu).
Di server online, Admin terbuka lewat alamat tersembunyi **`/admin`** (https://mnbls.github.io/Jangkar-Coffee/admin) dan **wajib login**;
menu Admin tidak tampil di navigasi pengunjung. Yang bisa dilakukan di server: isi harga, **Edit data** (perbaiki nama, kategori,
kabupaten, kecamatan, alamat, rating, koordinat, buka 24 jam, atau sembunyikan yang bukan kafe), dan **Sinkronisasi data**.
Ambil foto menu dan OCR tetap hanya di laptop. Koreksi disimpan di `koreksi.csv`, terpisah dari Excel hasil scraping, jadi tidak hilang
saat data induk disusun ulang; tombol **Kembalikan ke data scraping** menghapusnya.

**Sinkronisasi laptop ↔ server** (dari laptop, folder `backend/`):

```powershell
python sinkron.py --server https://mnbls.pythonanywhere.com --coba   # lihat rencananya dulu
python sinkron.py --server https://mnbls.pythonanywhere.com
```

Data induk `kafe.xlsx` dikirim bila isinya berbeda (laptop = sumber hasil scraping); `harga_manual.csv` dan `koreksi.csv` digabung dua arah
(per kafe, perubahan terbaru menang, lalu kedua sisi menyimpan hasilnya, termasuk koreksi yang dibuat di web online); foto yang belum ada
di server dikirim bertahap. Hal yang sama bisa dilakukan sebagian dari panel **Sinkronisasi data** di halaman Admin.

Scraper juga bisa dijalankan dari terminal (fungsi yang sama dengan menu Scraping, lihat `backend/scraper/tugas.py`):

```powershell
python -m scraper cari --kecamatan Ceper --kabupaten Klaten [--desa X] [--maks 5] [--semua] [--pembaca ocr|gemini] [--tanpa-harga] [--tanpa-menu]
python -m scraper cari --lat -7.7829 --lng 110.3671 --radius 3
python -m scraper isi-harga [--maks 30] [--pembaca ocr|gemini]   # harga menu untuk data induk (atau: isi-harga <nama-pencarian>)
python -m scraper gabung [--dari <folder>]     # susun ulang data induk; --dari membaca hasil scraper lama
python -m scraper periksa [--tanpa-foto]       # cek ulang 4 isian utama + lengkapi foto kafe; tulis data/hasil/cek-kafe.xlsx
```

- Tiap pencarian memakai 18 kata kunci (cafe untuk nugas, wifi kencang, buka 24 jam, dst.) dan menggabungkan hasilnya tanpa duplikat.
  Kecamatan dan kabupaten diambil dari alamat asli; tempat di luar wilayah dibuang kecuali opsi itu dimatikan.
- **Excel data induk** (`backend/data/kafe.xlsx`) diawali kolom utama: `nama_maps`, `foto` (foto kafe), `foto_menu` (satu lembar menu
  yang memuat Americano dan Latte), `harga_americano`, `harga_latte`, dan `kelengkapan` ("Lengkap" atau yang masih kurang).
  `python -m scraper periksa` membaca ulang semua foto menu dengan OCR (harga yang berubah dicatat di `catatan_cek`), mengambil foto
  kafe yang hilang, dan membuat `backend/data/hasil/cek-kafe.xlsx` berisi gambar kecil foto kafe dan foto menu di sebelah harganya.
- Tiap pencarian juga disimpan utuh di `backend/data/hasil/<nama>/` (tidak ikut git), dengan `data.json` untuk melanjutkan harga menu.
- Data induk dan fotonya (`backend/data/kafe.xlsx`, `backend/data/foto/`) ikut git, jadi server online memakai data yang sama
  (tanpa menu Scraping). Scraping melanggar ketentuan Google; pakai secukupnya.

## Data

Aplikasi membaca file Excel hasil scraping (sheet `Data`) dari `backend/data/` atau dari unggahan.
Kolom wajib: `nama_maps, rating, lat, lng`. Kolom `foto` berisi nama file gambar di `backend/data/foto/`.
Rincian kolom ada di [backend/data/README.md](backend/data/README.md).

## Metode singkat

Tiga masukan fuzzy: **jarak** (dekat/jauh), **rating** (tinggi/rendah), dan **harga Americano** (murah/mahal, relatif terhadap rata-rata wilayah).
Enam aturan IF-THEN berpasangan, operator AND = min dan OR = max, skor akhir z = Σ(α·z) / Σα, dengan nilai 0–100.
Mode **Hemat** menurunkan skor kafe yang mahal, mode **Bebas** mengabaikan harga.
Rumus lengkap: [docs/METODE.md](docs/METODE.md).

## Deploy

- **Web:** GitHub Pages lewat GitHub Actions. Di pengaturan repo, **Pages → Source** harus **GitHub Actions**.
  Isi variabel repo `API_URL` (Settings → Secrets and variables → Actions → Variables) dengan alamat backend; nilainya dipakai saat build sebagai `VITE_API_URL`.
- **Backend (yang dipakai): PythonAnywhere** di https://mnbls.pythonanywhere.com, gratis tanpa kartu kredit.
  Server web PythonAnywhere tidak menjalankan thread Python, jadi FastAPI (lewat adapter ASGI→WSGI) macet di sana.
  Karena itu dipakai `wsgi_flask.py`: endpoint dan bentuk JSON-nya sama dengan `api.py`, logikanya sama-sama dari `layanan.py`.
  1. Daftar akun Beginner di https://www.pythonanywhere.com/registration/register/beginner/
  2. **Consoles → Bash**:
     ```bash
     git clone https://github.com/mnbls/Jangkar-Coffee.git jangkar
     python3.11 -m pip install --user flask pandas openpyxl
     ```
  3. **Web → Add a new web app → Next → Manual configuration → Python 3.11 → Next.**
  4. Buat hash password admin **di laptop** (dari folder `backend/`): `python auth_admin.py`. Simpan password-nya di pengelola password.
  5. Ganti seluruh isi **WSGI configuration file** (`/var/www/<username>_pythonanywhere_com_wsgi.py`) dengan (berkas ini tidak ikut git):
     ```python
     import os
     import sys
     os.environ["DATA_DIR"] = "/home/mnbls/jangkar-data"  # di luar repo: koreksi & hasil sinkronisasi
     os.environ["ADMIN_PASSWORD_HASH"] = "pbkdf2_sha256$..."  # hasil langkah 4
     sys.path.insert(0, "/home/mnbls/jangkar/backend")
     from wsgi_flask import app as application  # noqa: E402,F401
     ```
  6. Klik **Reload** di tab Web, lalu cek `https://mnbls.pythonanywhere.com/api/health`.
  7. Memperbarui kode: di Bash console `cd ~/jangkar && git pull`, lalu **Reload**. Data dari menu Admin aman di `~/jangkar-data`.

  Akun gratis harus diperpanjang dengan tombol **Run until 3 months from today** di tab Web, kalau tidak web app dimatikan.
  Error saat jalan terlihat di **Error log** di tab Web.
- **Backend (alternatif berbayar atau butuh kartu):** Render memakai `render.yaml`; layanan berbasis Docker memakai `backend/Dockerfile`.
  Hugging Face Spaces kini mewajibkan paket berbayar untuk Space Docker. Cara umum lainnya: dari folder `backend/`, `pip install -r requirements-api.txt`, lalu `uvicorn api:app --host 0.0.0.0 --port $PORT`.

  Set `CORS_ORIGINS` ke alamat web (mis. `https://mnbls.github.io`), lalu isi variabel repo `API_URL` dengan alamat backend dan jalankan ulang workflow web.
  Versi Flask diuji di lokal dengan server WSGI satu-thread; `render.yaml` dan `Dockerfile` belum pernah dijalankan di layanannya.
- **Data di server:** data di git (`backend/data/kafe.xlsx`, `foto/`) dipakai sebagai dasar; perubahan dari menu Admin dan hasil
  `python sinkron.py` disimpan di `DATA_DIR` dan didahulukan. Tanpa data sama sekali, web meminta pengguna mengunggah Excel.
- **Halaman `/admin` di GitHub Pages:** Pages tidak mengenal rute itu, jadi `frontend/public/404.html` mengalihkannya ke `#/admin`.

Status dan rencana: [docs/PROGRESS.md](docs/PROGRESS.md).
