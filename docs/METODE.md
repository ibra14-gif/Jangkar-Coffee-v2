# Metode: Fuzzy Tsukamoto

Implementasi: `backend/fuzzy_core.py`. Tes: `backend/tests/test_fuzzy_core.py`.

## 1. Jarak

Jarak pengguna ke kafe dihitung dengan rumus Haversine (km), dari koordinat pengguna dan kolom `lat`, `lng`.

## 2. Fuzzifikasi

Semua fungsi keanggotaan linier. `clamp(x)` membatasi nilai ke 0–1.

| Variabel | Himpunan | Rumus |
|---|---|---|
| Jarak (km) | Dekat | `clamp((10 − jarak) / 8)` |
|  | Jauh | `clamp((jarak − 2) / 8)` |
| Rating | Tinggi | `clamp((rating − 4,2) / 0,8)` |
|  | Rendah | `clamp((5,0 − rating) / 0,8)` |
| Harga Americano (Rp) | Murah | 1 sampai 80% rata-rata wilayah, turun linier ke 0 tepat di rata-rata |
|  | Mahal | 0 sampai rata-rata, naik linier ke 1 di 110% rata-rata |
|  | Sedang | `1 − murah − mahal` (segitiga, puncak di rata-rata) |

### Keanggotaan harga

Harga yang dinilai adalah **harga pas satu cangkir Americano** dari foto menu kafe (`harga_americano`), bukan kategori
harga per orang dari Maps. Rumusnya di `keanggotaan_harga_pas()`:

- **Rata-rata** = rata-rata harga Americano semua kafe di wilayah yang dipilih (kabupaten, dan kecamatan bila dipilih).
  Jadi "murah" dan "mahal" relatif terhadap harga pasar wilayah itu.
- Murah penuh bila harga ≤ 80% rata-rata (20% di bawah), mahal penuh bila harga ≥ 110% rata-rata (10% di atas).
- **Kafe tanpa Americano tetapi punya Café Latte:** harga Americano-nya diambil dari kafe lain yang harga Latte-nya sama;
  bila tidak ada yang sama persis, dari kafe dengan harga Latte paling dekat (median bila ada beberapa). Ditandai "(dari Latte)".
- **Kafe tanpa Americano maupun Latte** tetap ditampilkan, tetapi **tidak dirangking** sampai harganya diisi.

Contoh: rata-rata Rp 20.000 → murah penuh ≤ Rp 16.000, mahal penuh ≥ Rp 22.000. Americano Rp 18.000 → murah 0,5, sedang 0,5, mahal 0.

Cara lama (rentang harga per orang dari Maps, `keanggotaan_harga()`) masih ada di kode untuk perbandingan, tetapi tidak dipakai lagi.

## 3. Inferensi (5 aturan, AND = min)

| Aturan | Kondisi | Konsekuen |
|---|---|---|
| R1 | dekat AND rating tinggi AND harga murah | skor tinggi |
| R2 | dekat AND rating tinggi AND harga sedang | skor tinggi |
| R3 | dekat AND rating tinggi AND harga mahal | rendah (mode **Hemat**) / tinggi (mode **Bebas**) |
| R4 | dekat AND rating rendah | skor rendah |
| R5 | jauh | skor rendah |

Kekuatan aturan α adalah nilai minimum dari semua premisnya (R5 hanya satu premis, jadi α = `jauh`).

## 4. Konsekuen monoton Tsukamoto

Skor 0–100. Setiap aturan menghasilkan nilai tegas z dari α-nya:

- konsekuen **tinggi**: `z = 100 · α`
- konsekuen **rendah**: `z = 100 · (1 − α)`

## 5. Defuzzifikasi

Rata-rata terbobot: `z* = Σ(α · z) / Σα`. Bila Σα = 0, skor 0.
Kafe diurutkan dari z* tertinggi.

## Filter (tegas, sebelum diurutkan)

Jarak maksimum, kecamatan, jenis kafe (`Kedai Kopi`, `Kafe`, `Lainnya`), dan hanya yang buka 24 jam.

## Catatan batas

- Batas himpunan (4,2 untuk rating, 10 km untuk jarak, dan seterusnya) adalah pilihan model, bukan hasil pembelajaran dari data. Ubah di `fuzzy_core.py` bila perlu, lalu perbarui tabel di atas.
- Skor hanya membandingkan kafe dalam satu kumpulan data. Skor 80 di satu kota tidak sebanding dengan skor 80 di kota lain.
