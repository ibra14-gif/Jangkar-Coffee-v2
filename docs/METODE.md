# Metode: Fuzzy Tsukamoto

Implementasi: `backend/fuzzy_core.py`. Tes: `backend/tests/test_fuzzy_core.py`.
Tampilan tahap demi tahap di web (grafik dan rumus berisi angka) disusun oleh `backend/penjelasan.py` dari fungsi yang sama.

## 1. Jarak

Jarak pengguna ke kafe dihitung dengan rumus Haversine (km), dari koordinat pengguna dan kolom `lat`, `lng`.

## 2. Fuzzifikasi

Semua fungsi keanggotaan linier. `clamp(x)` membatasi nilai ke 0–1.

| Variabel | Himpunan | Rumus |
|---|---|---|
| Jarak (km) | Dekat | `clamp((10 − jarak) / 10)` (penuh hanya di 0 km, habis di 10 km) |
|  | Jauh | `clamp(jarak / 10)` |
| Rating | Tinggi | `clamp((rating − 4,2) / 0,8)` |
|  | Rendah | `clamp((5,0 − rating) / 0,8)` |
| Harga Americano (Rp) | Mahal | `clamp((harga − 80% rata-rata) / (40% rata-rata))`: 0 sampai 80% rata-rata wilayah, 1 mulai 120% |
|  | Murah | `1 − mahal` |

### Keanggotaan harga

Harga yang dinilai adalah **harga pas satu cangkir Americano** dari foto menu kafe (`harga_americano`), bukan kategori
harga per orang dari Maps. Rumusnya di `keanggotaan_harga_pas()`:

- **Rata-rata** = rata-rata harga Americano semua kafe di wilayah yang dipilih (kabupaten, dan kecamatan bila dipilih).
  Jadi "murah" dan "mahal" relatif terhadap harga pasar wilayah itu.
- Murah penuh bila harga ≤ 80% rata-rata (20% di bawah), mahal penuh bila harga ≥ 120% rata-rata (20% di atas).
  Di antaranya bernilai sebagian; harga tepat di rata-rata bernilai murah 0,5 dan mahal 0,5.
- **Kafe tanpa Americano tetapi punya Café Latte:** harga Americano-nya diambil dari kafe lain yang harga Latte-nya sama;
  bila tidak ada yang sama persis, dari kafe dengan harga Latte paling dekat (median bila ada beberapa). Ditandai "(dari Latte)".
- **Kafe tanpa Americano maupun Latte** tetap ditampilkan, tetapi **tidak dirangking** sampai harganya diisi.

Contoh: rata-rata Rp 20.000 → murah penuh ≤ Rp 16.000, mahal penuh ≥ Rp 24.000. Americano Rp 18.000 → murah 0,75, mahal 0,25.

Batas sebelumnya (murah/sedang/mahal, mahal naik dari rata-rata ke 110%) membuat harga cocok hampir tegas: pada data
induk 287 kafe (rata-rata Rp 18.652), hanya 46 kafe bernilai di antara 0 dan 1, Rp 12.000 dan Rp 18.500 sama-sama
bernilai 1, dan himpunan murah tidak memengaruhi skor. Dengan batas 80–120%, 168 kafe bernilai sebagian.

Cara lama (rentang harga per orang dari Maps, `keanggotaan_harga()`) masih ada di kode untuk perbandingan, tetapi tidak dipakai lagi.

## 3. Inferensi (6 aturan, AND = min, OR = max)

Harga masuk ke aturan lewat satu derajat, **harga cocok**:

| Mode | Harga cocok | Harga tidak cocok |
|---|---|---|
| **Hemat** | `1 − mahal` (sama dengan murah) | `mahal` |
| **Bebas** | `1` (semua harga cocok) | `0` |

| Aturan | Kondisi | Konsekuen |
|---|---|---|
| R1 | dekat AND rating tinggi | skor tinggi |
| R2 | jauh OR rating rendah | skor rendah |
| R3 | dekat AND harga cocok | skor tinggi |
| R4 | jauh OR harga tidak cocok | skor rendah |
| R5 | rating tinggi AND harga cocok | skor tinggi |
| R6 | rating rendah OR harga tidak cocok | skor rendah |

Kekuatan aturan α adalah nilai minimum premisnya untuk AND, dan nilai maksimum untuk OR.

## 4. Konsekuen monoton Tsukamoto

Skor 0–100. Setiap aturan menghasilkan nilai tegas z dari α-nya:

- konsekuen **tinggi**: `z = 100 · α`
- konsekuen **rendah**: `z = 100 · (1 − α)`

## 5. Defuzzifikasi

Rata-rata terbobot: `z* = Σ(α · z) / Σα`. Bila Σα = 0, skor 0.
Kafe diurutkan dari z* tertinggi; bila sama, yang lebih dekat didahulukan.

## 6. Mengapa aturannya berpasangan

Skor harus **monoton**: kafe yang lebih dekat, ratingnya lebih tinggi, atau (mode Hemat) lebih murah tidak boleh
mendapat skor lebih rendah. Rancangan sebelumnya (5 aturan, hanya AND) melanggarnya. Contoh: kafe 0,75 km berrating
5,0 mendapat 0, sedangkan kafe 4 km berrating 4,6 yang lebih mahal mendapat 55.

Tiap pasangan berisi satu aturan "tinggi" dengan α = a, dan lawannya "rendah" dengan α = 1 − a, karena
`max(1 − x, 1 − y) = 1 − min(x, y)`. Maka:

- aturan tinggi: `α · z = a · 100a`
- aturan rendah: `α · z = (1 − a) · 100 · (1 − (1 − a)) = 100a(1 − a)`
- jumlah `α · z` pasangan = `100a`, jumlah α pasangan = `1`

Untuk ketiga pasangan, rata-rata terbobotnya menjadi:

`z* = 100 · [min(dekat, tinggi) + min(dekat, cocok) + min(tinggi, cocok)] / 3`

Tidak ada suku yang turun saat kriterianya membaik, jadi z* monoton. Dijaga oleh tes `Monoton`.

### Contoh hitungan

Jarak 4 km (dekat 0,6), rating 4,6 (tinggi 0,5), harga cocok 0,5. Ketiga nilai min = 0,5, sehingga keenam α = 0,5,
semua z = 50, dan z* = 50.

### Sifat yang perlu diketahui

- Satu kriteria yang buruk sepenuhnya tidak membuat skor 0: bila dua lainnya sempurna, skornya 33,33. Kafe yang jauh
  masih bisa mendapat nilai, jadi batasi dengan filter jarak maksimum.
- Harga di bawah 80% rata-rata tidak dibedakan lagi (semuanya cocok penuh); begitu juga harga di atas 120% (semuanya
  tidak cocok).
- Mode Bebas tidak dipengaruhi harga.
- Aturan dengan α = 0 berarti tidak aktif. Kolom z-nya tetap terisi (aturan "rendah" menunjukkan 100), tetapi
  `α · z = 0` sehingga tidak ikut menentukan skor.
- Skor 100 hanya bila jarak 0 km, rating 5,0, dan harga cocok penuh. Sebelumnya himpunan dekat bernilai penuh sampai
  2 km, sehingga kafe 0,2 km dan 1,8 km sama-sama mendapat 100.

## Hard constraint dan soft constraint

| | Hard constraint | Soft constraint |
|---|---|---|
| Isi | kabupaten/kota, kecamatan, jarak maksimum, jenis kafe (`Kedai Kopi`, `Kafe`, `Lainnya`), buka 24 jam, jumlah ulasan minimal, kafe yang dicentang (mode Pilih sendiri), wajib punya data harga | jarak (dekat/jauh), rating (tinggi/rendah), harga cocok |
| Nilai | lolos atau gugur | derajat 0 sampai 1 |
| Bila kurang terpenuhi | kafe tidak dirangking | skor turun |
| Bisa ditutupi kelebihan lain | tidak | bisa |
| Kode | `syarat_tegas()` di `rekomendasi.py` | `fuzzy_core.py` |

- **Jarak ada di keduanya:** batas maksimum menyaring, sedangkan dekat/jauh menilai kafe yang lolos.
- **Wilayah** juga menentukan rata-rata harga, sehingga menggeser himpunan murah/mahal.
- **Jumlah ulasan** (pilihan 25, 50, 100; bawaan tidak diatur) tidak masuk skor fuzzy. Gunanya menyingkirkan kafe
  yang ratingnya hanya didukung sedikit ulasan. Karena tegas, kafe berulasan 49 gugur pada batas 50 sedangkan yang
  berulasan 50 lolos; kafe tanpa catatan jumlah ulasan ikut gugur selama syarat ini aktif.
- Web menampilkan jumlah kafe yang gugur per syarat, dan contoh kafe berskor tinggi yang tetap gugur
  (`ringkasan_kendala()`).

## Catatan batas

- Batas himpunan (4,2 untuk rating, 10 km untuk jarak, dan seterusnya) adalah pilihan model, bukan hasil pembelajaran dari data. Ubah di `fuzzy_core.py` bila perlu, lalu perbarui tabel di atas.
- Skor hanya membandingkan kafe dalam satu kumpulan data. Skor 80 di satu kota tidak sebanding dengan skor 80 di kota lain.
