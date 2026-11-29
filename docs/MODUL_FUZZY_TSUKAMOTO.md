# Modul Belajar: Logika Fuzzy Tsukamoto di Jangkar Coffee

Modul ini menjelaskan dari nol bagaimana web Jangkar Coffee memberi skor pada kafe: teorinya, aturannya, hitungannya,
dan kode yang menjalankannya.

Rumus ringkas untuk acuan ada di [METODE.md](METODE.md). Nomor baris kode di modul ini sesuai dengan kode saat modul
ditulis; bila kode berubah, cari nama fungsinya.

## Daftar isi

1. [Gambaran besar](#1-gambaran-besar)
2. [Dasar logika fuzzy](#2-dasar-logika-fuzzy)
3. [Fuzzy Tsukamoto](#3-fuzzy-tsukamoto)
4. [Penerapan di web ini](#4-penerapan-di-web-ini)
5. [Apa penentu utama tingginya skor?](#5-apa-penentu-utama-tingginya-skor)
6. [Hard constraint dan soft constraint](#6-hard-constraint-dan-soft-constraint)
7. [Hitungan manual dengan data asli](#7-hitungan-manual-dengan-data-asli)
8. [Membaca kodenya](#8-membaca-kodenya)
9. [Alur lengkap dari klik sampai tampil](#9-alur-lengkap-dari-klik-sampai-tampil)
10. [Latihan soal](#10-latihan-soal)
11. [Kamus istilah](#11-kamus-istilah)

Urutan belajar yang disarankan: bagian 1 sampai 5 untuk paham konsepnya, bagian 7 untuk membuktikan dengan tangan,
lalu bagian 8 dan 9 untuk kodenya.

---

## 1. Gambaran besar

Pertanyaan yang dijawab web ini: **"Dari lokasi saya, kafe mana yang paling cocok?"**

Tiga hal dinilai untuk tiap kafe:

| Masukan | Asal angka | Contoh |
|---|---|---|
| **Jarak** | Dihitung dari lokasimu ke koordinat kafe | 2,47 km |
| **Rating** | Data Google Maps | 4,9 |
| **Harga Americano** | Dibaca dari foto menu | Rp 12.000 |

Hasilnya satu **skor 0 sampai 100**. Kafe diurutkan dari skor tertinggi.

```text
Data kafe (Excel)      Lokasi dan pilihanmu
        \                    /
         v                  v
  1. Hitung jarak tiap kafe
  2. Hitung rata-rata harga Americano di wilayah terpilih
  3. Fuzzy Tsukamoto untuk tiap kafe  ->  skor 0..100     (soft constraint)
  4. Buang kafe yang tidak memenuhi syarat wajib          (hard constraint)
  5. Urutkan dari skor tertinggi
         |
         v
  Daftar rekomendasi, peta, dan rincian perhitungan
```

Semua perhitungan dilakukan **Python** di backend. Tampilan web (React) hanya mengirim pilihanmu dan menampilkan
jawabannya.

---

## 2. Dasar logika fuzzy

### 2.1 Logika tegas dan logika fuzzy

**Logika tegas** (crisp) hanya mengenal ya atau tidak. Misalnya aturan "dekat = jaraknya paling jauh 5 km":

- 4,9 km → dekat
- 5,1 km → tidak dekat

Selisih 200 meter mengubah jawaban sepenuhnya. Manusia tidak berpikir begitu.

**Logika fuzzy** mengizinkan jawaban "agak" dengan angka antara 0 dan 1:

| Jarak | Seberapa "dekat"? |
|---|---|
| 0 km | 1,0 (sangat dekat) |
| 2,5 km | 0,75 (cukup dekat) |
| 5 km | 0,5 (setengah dekat) |
| 10 km | 0,0 (tidak dekat) |

### 2.2 Istilah inti

| Istilah | Arti | Contoh di web ini |
|---|---|---|
| **Variabel** | Hal yang diukur | jarak, rating, harga |
| **Himpunan fuzzy** | Kata sifat untuk variabel | dekat, jauh, rating tinggi |
| **Derajat keanggotaan (μ)** | Seberapa kuat suatu nilai termasuk himpunan, 0 sampai 1 | μ dekat(2,5 km) = 0,75 |
| **Fungsi keanggotaan** | Rumus atau grafik yang mengubah nilai menjadi μ | (10 − jarak) / 10 |

μ dibaca "mu".

### 2.3 Fungsi keanggotaan linier

Web ini memakai garis lurus, bentuk paling sederhana. Ada dua arah:

```text
Naik   : μ = (x − batas_bawah) / (batas_atas − batas_bawah)
Turun  : μ = (batas_atas − x)  / (batas_atas − batas_bawah)
```

Hasilnya selalu dibatasi: di bawah 0 menjadi 0, di atas 1 menjadi 1.

### 2.4 Menggabungkan beberapa derajat

| Operator | Rumus | Cara membaca |
|---|---|---|
| **AND** (dan) | `min(a, b)` | Sekuat syarat yang paling lemah |
| **OR** (atau) | `max(a, b)` | Sekuat syarat yang paling kuat |
| **NOT** (bukan) | `1 − a` | Kebalikannya |

Contoh: μ dekat = 0,7 dan μ rating tinggi = 0,5.

- "dekat AND rating tinggi" = min(0,7; 0,5) = **0,5**
- "dekat OR rating tinggi" = max(0,7; 0,5) = **0,7**
- "NOT dekat" = 1 − 0,7 = **0,3**

### 2.5 Aturan IF-THEN

Pengetahuan ditulis sebagai kalimat:

> IF dekat AND rating tinggi THEN skor tinggi

Bagian setelah IF disebut **premis** (anteseden). Bagian setelah THEN disebut **konsekuen**. Seberapa kuat suatu
aturan berlaku disebut **α** (alfa) atau *fire strength*.

---

## 3. Fuzzy Tsukamoto

Metode Tsukamoto mengubah masukan tegas menjadi keluaran tegas dalam empat tahap:

```text
 angka masukan
      |
      v
 (1) Fuzzifikasi     angka -> derajat keanggotaan (0..1)
      |
      v
 (2) Inferensi       tiap aturan -> α (memakai min / max)
      |
      v
 (3) Nilai tiap aturan   α dibaca balik pada konsekuen -> z
      |
      v
 (4) Defuzzifikasi   rata-rata terbobot semua z -> satu skor
```

### 3.1 Ciri khas Tsukamoto: konsekuen monoton

Konsekuen tiap aturan adalah himpunan fuzzy yang grafiknya **monoton**, artinya terus naik atau terus turun.
Karena itu, untuk satu nilai α hanya ada **satu** nilai z yang cocok.

Di web ini skor berada di 0 sampai 100:

| Konsekuen | Bentuk | Fungsi keanggotaan | Dibaca balik menjadi |
|---|---|---|---|
| skor **tinggi** | naik | μ = z / 100 | **z = 100 · α** |
| skor **rendah** | turun | μ = 1 − z / 100 | **z = 100 · (1 − α)** |

```text
 skor tinggi                         skor rendah
 μ                                   μ
 1 |            /                    1 |\
   |          /                        |  \
 α |- - - - /                        α |- - \
   |      / :                          |    : \
 0 |____/___:______ z                0 |____:___\___ z
   0        z     100                  0    z    100
```

Contoh dengan α = 0,6:

- aturan "tinggi": z = 100 × 0,6 = **60**
- aturan "rendah": z = 100 × (1 − 0,6) = **40**

### 3.2 Defuzzifikasi: rata-rata terbobot

```text
        α1·z1 + α2·z2 + ... + αn·zn          Σ(α·z)
 z*  =  ----------------------------    =    ------
           α1 + α2 + ... + αn                  Σα
```

Aturan yang kuat (α besar) lebih berpengaruh. Aturan dengan α = 0 **tidak aktif** dan tidak berpengaruh.

### 3.3 Bedanya dengan metode lain

| Metode | Konsekuen aturan | Cara mendapat hasil |
|---|---|---|
| **Tsukamoto** | Himpunan fuzzy monoton | z tiap aturan, lalu rata-rata terbobot |
| Mamdani | Himpunan fuzzy bebas bentuk | Gabungkan daerahnya, cari titik berat |
| Sugeno | Konstanta atau persamaan | Rata-rata terbobot |

---

## 4. Penerapan di web ini

### 4.1 Jarak: dekat dan jauh

```text
dekat = (10 − jarak) / 10          jauh = jarak / 10          (dibatasi 0..1)

 μ        D = dekat, J = jauh, X = keduanya
1,00 | D                                       J
0,75 |           D                   J
0,50 |                     X
0,25 |           J                   D
0,00 | J                                       D
     +------------------------------------------
       0        2,5        5        7,5       10   km
```

### 4.2 Rating: tinggi dan rendah

```text
tinggi = (rating − 4,2) / 0,8      rendah = (5,0 − rating) / 0,8

 μ        T = tinggi, R = rendah, X = keduanya
1,00 | R                                       T
0,75 |           R                   T
0,50 |                     X
0,25 |           T                   R
0,00 | T                                       R
     +------------------------------------------
      4,2       4,4       4,6       4,8       5,0  rating
```

Rating 4,2 ke bawah dianggap rendah penuh.

### 4.3 Harga: murah dan mahal (relatif)

"Mahal" tidak memakai angka tetap. Patokannya **rata-rata harga Americano di wilayah yang dipilih**.

```text
mahal = (harga − 0,8·rata) / (1,2·rata − 0,8·rata)     (dibatasi 0..1)
murah = 1 − mahal

 μ        U = murah, M = mahal, X = keduanya
1,00 | U                                       M
0,75 |           U                   M
0,50 |                     X
0,25 |           M                   U
0,00 | M                                       U
     +------------------------------------------
      80%       90%       100%      110%     120%  dari rata-rata
```

| Harga dibanding rata-rata | ≤ 80% | 90% | 100% | 110% | ≥ 120% |
|---|---|---|---|---|---|
| murah | 1 | 0,75 | 0,5 | 0,25 | 0 |
| mahal | 0 | 0,25 | 0,5 | 0,75 | 1 |
| **harga cocok** (mode Hemat) | **1** | **0,75** | **0,5** | **0,25** | **0** |

Contoh bila rata-rata Rp 20.000: murah penuh ≤ Rp 16.000, mahal penuh ≥ Rp 24.000.

**Mengapa 80% sampai 120%?** Rancangan sebelumnya memakai murah, sedang, dan mahal, dengan harga cocok yang baru turun
di antara 100% dan 110% rata-rata. Pada 287 kafe, hanya 46 yang bernilai sebagian; sisanya 1 atau 0, hampir seperti
syarat wajib. Rp 12.000 dan Rp 18.500 dinilai sama. Dengan batas 80% dan 120%, 168 kafe bernilai sebagian. Angka 80%
dan 120% tetap pilihan perancang model, bukan hasil pembelajaran dari data.

### 4.4 Harga cocok dan dua mode

Aturan tidak memakai murah/mahal secara langsung, melainkan satu derajat **harga cocok**:

| Mode | harga cocok | harga tidak cocok |
|---|---|---|
| **Hemat** | 1 − mahal | 1 − harga cocok |
| **Bebas** | selalu 1 | selalu 0 |

Dalam mode Hemat, harga cocok sama dengan derajat murah: penuh sampai 80% rata-rata, 0,5 tepat di rata-rata, dan 0
mulai 120%.

### 4.5 Enam aturan

| Aturan | IF | Operator | THEN |
|---|---|---|---|
| R1 | dekat **AND** rating tinggi | min | skor tinggi |
| R2 | jauh **OR** rating rendah | max | skor rendah |
| R3 | dekat **AND** harga cocok | min | skor tinggi |
| R4 | jauh **OR** harga tidak cocok | max | skor rendah |
| R5 | rating tinggi **AND** harga cocok | min | skor tinggi |
| R6 | rating rendah **OR** harga tidak cocok | max | skor rendah |

Polanya: tiap **dua** dari tiga kriteria mendapat sepasang aturan, satu "tinggi" dan lawannya "rendah".

| Pasangan | Kriteria |
|---|---|
| R1 dan R2 | jarak dan rating |
| R3 dan R4 | jarak dan harga |
| R5 dan R6 | rating dan harga |

### 4.6 Mengapa aturannya berpasangan?

Syarat wajar sebuah rekomendasi: **kafe yang lebih dekat, ratingnya lebih tinggi, atau lebih murah tidak boleh
mendapat skor lebih rendah.** Sifat ini disebut **monoton**. Pasangan aturan menjaminnya.

Misalkan α aturan "tinggi" = a. Karena `max(1 − x, 1 − y) = 1 − min(x, y)`, α aturan pasangannya = 1 − a. Lalu:

| Aturan | α | z | α · z |
|---|---|---|---|
| tinggi | a | 100a | 100a² |
| rendah | 1 − a | 100 · (1 − (1 − a)) = 100a | 100a − 100a² |
| **jumlah** | **1** | | **100a** |

Dua akibat yang terlihat di web:

1. Dua aturan dalam satu pasangan **selalu menghasilkan z yang sama**. Itu disengaja, bukan kesalahan.
2. Jumlah semua α selalu **3** (tiga pasangan, masing-masing 1).

Aturan Tsukamoto di buku sering hanya memakai AND. Operator OR = max juga operator fuzzy baku, dan di sini diperlukan
agar pasangan aturannya saling melengkapi.

---

## 5. Apa penentu utama tingginya skor?

### 5.1 Jawaban singkat

**Kriteria terlemah sebuah kafe paling menentukan skornya.**

Urutkan tiga derajat kebaikan kafe (dekat, rating tinggi, harga cocok) dari terkecil: **a ≤ b ≤ c**. Maka:

```text
        100 · (2a + b)
 skor = --------------
              3
```

| Kriteria | Pengaruh pada skor |
|---|---|
| **Terlemah (a)** | dua per tiga |
| **Menengah (b)** | sepertiga |
| **Terkuat (c)** | **tidak ada**, selama ia tetap yang terkuat |

### 5.2 Dari mana rumus ini?

Dari bagian 4.6, tiap pasangan menyumbang 100 × (min dua kriterianya), dan Σα = 3:

```text
 skor = 100 · [ min(a, b) + min(a, c) + min(b, c) ] / 3
      = 100 · [     a     +     a     +     b     ] / 3
```

Nilai terkecil `a` menang di dua pasangan, `b` menang di satu pasangan, dan `c` tidak pernah menjadi yang terkecil.

> Rumus pendek ini adalah sifat **rancangan aturan web ini**, bukan rumus Tsukamoto pada umumnya. Saat presentasi,
> tunjukkan tahapan lengkapnya, lalu pakai rumus pendek sebagai pemeriksaan.

### 5.3 Berapa nilai satu perubahan?

| Perubahan | Perubahan derajat |
|---|---|
| 1 km lebih dekat (antara 0 dan 10 km) | dekat + 0,1 |
| Rating + 0,1 (antara 4,2 dan 5,0) | rating tinggi + 0,125 |
| Harga turun 1% dari rata-rata (antara 80% dan 120%, mode Hemat) | harga cocok + 0,025 |
| Harga turun saat sudah di bawah 80% rata-rata | tidak berubah |

Artinya:

- **Rating sangat sensitif.** Selisih rating 0,1 setara dengan selisih jarak 1,25 km, atau selisih harga 5% dari
  rata-rata (sekitar Rp 930 bila rata-rata Rp 18.652).
- **Harga berubah bertahap.** Dari "cocok penuh" ke "tidak cocok" butuh kenaikan sebesar 40% dari rata-rata.

Kenaikan skor per +0,1 derajat: sekitar **6,67 poin** bila kriteria itu terlemah, **3,33 poin** bila menengah, dan
**0** bila terkuat. Ini berlaku selama urutan ketiga derajat tidak berubah.

### 5.4 Bukti pada satu kafe

Swasa Cafe: dekat 0,753; rating tinggi 0,875; harga cocok 1,000; **skor 79,35**.

| Andaikan | dekat | rating tinggi | harga cocok | Skor |
|---|---|---|---|---|
| 1 km lebih dekat | 0,853 | 0,875 | 1,000 | **86,02** (naik 6,67: yang terlemah membaik) |
| Rating 5,0 | 0,753 | 1,000 | 1,000 | **83,52** (naik 4,17: yang menengah membaik) |
| Rating 4,8 | 0,753 | 0,750 | 1,000 | **75,09** (turun) |
| Harga Rp 14.500 | 0,753 | 0,875 | 1,000 | **79,35** (tetap: masih di bawah 80% rata-rata) |
| Harga Rp 17.000 | 0,753 | 0,875 | 0,721 | **73,18** (harga menjadi yang terlemah) |
| Harga Rp 19.000 | 0,753 | 0,875 | 0,453 | **55,31** (turun jauh) |
| Harga Rp 23.000 | 0,753 | 0,875 | 0,000 | **25,09** (jatuh) |

Angka memakai rata-rata wilayah Rp 18.652.

### 5.5 Di data asli

Pada lokasi bawaan web, radius 10 km, mode Hemat, dari 218 kafe yang dirangking:

| Kriteria terlemah | Jumlah kafe |
|---|---|
| jarak | 101 |
| harga | 88 |
| rating | 29 |

Sepuluh teratas semuanya berating minimal 4,8, berjarak paling jauh 6,2 km, dan harga cocoknya minimal 0,59.
Angka ini bergantung pada lokasi dan data.

### 5.6 Yang memengaruhi dan yang tidak

| Memengaruhi skor | Tidak memengaruhi skor |
|---|---|
| Jarak dari lokasimu | Jumlah ulasan (hanya bisa menyaring) |
| Rating | Foto kafe |
| Harga Americano (mode Hemat) | Jenis kafe (hanya menyaring) |
| Pilihan wilayah (mengubah rata-rata harga) | Buka 24 jam (hanya menyaring) |
| Mode Hemat atau Bebas | Jarak maksimum (hanya menyaring) |

Bila dua kafe berskor sama, **yang lebih dekat** ditampilkan lebih dulu. Skor sama bisa terjadi walau satu kafe lebih
baik pada kriteria terkuatnya, karena kriteria terkuat tidak ikut dihitung.

---

## 6. Hard constraint dan soft constraint

| | Hard constraint | Soft constraint |
|---|---|---|
| Pertanyaan | Boleh ikut atau tidak? | Seberapa cocok? |
| Isi | wilayah, jarak maksimum, jenis kafe, buka 24 jam, jumlah ulasan minimal, kafe yang dicentang, wajib punya data harga | kedekatan, rating, kecocokan harga |
| Nilai | ya atau tidak | 0 sampai 1 |
| Bila gagal | kafe dibuang | skor turun |
| Bisa ditutupi kelebihan lain | tidak | bisa |

- Kafe berskor 90 yang tidak buka 24 jam tetap hilang bila kamu mewajibkan 24 jam.
- **Jarak ada di keduanya:** batas maksimum menyaring, sedangkan dekat/jauh menilai kafe yang lolos.
- Kriteria soft masih bisa saling menutupi sebagian. Bila satu kriteria nol dan dua lainnya sempurna, skornya 33,33.

### Jumlah ulasan minimal

Skor fuzzy hanya melihat angka rating, bukan berapa orang yang memberinya. Rating 5,0 dari 17 ulasan dinilai sama
dengan 5,0 dari 1.000 ulasan. Pilihan **Jumlah ulasan minimal** (25, 50, atau 100) menyingkirkan kafe yang
ratingnya baru didukung sedikit ulasan. Bawaannya **Semua**, yaitu syarat tidak diterapkan.

| Batas | Kafe yang gugur (dari 287) |
|---|---|
| 25 | 9 |
| 50 | 22 |
| 100 | 53 |

- Skor tidak berubah; yang berubah hanya siapa yang ikut dirangking.
- Syarat ini **tegas**: pada batas 50, kafe berulasan 49 gugur dan yang berulasan 50 lolos.
- Kafe yang jumlah ulasannya tidak tercatat ikut gugur selama syarat aktif.
- Rata-rata harga wilayah tidak terpengaruh, karena dihitung sebelum penyaringan.

---

## 7. Hitungan manual dengan data asli

Untuk mencocokkan: buka web, biarkan lokasi dan filter bawaan (semua wilayah, 10 km, mode Hemat). Lokasi bawaannya
sekitar −7,733521 ; 110,449860. Pilih kafe di panel **Perhitungan fuzzy Tsukamoto**. Hasil berubah bila data kafe
diperbarui.

### 7.1 Persiapan: rata-rata harga

Total harga Americano 287 kafe = Rp 5.353.000.

```text
rata        = 5.353.000 / 287 = 18.651,57
murah penuh = 0,8 × 18.651,57 = 14.921,25
mahal penuh = 1,2 × 18.651,57 = 22.381,88
```

### 7.2 Kafe 1: Swasa Cafe

Data: koordinat −7,755032 ; 110,444180, rating 4,9, harga Rp 12.000.

**Langkah 0. Jarak (rumus Haversine)**

```text
Δφ = selisih lintang dalam radian = −0,000375438
Δλ = selisih bujur  dalam radian = −0,000099129
a  = sin²(Δφ/2) + cos(φ1) · cos(φ2) · sin²(Δλ/2) = 0,00000003765
jarak = 2 × 6371 × asin(√a) = 2,4724 km
```

**Langkah 1. Fuzzifikasi**

| Derajat | Hitungan | Hasil |
|---|---|---|
| dekat | (10 − 2,4724) / 10 | 0,7528 |
| jauh | 2,4724 / 10 | 0,2472 |
| rating tinggi | (4,9 − 4,2) / 0,8 | 0,8750 |
| rating rendah | (5,0 − 4,9) / 0,8 | 0,1250 |
| mahal | (12.000 − 14.921,25) / (22.381,88 − 14.921,25) = −0,39 → dibatasi | 0 |
| harga cocok | 1 − 0 | 1 |
| harga tidak cocok | 1 − 1 | 0 |

**Langkah 2 dan 3. Inferensi dan nilai z**

| Aturan | α | z | α · z |
|---|---|---|---|
| R1 | min(0,7528; 0,8750) = 0,7528 | 100 × 0,7528 = 75,28 | 56,66 |
| R2 | max(0,2472; 0,1250) = 0,2472 | 100 × (1 − 0,2472) = 75,28 | 18,61 |
| R3 | min(0,7528; 1) = 0,7528 | 75,28 | 56,66 |
| R4 | max(0,2472; 0) = 0,2472 | 75,28 | 18,61 |
| R5 | min(0,8750; 1) = 0,8750 | 87,50 | 76,56 |
| R6 | max(0,1250; 0) = 0,1250 | 87,50 | 10,94 |
| **Jumlah** | **3,0000** | | **238,05** |

**Langkah 4. Defuzzifikasi**

```text
skor = 238,05 / 3 = 79,35
```

Bila angka di kolom α · z yang sudah dibulatkan dijumlahkan, hasilnya 238,04. Selisih 0,01 itu hanya pembulatan.

**Pemeriksaan cepat:** a = 0,7528 dan b = 0,8750, sehingga 100 × (2 × 0,7528 + 0,8750) / 3 = **79,35**. ✔

### 7.3 Kafe 2: Eastpresso Coffee and Space

Data: jarak 4,4035 km, rating 4,8, harga Rp 18.000 (sedikit di bawah rata-rata).

**Fuzzifikasi**

| Derajat | Hitungan | Hasil |
|---|---|---|
| dekat | (10 − 4,4035) / 10 | 0,5597 |
| jauh | 4,4035 / 10 | 0,4403 |
| rating tinggi | (4,8 − 4,2) / 0,8 | 0,7500 |
| rating rendah | (5,0 − 4,8) / 0,8 | 0,2500 |
| mahal | (18.000 − 14.921,25) / 7.460,63 | 0,4127 |
| harga cocok | 1 − 0,4127 | 0,5873 |

**Aturan**

| Aturan | α | z | α · z |
|---|---|---|---|
| R1 | min(0,5597; 0,7500) = 0,5597 | 55,97 | 31,32 |
| R2 | max(0,4403; 0,2500) = 0,4403 | 55,97 | 24,64 |
| R3 | min(0,5597; 0,5873) = 0,5597 | 55,97 | 31,32 |
| R4 | max(0,4403; 0,4127) = 0,4403 | 55,97 | 24,64 |
| R5 | min(0,7500; 0,5873) = 0,5873 | 58,73 | 34,50 |
| R6 | max(0,2500; 0,4127) = 0,4127 | 58,73 | 24,24 |
| **Jumlah** | **3,0000** | | **170,66** |

```text
skor = 170,66 / 3 = 56,89
```

### 7.4 Membandingkan peringkat

| Peringkat | Kafe | dekat | rating tinggi | harga cocok | Skor |
|---|---|---|---|---|---|
| 1 | Swasa Cafe | **0,753** | 0,875 | 1,000 | 79,35 |
| 2 | Semuda kopi Maguwoharjo | **0,646** | 0,875 | 1,000 | 72,23 |
| 3 | personality.KOPI HQ | **0,497** | 0,875 | 1,000 | 62,28 |
| 9 | Eastpresso Coffee and Space | **0,560** | 0,750 | 0,587 | 56,89 |

Angka tebal adalah kriteria terlemah. Eastpresso **lebih dekat** daripada personality.KOPI HQ (4,40 km dibanding
5,03 km), tetapi skornya lebih rendah: kriteria menengahnya hanya 0,587 (harga Rp 18.000), sedangkan milik
personality.KOPI HQ 0,875.

---

## 8. Membaca kodenya

### 8.1 Bekal Python singkat

| Tulisan | Arti |
|---|---|
| `def nama(x):` | membuat fungsi bernama `nama` dengan masukan `x` |
| `return nilai` | hasil yang dikeluarkan fungsi |
| `# teks` dan `"""teks"""` | catatan, tidak dijalankan |
| `min(a, b)`, `max(a, b)` | nilai terkecil, nilai terbesar |
| `{"dekat": 0.7}` | kamus (*dictionary*): pasangan nama dan nilai |
| `(a, b)` | tuple: daftar tetap |
| `[a, b]` | list: daftar yang bisa ditambah |
| `for x in daftar:` | ulangi untuk tiap isi daftar |
| `A if syarat else B` | pilih A bila syarat benar, selain itu B |

Python menulis desimal dengan titik: `4.2`, bukan `4,2`.

### 8.2 Peta berkas

| Berkas | Tugas |
|---|---|
| [fuzzy_core.py](../backend/fuzzy_core.py) | **Inti fuzzy**: rumus, aturan, perhitungan skor |
| [rekomendasi.py](../backend/rekomendasi.py) | Baca data, hitung semua kafe, saring, urutkan |
| [layanan.py](../backend/layanan.py) | Merangkai langkah untuk satu permintaan |
| [penjelasan.py](../backend/penjelasan.py) | Menyusun rumus dan titik grafik untuk panel perhitungan |
| [api.py](../backend/api.py) | Pintu masuk permintaan dari web (laptop) |
| [wsgi_flask.py](../backend/wsgi_flask.py) | Pintu masuk yang sama untuk server online |
| [AplikasiPage.tsx](../frontend/src/pages/AplikasiPage.tsx) | Halaman web rekomendasi |

### 8.3 `fuzzy_core.py` bagian demi bagian

#### A. `clamp`: membatasi 0 sampai 1 ([baris 5](../backend/fuzzy_core.py#L5))

```python
def clamp(x):
    return max(0.0, min(1.0, x))
```

`min(1.0, x)` memotong nilai di atas 1, lalu `max(0.0, ...)` memotong nilai di bawah 0.
Contoh: `clamp(1.78)` = 1, `clamp(-0.35)` = 0, `clamp(0.6)` = 0.6.

#### B. `haversine`: jarak di permukaan bumi ([baris 9](../backend/fuzzy_core.py#L9))

```python
def haversine(lat1, lng1, lat2, lng2):
    """Jarak dua titik di bumi dalam km."""
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))
```

`r` adalah jari-jari bumi dalam km. Derajat diubah ke radian, lalu rumus Haversine menghitung panjang busur antara dua
titik. Ini **jarak garis lurus**, bukan jarak tempuh jalan. `** 2` berarti pangkat dua.

#### C. Himpunan harga ([baris 19–36](../backend/fuzzy_core.py#L19-L36))

```python
BATAS_MURAH = 0.80  # murah penuh bila harga <= 80% rata-rata (20% di bawah rata-rata)
BATAS_MAHAL = 1.20  # mahal penuh bila harga >= 120% rata-rata (20% di atas rata-rata)


def batas_harga(rata):
    return BATAS_MURAH * rata, BATAS_MAHAL * rata


def keanggotaan_harga_pas(harga, rata):
    murah_penuh, mahal_penuh = batas_harga(rata)
    mahal = clamp((harga - murah_penuh) / (mahal_penuh - murah_penuh))
    return 1 - mahal, mahal
```

- Dua angka huruf besar adalah **konstanta**. Mengubahnya menggeser batas murah dan mahal.
- `batas_harga` mengubah persen menjadi rupiah.
- `mahal` memakai rumus naik, dan `murah` adalah kebalikannya (NOT mahal).
- Fungsi mengembalikan dua angka sekaligus: murah, mahal.

Fungsi `keanggotaan_harga` dan `label_harga` di bawahnya adalah **cara lama** yang tidak dipakai rekomendasi. Fungsi
lama itu masih memakai tiga himpunan (murah, sedang, mahal), jadi jangan tertukar.

#### D. Konstanta dan aturan ([baris 70–99](../backend/fuzzy_core.py#L70-L99))

```python
JARAK_MAKS_KM = 10  # dekat habis dan jauh penuh pada jarak ini
RATING_BAWAH = 4.2  # rating rendah penuh pada nilai ini atau di bawahnya
RATING_ATAS = 5.0  # rating tinggi penuh pada nilai ini

ATURAN = (
    ("AND", ("dekat", "rating_tinggi"), "tinggi"),
    ("OR", ("jauh", "rating_rendah"), "rendah"),
    ("AND", ("dekat", "cocok"), "tinggi"),
    ("OR", ("jauh", "tidak_cocok"), "rendah"),
    ("AND", ("rating_tinggi", "cocok"), "tinggi"),
    ("OR", ("rating_rendah", "tidak_cocok"), "rendah"),
)
```

`ATURAN` adalah **basis aturan**. Tiap baris berisi (operator, premis, konsekuen). Urutannya R1 sampai R6.

`NAMA_HIMPUNAN`, `_teks_aturan`, dan `RULES` hanya mengubah aturan itu menjadi kalimat untuk ditampilkan, sehingga
kalimat di web selalu sama dengan yang dihitung.

#### E. `harga_cocok` ([baris 102](../backend/fuzzy_core.py#L102))

```python
def harga_cocok(mu_mahal, hemat):
    return 1 - mu_mahal if hemat else 1.0
```

Mode Hemat memakai NOT mahal (sama dengan murah). Mode Bebas selalu 1, jadi harga tidak mengurangi skor.

#### F. `fuzzifikasi` dan `derajat` ([baris 107–121](../backend/fuzzy_core.py#L107-L121)), **tahap 1**

```python
def fuzzifikasi(jarak_km, rating):
    rentang_rating = RATING_ATAS - RATING_BAWAH
    return {
        "dekat": clamp((JARAK_MAKS_KM - jarak_km) / JARAK_MAKS_KM),
        "jauh": clamp(jarak_km / JARAK_MAKS_KM),
        "rating_tinggi": clamp((rating - RATING_BAWAH) / rentang_rating),
        "rating_rendah": clamp((RATING_ATAS - rating) / rentang_rating),
    }


def derajat(jarak_km, rating, mu_mahal, hemat=True):
    cocok = harga_cocok(mu_mahal, hemat)
    return {**fuzzifikasi(jarak_km, rating), "cocok": cocok, "tidak_cocok": 1 - cocok}
```

`fuzzifikasi` menghasilkan kamus berisi empat derajat. `derajat` menambahkan dua derajat harga. Tanda `**` berarti
"salin semua isi kamus tersebut ke sini".

#### G. `tsukamoto_tempat` ([baris 124](../backend/fuzzy_core.py#L124)), **jantung perhitungan**

```python
def tsukamoto_tempat(jarak_km, rating, mu_mahal, hemat=True):
    # 1) Fuzzifikasi
    mu = derajat(jarak_km, rating, mu_mahal, hemat)
    # 2) Inferensi
    zs = []
    for operator, premis, konsekuen in ATURAN:
        a = (min if operator == "AND" else max)(mu[p] for p in premis)
        # Konsekuen monoton: Tinggi -> z = 100*a ; Rendah -> z = 100*(1-a)
        zs.append((a, 100 * a if konsekuen == "tinggi" else 100 * (1 - a)))
    # 3) Defuzzifikasi: rata-rata terbobot
    den = sum(a for a, _ in zs)
    z = sum(a * zi for a, zi in zs) / den if den else 0.0
    return z, zs
```

| Baris kode | Maksudnya | Tahap Tsukamoto |
|---|---|---|
| `mu = derajat(...)` | ubah angka menjadi derajat | fuzzifikasi |
| `zs = []` | siapkan tempat hasil enam aturan | |
| `for operator, premis, konsekuen in ATURAN` | kerjakan aturan satu per satu | inferensi |
| `(min if operator == "AND" else max)(...)` | AND memakai min, OR memakai max; hasilnya α | inferensi |
| `100 * a if ... else 100 * (1 - a)` | baca balik konsekuen monoton menjadi z | nilai tiap aturan |
| `zs.append((a, ...))` | simpan pasangan (α, z) | |
| `den = sum(...)` | Σα | defuzzifikasi |
| `z = sum(a * zi ...) / den` | Σ(α·z) / Σα | defuzzifikasi |
| `if den else 0.0` | pengaman agar tidak membagi dengan nol | |
| `return z, zs` | skor akhir dan rincian tiap aturan | |

### 8.4 `rekomendasi.py`: menyiapkan data untuk banyak kafe

#### Harga yang kosong ([`isi_harga_americano`, baris 35](../backend/rekomendasi.py#L35))

Bila kafe tidak punya harga Americano tetapi punya Café Latte, harga Americano diambil dari **median** kafe lain yang
harga Latte-nya sama atau paling dekat. Kafe tanpa keduanya tidak diberi skor.

#### Membaca Excel ([`muat_data`, baris 91](../backend/rekomendasi.py#L91))

Membaca sheet `Data`, memeriksa kolom wajib (`nama_maps, rating, lat, lng`), membuang kafe ganda, menerapkan koreksi
dan harga dari menu Admin, lalu menyiapkan kolom `harga_kopi`.

#### Rata-rata harga ([`rata_harga`, baris 161](../backend/rekomendasi.py#L161))

```python
def rata_harga(df: pd.DataFrame):
    h = df["harga_kopi"].dropna()
    return float(h.mean()) if len(h) else None
```

`df` adalah tabel data (pandas). `dropna()` membuang harga kosong, `mean()` menghitung rata-rata.

#### Menghitung semua kafe ([`hitung`, baris 167](../backend/rekomendasi.py#L167))

```python
df["jarak_km"] = [haversine(lat, lng, a, b) for a, b in zip(df["lat"], df["lng"])]
mu = [keanggotaan_harga_pas(h, rata) if rata and pd.notna(h) else (None, None) for h in df["harga_kopi"]]
...
df["skor"] = pd.to_numeric([
    tsukamoto_tempat(r.jarak_km, r.rating, r.mu_mahal, hemat)[0]
    if r.mu_mahal is not None and pd.notna(r.mu_mahal) else None
    for r in df.itertuples()
], errors="coerce")
```

Untuk **tiap** kafe: hitung jarak, hitung derajat harga, lalu panggil `tsukamoto_tempat`. Angka `[0]` berarti ambil
skor akhirnya saja.

#### Hard constraint ([`syarat_tegas` baris 185](../backend/rekomendasi.py#L185), [`saring` baris 210](../backend/rekomendasi.py#L210))

`syarat_tegas` mendaftar semua syarat wajib. Tiap syarat punya fungsi `lolos` yang menjawab benar atau salah untuk tiap
kafe; `lambda` adalah cara menulis fungsi pendek satu baris.

```python
for s in syarat_tegas(maks_km, kecamatan, jenis, hanya_24, kabupaten, pilihan, min_ulasan):
    if s["lolos"]:
        df = df[s["lolos"](df)]
return df.sort_values(["skor", "jarak_km"], ascending=[False, True], na_position="last")
```

Tiap syarat aktif membuang kafe yang gagal. Baris terakhir mengurutkan: skor besar dulu, lalu jarak kecil dulu.

[`ringkasan_kendala`](../backend/rekomendasi.py#L219) menghitung berapa kafe gugur di tiap syarat, dan
[`rincian`](../backend/rekomendasi.py#L258) mengemas langkah perhitungan satu kafe.

### 8.5 `layanan.py`: satu permintaan dari awal sampai akhir

Isi utama [`hitung_rekomendasi` (baris 461)](../backend/layanan.py#L461):

```python
periksa_masukan(lat, lng, maks_km, limit, min_ulasan)  # tolak masukan tidak masuk akal
sumber, df = ambil_data(berkas)                         # data kafe
wilayah = saring_wilayah(df, kabupaten, kecamatan)
rata = rata_harga(wilayah)                              # patokan murah/mahal
df = hitung(df, lat, lng, hemat, rata)                  # skor fuzzy semua kafe
syarat = (maks_km, kecamatan, list(jenis), hanya_24, kabupaten, pilihan, min_ulasan)
terpilih = saring(df, *syarat)                          # hard constraint
dinilai = terpilih[terpilih["skor"].notna()]            # yang punya skor
```

Setelah itu hasil terbaik dikemas menjadi data JSON untuk dikirim ke web.

### 8.6 `api.py`: pintu masuk

| Alamat | Dipakai untuk |
|---|---|
| `GET /api/meta` | daftar wilayah dan titik awal peta |
| `POST /api/rekomendasi` | daftar rekomendasi berikut skornya |
| `GET /api/simulasi` | rincian tahap demi tahap untuk satu masukan |

```python
@app.get("/api/simulasi")
def simulasi(jarak_km: float, rating: float, harga: float, rata: float, hemat: bool = True):
    return layanan.simulasi(jarak_km, rating, harga, rata, hemat)
```

Baris `@app.get(...)` artinya: bila web meminta alamat ini, jalankan fungsi di bawahnya.

### 8.7 `penjelasan.py`: bahan grafik

Fungsi [`jelaskan` (baris 92)](../backend/penjelasan.py#L92) memanggil fungsi yang **sama** dari `fuzzy_core.py`, lalu
menambahkan teks rumus berisi angka (misalnya `min(0,753; 0,875) = 0,753`) dan titik-titik garis grafik. Tidak ada
rumus fuzzy tandingan, sehingga yang ditampilkan pasti sama dengan yang dihitung.

### 8.8 Tampilan web

| Berkas | Tugas |
|---|---|
| [FormPreferensi.tsx](../frontend/src/components/app/FormPreferensi.tsx) | panel kiri: hard dan soft constraint |
| [api.ts](../frontend/src/lib/api.ts) | mengirim permintaan ke Python |
| [PanelKendala.tsx](../frontend/src/components/app/PanelKendala.tsx) | perbandingan hard dan soft |
| [PenjelasanFuzzy.tsx](../frontend/src/components/app/fuzzy/PenjelasanFuzzy.tsx) | lima tahap perhitungan |
| [Grafik.tsx](../frontend/src/components/app/fuzzy/Grafik.tsx) | menggambar grafik dari angka kiriman Python |

### 8.9 Tes otomatis

[test_fuzzy_core.py](../backend/tests/test_fuzzy_core.py) memeriksa perhitungan, termasuk sifat monoton.
[test_penjelasan.py](../backend/tests/test_penjelasan.py) memeriksa bahwa angka di panel sama dengan skor.

```powershell
cd backend
.venv\Scripts\python.exe -m unittest tests.test_fuzzy_core tests.test_penjelasan -v
```

### 8.10 Coba sendiri

Dari folder `backend/`, jalankan `.venv\Scripts\python.exe`, lalu ketik:

```python
from fuzzy_core import keanggotaan_harga_pas, tsukamoto_tempat
mahal = keanggotaan_harga_pas(20000, 20000)[1]       # 0.5
skor, aturan = tsukamoto_tempat(3, 4.6, mahal)
print(round(skor, 2))                                # 50.0
for alfa, z in aturan:
    print(round(alfa, 3), round(z, 2))
```

Ketik `exit()` untuk keluar.

---

## 9. Alur lengkap dari klik sampai tampil

Misalnya kamu menggeser **jarak maksimum**:

| No | Yang terjadi | Kode |
|---|---|---|
| 1 | Panel kiri menyimpan nilai baru | `FormPreferensi.tsx` |
| 2 | Halaman menunggu 0,35 detik, lalu meminta hasil baru | `useEffect` di `AplikasiPage.tsx` |
| 3 | Permintaan dikirim ke `POST /api/rekomendasi` | `cariRekomendasi()` di `api.ts` |
| 4 | Backend menerima | `api.py` (online: `wsgi_flask.py`) |
| 5 | Data dibaca, rata-rata harga dihitung | `hitung_rekomendasi()` di `layanan.py` |
| 6 | Jarak dan skor tiap kafe dihitung | `hitung()` → `tsukamoto_tempat()` |
| 7 | Hard constraint diterapkan, hasil diurutkan | `saring()` |
| 8 | Hasil dikirim kembali sebagai JSON | `layanan.py` |
| 9 | Web menampilkan kartu, tabel, peta, panel | komponen React |
| 10 | Panel perhitungan meminta rincian kafe terpilih | `GET /api/simulasi` → `jelaskan()` |

Urutan pemanggilan fungsi fuzzy:

```text
hitung_rekomendasi
 ├─ rata_harga
 ├─ hitung
 │   ├─ haversine
 │   ├─ keanggotaan_harga_pas ── batas_harga, clamp
 │   └─ tsukamoto_tempat
 │        └─ derajat ── harga_cocok, fuzzifikasi ── clamp
 └─ saring ── syarat_tegas
```

---

## 10. Latihan soal

Kerjakan dulu, baru buka kuncinya. Untuk soal 1 sampai 6, rata-rata harga wilayah **Rp 20.000**.

**Soal 1.** Jarak 3 km dan rating 4,6. Hitung μ dekat, jauh, rating tinggi, dan rating rendah.

<details><summary>Kunci jawaban</summary>

- dekat = (10 − 3) / 10 = **0,7**
- jauh = 3 / 10 = **0,3**
- rating tinggi = (4,6 − 4,2) / 0,8 = **0,5**
- rating rendah = (5,0 − 4,6) / 0,8 = **0,5**

</details>

**Soal 2.** Harga Rp 21.000. Hitung mahal, murah, dan harga cocok (mode Hemat).

<details><summary>Kunci jawaban</summary>

Batas: 80% × 20.000 = 16.000 dan 120% × 20.000 = 24.000.

- mahal = (21.000 − 16.000) / 8.000 = **0,625**
- murah = 1 − 0,625 = **0,375**
- harga cocok = 1 − 0,625 = **0,375**

</details>

**Soal 3.** Jarak 1 km, rating 4,8, harga Rp 16.000, mode Hemat. Hitung α dan z keenam aturan, lalu skornya.

<details><summary>Kunci jawaban</summary>

Derajat: dekat 0,9; jauh 0,1; tinggi 0,75; rendah 0,25; cocok 1; tidak cocok 0.

| Aturan | α | z | α · z |
|---|---|---|---|
| R1 | min(0,9; 0,75) = 0,75 | 75 | 56,25 |
| R2 | max(0,1; 0,25) = 0,25 | 75 | 18,75 |
| R3 | min(0,9; 1) = 0,9 | 90 | 81 |
| R4 | max(0,1; 0) = 0,1 | 90 | 9 |
| R5 | min(0,75; 1) = 0,75 | 75 | 56,25 |
| R6 | max(0,25; 0) = 0,25 | 75 | 18,75 |
| Jumlah | 3 | | 240 |

Skor = 240 / 3 = **80**. Pemeriksaan: 100 × (2 × 0,75 + 0,9) / 3 = 80.

</details>

**Soal 4.** Data soal 1 dan 2 (3 km, 4,6, Rp 21.000). Berapa skor mode Hemat dan mode Bebas?

<details><summary>Kunci jawaban</summary>

- **Hemat:** derajat 0,7; 0,5; 0,375 → a = 0,375 dan b = 0,5 → 100 × 1,25 / 3 = **41,67**
- **Bebas:** harga cocok menjadi 1, derajat 0,7; 0,5; 1 → a = 0,5 dan b = 0,7 → 100 × 1,7 / 3 = **56,67**

</details>

**Soal 5.** Kafe berjarak 1 km, rating 4,4, harga Rp 15.000 (skor 46,67). Mana yang menaikkan skor lebih besar:
(a) rating menjadi 4,6, atau (b) jarak menjadi 0,5 km?

<details><summary>Kunci jawaban</summary>

Derajat awal: dekat 0,9; rating tinggi 0,25; cocok 1. **Rating adalah yang terlemah.**

- (a) rating tinggi menjadi 0,5 → 100 × (2 × 0,5 + 0,9) / 3 = **63,33**
- (b) dekat menjadi 0,95 → 100 × (2 × 0,25 + 0,95) / 3 = **48,33**

Pilihan (a). Memperbaiki kriteria terlemah jauh lebih berdampak.

</details>

**Soal 6.** Pada soal 5, harga diturunkan dari Rp 15.000 menjadi Rp 10.000. Apa yang terjadi pada skor?

<details><summary>Kunci jawaban</summary>

**Tetap.** Keduanya di bawah 80% rata-rata (Rp 16.000), sehingga harga cocok sudah 1.

</details>

**Soal 7.** Mengapa R1 dan R2 selalu menghasilkan z yang sama?

<details><summary>Kunci jawaban</summary>

α R2 selalu 1 − α R1, karena max(1 − x, 1 − y) = 1 − min(x, y). R2 berkonsekuen rendah, sehingga
z = 100 × (1 − α R2) = 100 × α R1, sama dengan z R1.

</details>

**Soal 8.** Golongkan sebagai hard atau soft constraint: (a) buka 24 jam, (b) rating tinggi, (c) jarak maksimum 5 km,
(d) kedekatan, (e) punya data harga.

<details><summary>Kunci jawaban</summary>

Hard: (a), (c), (e). Soft: (b), (d).

</details>

**Soal 9.** Berapa skor maksimum kafe yang harganya "tidak cocok" penuh dalam mode Hemat?

<details><summary>Kunci jawaban</summary>

a = 0 (harga), b paling besar 1 → 100 × (0 + 1) / 3 = **33,33**, yaitu bila dua kriteria lainnya sempurna.

</details>

**Soal 10.** Baris kode mana yang menerapkan operator AND dan OR?

<details><summary>Kunci jawaban</summary>

Di `tsukamoto_tempat` ([fuzzy_core.py baris 132](../backend/fuzzy_core.py#L132)):
`a = (min if operator == "AND" else max)(mu[p] for p in premis)`.

</details>

---

## 11. Kamus istilah

| Istilah | Arti singkat |
|---|---|
| Crisp (tegas) | nilai pasti, ya atau tidak |
| Fuzzy | nilai bertingkat 0 sampai 1 |
| Himpunan fuzzy | kelompok dengan keanggotaan bertingkat |
| μ | derajat keanggotaan |
| Fuzzifikasi | mengubah angka menjadi derajat keanggotaan |
| Anteseden / premis | bagian IF sebuah aturan |
| Konsekuen | bagian THEN sebuah aturan |
| α (fire strength) | kekuatan berlakunya aturan |
| Inferensi | menjalankan aturan |
| Monoton | terus naik atau terus turun |
| z | nilai tegas hasil satu aturan |
| Defuzzifikasi | menggabungkan hasil aturan menjadi satu angka |
| z* | skor akhir |
| Hard constraint | syarat wajib yang menyaring |
| Soft constraint | preferensi yang menilai |
| Median | nilai tengah dari data terurut |
| API | jalur komunikasi antara web dan backend |
| JSON | format data yang dikirim backend ke web |
