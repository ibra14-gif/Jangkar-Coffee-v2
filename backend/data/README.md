# Data kafe

```
backend/data/
├── kafe.xlsx                    ← data induk: semua kafe hasil scraping, tanpa duplikat; ikut git, dibaca SPK
├── harga_manual.csv             ← harga Americano/Latte yang diisi lewat menu Admin; ikut git, menggantikan harga di kafe.xlsx
├── foto/                        ← foto kafe yang namanya ada di kolom `foto`; ikut git
├── menu/                        ← foto menu (sumber harga Gemini dan yang diambil lewat menu Admin); tidak ikut git
├── hasil/                       ← tiap pencarian scraper + ringkasan per kabupaten; tidak ikut git
└── coffee-depok-sleman.xlsx     ← data contoh lama (10 kafe); dipakai bila kafe.xlsx tidak ada
```

Data induk dibuat dan diperbarui oleh scraper (`python -m scraper gabung`, atau otomatis setelah tiap pencarian dari menu
Scraping). Pengguna juga bisa mengunggah Excel dan foto sendiri lewat web; unggahan menggantikan data induk untuk permintaan itu saja.
Foto berasal dari Google Maps; pemilik repo memutuskan foto ikut ke repo publik dan server.

Sheet `Data`, kolom wajib: `nama_maps, rating, lat, lng`.
Kolom yang dipakai bila ada: `harga_americano, harga_latte` (kriteria harga fuzzy), `kabupaten, kecamatan` (filter wilayah),
`foto, kategori, alamat, buka_24_jam, link_maps` (id kafe diambil dari kode tempat Google di tautan ini).
Kafe tanpa `harga_americano` maupun `harga_latte` tampil tetapi tidak dirangking.
Kolom `foto_menu` di `kafe.xlsx` berisi nama file foto menu kafe itu di `menu/` (diambil lewat menu Admin atau dibaca Gemini); klik selnya untuk membuka foto pertama. Diperbarui otomatis setelah Admin mengambil foto menu.
