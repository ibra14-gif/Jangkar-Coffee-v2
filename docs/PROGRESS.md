# Status pekerjaan

Cara menjalankan dan gambaran proyek ada di [README](../README.md); rumus ada di [METODE.md](METODE.md).

## Sudah ada

- [x] Beranda (Vite + React): hero 3D yang menjelaskan alur kerja, tombol **Mulai** membuka halaman aplikasi (`#/app`)
- [x] Halaman aplikasi React: upload Excel dan foto, lokasi (ketik, lokasi saya, klik peta), mode harga Hemat/Bebas, filter, carousel kartu foto yang bisa digeser, tabel yang bisa diurut, peta, rincian perhitungan fuzzy
- [x] API FastAPI (`backend/api.py`): semua hitungan lewat Python; tes API dan tes inti fuzzy (20 tes)
- [x] Inti fuzzy Tsukamoto di `backend/fuzzy_core.py`; alur data di `backend/rekomendasi.py` dipakai bersama oleh API dan Streamlit
- [x] Template data baru dari scraping (kolom `foto`, tanpa `mu_*`); keanggotaan harga dihitung di Python
- [x] Struktur proyek dibagi `backend/`, `frontend/`, `docs/`
- [x] Aplikasi Streamlit lama tetap ada sebagai cadangan (`backend/app.py`)
- [x] Tabel di web: urut per kolom dan lebar kolom bisa ditarik (klik dua kali untuk mengembalikan)
- [x] Logo jangkar yang menjulang dari cangkir kopi (`frontend/public/favicon.svg`, `backend/logo.svg`, dan navbar beranda)
- [x] Web menampilkan ajakan unggah bila server belum punya data bawaan
- [x] Berkas deploy backend: `render.yaml`, `backend/Dockerfile`, `backend/requirements-api.txt`, variabel `DATA_DIR`
- [x] Dua menu dalam satu web: **Rekomendasi** (filter kabupaten + kecamatan, mode "Pilih sendiri" untuk membandingkan kafe incaran) dan **Scraping** (lokal saja, `SCRAPER_AKTIF=1`; hasil otomatis masuk data induk `backend/data/kafe.xlsx`)
- [x] Kriteria harga fuzzy = harga pas Americano dari foto menu, himpunan relatif terhadap rata-rata wilayah (murah penuh ≤ 80%, mahal penuh ≥ 120%); Americano kosong diisi dari kafe dengan harga Latte sama/terdekat; kafe tanpa harga tampil tetapi tidak dirangking
- [x] Scraping mengambil **semua foto tab Menu** tiap kafe (penampil foto Maps, sampai 12, dikompres) ke `backend/data/menu/menu-<id>-NN.jpg`, dan membaca harga Americano/Latte dengan **OCR lokal** (`scraper/ocr.py`, RapidOCR; tanpa kuota) atau Gemini. Tab Menu Maps tidak punya harga berbentuk teks (kategori seperti "Classic" hanya nama item), jadi harga hanya dari foto
- [x] Menu **Admin** (`#/admin`, `/admin`): cari kafe tanpa harga, ambil foto tab Menu dari Google Maps lewat Chrome scraper (tanpa Gemini, laptop saja), isi harga Americano/Latte manual; disimpan di `harga_manual.csv` dan menggantikan harga Gemini
- [x] **Login admin** di server: alamat tersembunyi `/admin` (tidak ada di navigasi pengunjung), password ter-hash PBKDF2 di `ADMIN_PASSWORD_HASH`, token sesi HMAC 8 jam, 5 percobaan salah per 15 menit per IP. Di laptop tanpa password tetap bisa dengan `SCRAPER_AKTIF=1`/`ADMIN_AKTIF=1`
- [x] **Koreksi data scraping** dari Admin (**Edit data**): nama, kategori, kabupaten, kecamatan, alamat, rating, koordinat, buka 24 jam, atau sembunyikan; disimpan di `koreksi.csv` terpisah dari Excel scraping
- [x] **Sinkronisasi** laptop ↔ server: `python sinkron.py --server ...` (data induk bila berbeda, CSV harga/koreksi digabung dua arah dengan perubahan terbaru menang, foto yang belum ada), dan panel Sinkronisasi di Admin. Tulisan server masuk `DATA_DIR` di luar repo
- [x] `frontend/public/404.html`: alamat `/admin` di GitHub Pages dialihkan ke `#/admin`
- [x] Scraper Google Maps pindah ke Python (`backend/scraper`, dari proyek Node maps-place-scrape): wilayah/desa/lokasi+radius, 18 kata kunci, foto, harga menu lewat Gemini, gabung per kabupaten ke folder siap-SPK; `DATA_DIR` bisa menunjuk folder hasil (API memakai `.xlsx` apa pun di dalamnya)
- [x] Perhitungan fuzzy tahap demi tahap di halaman rekomendasi untuk presentasi: grafik keanggotaan, konsekuen per aturan, defuzzifikasi, simulasi geser jarak/rating/harga, layar penuh (`GET /api/simulasi`, `backend/penjelasan.py`)
- [x] Hard constraint dan soft constraint dibedakan di web: panel kiri dikelompokkan, dan panel hasil menampilkan kafe yang gugur per syarat, derajat soft kafe terpilih, tabel perbedaan, serta contoh kafe berskor tinggi yang gugur
- [x] Hard constraint jumlah ulasan minimal (25/50/100, bawaan tidak diatur); skor fuzzy tidak berubah

## Belum

- [ ] Commit, push, lalu di PythonAnywhere: `git pull`, buat `~/jangkar-data`, isi `DATA_DIR` dan `ADMIN_PASSWORD_HASH` di berkas WSGI, Reload (README bagian Deploy)
- [ ] Laporan harga dari pengunjung (antrean, disetujui admin) dan permintaan scan wilayah yang belum ada datanya
- [ ] Perpanjang web app PythonAnywhere tiap 3 bulan (tombol di tab Web)
- [x] Repo baru: https://github.com/mnbls/Jangkar-Coffee (web: https://mnbls.github.io/Jangkar-Coffee/)
- [ ] Hapus `backend/app.py` dan berkas Streamlit bila versi web sudah dipakai penuh

## Keputusan

- **Hosting backend:** PythonAnywhere (gratis, tanpa kartu kredit) dengan `wsgi_flask.py`. Render minta kartu, Hugging Face Spaces kini mewajibkan paket berbayar untuk Space Docker, dan FastAPI lewat adapter `a2wsgi` macet di PythonAnywhere karena server webnya tidak menjalankan thread. Logika API ada di `layanan.py` sehingga FastAPI (lokal) dan Flask (server) membalas sama; tes API menjalankan kasus yang sama ke keduanya.
- **Model:** dasar dari zip dosen (3 masukan, konsekuen monoton), bukan model 4 kriteria berbobot dari repo SpotWise lama. 5 aturan aslinya diganti 6 aturan berpasangan karena urutan skornya terbalik (METODE.md bagian 6); Himpunan dekat/jauh juga diubah: dari batas 2–10 km menjadi 0–10 km, supaya kafe di bawah 2 km tidak seri. Himpunan harga diubah dari murah/sedang/mahal (mahal naik dari rata-rata ke 110%) menjadi murah/mahal (80–120% rata-rata), karena yang lama hampir tegas dan himpunan murah tidak memengaruhi skor. Ketiga perubahan ini belum dikonfirmasi ke dosen.
- **Perhitungan wajib Python:** ketentuan tugas. Frontend tidak menghitung skor; ia hanya mengirim input dan menampilkan hasil dari API.
- **Satu web:** beranda dan aplikasi dalam satu proyek React, dipisah lewat hash (`#/`, `#/app`) supaya jalan di GitHub Pages tanpa pengaturan server.
- **Hitung ulang otomatis:** tiap input berubah, web memanggil API lagi (jeda 350 ms, permintaan lama dibatalkan).
- **Tautan Google Maps:** dibentuk dari nama + alamat supaya langsung membuka kafenya. Kolom `link_maps` di Excel hanya berisi teks "Buka di Maps", dan tautan koordinat saja ditolak.
- **Istilah:** UI memakai "kafe", bukan "kedai" atau "tempat". Nama fungsi internal `tsukamoto_tempat` sengaja tidak diganti.
- **Commit:** tanpa Claude sebagai contributor (author `SpotWise <noreply@github.com>`, tanpa trailer Co-Authored-By), dan hanya bila diminta.
- **Data:** `*.xlsx` tidak ikut git, kecuali `backend/data/coffee-depok-sleman.xlsx`; foto di `backend/data/foto/` ikut git. Alasannya: server hasil deploy langsung berisi data contoh. Foto berasal dari Google Maps, jadi periksa hak ciptanya sebelum repo dibuka untuk umum.

## Catatan teknis

- Backend dan web berjalan sendiri-sendiri: nyalakan `uvicorn api:app --port 8000` (dari `backend/`) dan `npm run dev` (dari `frontend/`).
- Streamlit menyimpan modul yang sudah diimpor: restart server setelah mengubah `tabel.py`, `carousel.py`, atau `fuzzy_core.py`. `uvicorn --reload` memuat ulang otomatis.
- Pages harus bersumber GitHub Actions. Dengan "Deploy from a branch", yang tampil kode mentah dan halamannya kosong.
- Di paket gratis, backend biasanya "tidur" bila lama tidak dipakai, jadi permintaan pertama bisa lambat.
- Scraper hanya jalan di laptop (Chrome terlihat, profil login Google, CAPTCHA oleh manusia); jangan dipasang di server. Profil Chrome hanya bisa dipakai satu proses: tutup Chrome yang memakai profil itu sebelum `python -m scraper`.
- **Harga Americano (keputusan pemilik):** menggantikan kategori harga per orang dari Maps. Per 2026-11-26 baru 7 dari 683 kafe di data induk punya harga Americano/Latte (kuota Gemini gratis habis), jadi sebagian besar kafe belum dirangking sampai harganya dilengkapi (tombol "Lengkapi harga", atau diperbaiki di sistem lain).
- **Data induk + foto di repo publik:** keputusan pemilik (foto berasal dari Google Maps).
