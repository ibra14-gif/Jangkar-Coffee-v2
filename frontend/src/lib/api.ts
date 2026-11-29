// Klien API Jangkar Coffee. Semua perhitungan fuzzy dijalankan di backend Python; di sini hanya mengirim dan menampilkan.

export const API_URL = String(import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/$/, '')

export interface Aturan {
  aturan: string
  alpha: number
  z: number
  alpha_z: number
}

export interface Perhitungan {
  harga: {
    americano: number
    sumber: 'americano' | 'latte'
    latte: number | null
    rata_rata: number
    murah_penuh: number
    mahal_penuh: number
  }
  fuzzifikasi: {
    dekat: number
    jauh: number
    rating_tinggi: number
    rating_rendah: number
    murah: number
    mahal: number
    cocok: number
  }
  aturan: Aturan[]
  z_akhir: number
}

/** Kafe di hasil. Yang belum punya harga Americano/Latte (tanpa_harga) tidak punya skor dan perhitungan. */
export interface KafeRingkas {
  id: string
  nama: string
  jenis: string
  kabupaten: string
  kecamatan: string
  alamat: string
  harga: string
  harga_americano: number | null
  harga_sumber: 'americano' | 'latte' | null
  rating: number
  jumlah_ulasan: number | null
  buka_24_jam: boolean
  jarak_km: number
  lat: number
  lng: number
  foto: string | null
  maps: string
  rute: string
}

export interface Kafe extends KafeRingkas {
  peringkat: number
  skor: number
  perhitungan: Perhitungan
}

export interface TitikPeta {
  nama: string
  lat: number
  lng: number
}

export interface Wilayah {
  kabupaten: string
  jumlah: number
  berharga: number
  /** Titik tengah (median) kafe di kabupaten ini: titik awal bila pengguna belum menentukan lokasinya. */
  pusat: { lat: number; lng: number }
  kecamatan: { nama: string; jumlah: number }[]
}

/** Hard constraint: berapa kafe gugur di tiap syarat, dan contoh kafe berskor tinggi yang gugur. Dihitung di Python. */
export interface Kendala {
  total: number
  langkah: { kunci: string; nama: string; nilai: string; aktif: boolean; gugur: number; tersisa: number }[]
  tersingkir: { nama: string; skor: number; jarak_km: number; alasan: string[] }[]
}

export interface Hasil {
  /** Tidak ada bila backend belum diperbarui. */
  kendala?: Kendala
  sumber: string
  mode: 'Hemat' | 'Bebas'
  total_data: number
  jumlah_wilayah: number
  jumlah: number
  jumlah_tanpa_harga: number
  harga_rata_rata: number | null
  harga_rata_label: string | null
  kecamatan_tersedia: string[]
  wilayah_tersedia: Wilayah[]
  hasil: Kafe[]
  tanpa_harga: KafeRingkas[]
  peta: TitikPeta[]
}

export interface KafeDaftar {
  id: string
  nama: string
  kabupaten: string
  kecamatan: string
  berharga: boolean
}

export interface Meta {
  tersedia: boolean
  sumber: string | null
  jumlah: number
  berharga?: number
  kecamatan: string[]
  jenis: string[]
  pusat: { lat: number; lng: number } | null
  wilayah: Wilayah[]
  kafe: KafeDaftar[]
  scraper: boolean
}

export interface Param {
  lat: number
  lng: number
  hemat: boolean
  maks_km: number
  kabupaten: string[]
  kecamatan: string[]
  jenis: string[]
  hanya_24: boolean
  /** Hard constraint: jumlah ulasan paling sedikit. 0 = tidak diatur. */
  min_ulasan: number
  limit: number
  /** Mode 'Bandingkan pilihan saya': id kafe yang dipilih sendiri. Kosong = rekomendasi otomatis. */
  pilihan: string[]
}

async function periksa(r: Response) {
  if (r.ok) return r
  let pesan = `Server membalas ${r.status}.`
  try {
    const j = await r.json()
    if (typeof j.detail === 'string') pesan = j.detail
    else if (Array.isArray(j.detail) && j.detail[0]?.msg) pesan = `Input tidak valid: ${j.detail[0].msg}`
  } catch {
    /* badan bukan JSON */
  }
  throw new Error(pesan)
}

export async function ambilMeta(signal?: AbortSignal): Promise<Meta> {
  const r = await periksa(await fetch(`${API_URL}/api/meta`, { signal }))
  return r.json()
}

export async function cariRekomendasi(
  p: Param,
  berkas: File | null,
  foto: File[],
  signal?: AbortSignal
): Promise<Hasil> {
  const f = new FormData()
  f.set('lat', String(p.lat))
  f.set('lng', String(p.lng))
  f.set('hemat', String(p.hemat))
  f.set('maks_km', String(p.maks_km))
  f.set('hanya_24', String(p.hanya_24))
  f.set('min_ulasan', String(p.min_ulasan))
  f.set('limit', String(p.limit))
  p.kabupaten.forEach(k => f.append('kabupaten', k))
  p.kecamatan.forEach(k => f.append('kecamatan', k))
  p.jenis.forEach(j => f.append('jenis', j))
  p.pilihan.forEach(id => f.append('pilihan', id))
  if (berkas) f.set('berkas', berkas)
  foto.forEach(x => f.append('foto', x))
  const r = await periksa(await fetch(`${API_URL}/api/rekomendasi`, { method: 'POST', body: f, signal }))
  return r.json()
}

// ---------- Penjelasan tahap Tsukamoto (halaman rekomendasi) ----------

export interface MasukanSimulasi {
  jarak_km: number
  rating: number
  harga: number
}

export interface Himpunan {
  kunci: string
  nama: string
  nilai: number
  /** Rumus berisi angka, disusun di Python. */
  rumus: string
  /** Titik patah garis fungsi keanggotaan: [x, derajat]. */
  kurva: [number, number][]
}

export interface Variabel {
  kunci: 'jarak' | 'rating' | 'harga'
  nama: string
  nilai: number
  domain: [number, number]
  titik: number[]
  himpunan: Himpunan[]
}

export interface AturanSimulasi {
  kode: string
  teks: string
  operator: 'AND' | 'OR'
  konsekuen: 'tinggi' | 'rendah'
  premis: { nama: string; nilai: number }[]
  alpha: number
  rumus_alpha: string
  z: number
  rumus_z: string
  alpha_z: number
}

export interface Simulasi {
  masukan: MasukanSimulasi & { rata_rata: number; murah_penuh: number; mahal_penuh: number; hemat: boolean }
  variabel: Variabel[]
  harga_cocok: { nilai: number; rumus: string; tidak_cocok: number; rumus_tidak_cocok: string }
  aturan: AturanSimulasi[]
  defuzzifikasi: {
    jumlah_alpha_z: number
    jumlah_alpha: number
    z: number
    pembilang: string
    penyebut: string
    rumus: string
    ringkas: string
  }
}

export async function ambilSimulasi(m: MasukanSimulasi, rata: number, hemat: boolean, signal?: AbortSignal): Promise<Simulasi> {
  const u = new URLSearchParams({
    jarak_km: String(m.jarak_km), rating: String(m.rating), harga: String(m.harga), rata: String(rata), hemat: String(hemat)
  })
  const r = await periksa(await fetch(`${API_URL}/api/simulasi?${u}`, { signal }))
  return r.json()
}

// ---------- Menu Scraping (hanya bila backend lokal dijalankan dengan SCRAPER_AKTIF=1) ----------

export interface Pekerjaan {
  id: string
  jenis: 'cari' | 'isi-harga'
  status: 'berjalan' | 'selesai' | 'gagal'
  progress: string
  log: string[]
  hasil: { pesan?: string; diterima?: number; total_induk?: number; kuota_habis?: boolean } | null
  error: string | null
  mulai: string
}

export interface StatusScraper {
  aktif: boolean
  /** Menu Admin tersedia di backend ini (laptop dengan ADMIN_AKTIF, atau server dengan password admin). */
  admin: boolean
  /** Admin wajib login (backend punya ADMIN_PASSWORD_HASH). */
  login?: boolean
  pekerjaan: Pekerjaan | null
  gemini: { ada_kunci: boolean; model: string; dipakai: number; batas: number; habis: boolean } | null
  /** OCR lokal terpasang (rapidocr + onnxruntime). */
  ocr: boolean
}

export interface ParamCari {
  desa: string
  kecamatan: string
  kabupaten: string
  lat: number | null
  lng: number | null
  radius_km: number
  maks: number | null
  saring: boolean
  /** Unduh semua foto tab Menu (tampil di Admin dan kolom foto_menu). */
  ambil_menu: boolean
  /** Pembaca harga dari foto menu: 'ocr' (lokal, tanpa kuota), 'gemini', atau null. */
  baca_harga: 'ocr' | 'gemini' | null
}

async function kirimJson<T>(path: string, body: unknown): Promise<T> {
  const r = await periksa(
    await fetch(`${API_URL}${path}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
  )
  return r.json()
}

// ---------- Sesi admin: token di sessionStorage (hilang saat tab ditutup), dikirim di header Authorization ----------

const KUNCI_TOKEN = 'jangkar-admin-token'

export function tokenAdmin(): string | null {
  try {
    return sessionStorage.getItem(KUNCI_TOKEN)
  } catch {
    return null
  }
}

export function simpanTokenAdmin(t: string | null) {
  try {
    if (t) sessionStorage.setItem(KUNCI_TOKEN, t)
    else sessionStorage.removeItem(KUNCI_TOKEN)
  } catch {
    /* penyimpanan diblokir: sesi hanya bertahan di memori halaman ini */
  }
  window.dispatchEvent(new Event('admin-sesi'))
}

async function mintaAdmin(path: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers)
  const t = tokenAdmin()
  if (t) headers.set('Authorization', `Bearer ${t}`)
  const r = await fetch(`${API_URL}${path}`, { ...init, headers })
  if (r.status === 401) simpanTokenAdmin(null) // sesi habis: halaman Admin kembali ke form login
  return periksa(r)
}

async function kirimAdmin<T>(path: string, body: unknown): Promise<T> {
  const r = await mintaAdmin(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
  return r.json()
}

export async function loginAdmin(password: string): Promise<void> {
  const r = await periksa(
    await fetch(`${API_URL}/api/admin/login`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ password }) })
  )
  simpanTokenAdmin((await r.json()).token)
}

export async function ambilStatusScraper(signal?: AbortSignal): Promise<StatusScraper> {
  const r = await periksa(await fetch(`${API_URL}/api/scraper/status`, { signal }))
  return r.json()
}

export const mulaiScraping = (p: ParamCari) => kirimJson<Pekerjaan>('/api/scraper/cari', p)
export const mulaiIsiHarga = (maks: number | null, baca_harga: 'ocr' | 'gemini' = 'ocr') =>
  kirimJson<Pekerjaan>('/api/scraper/isi-harga', { nama: null, maks, baca_harga })

export async function ambilPekerjaan(id: string, signal?: AbortSignal): Promise<Pekerjaan> {
  const r = await periksa(await fetch(`${API_URL}/api/scraper/pekerjaan/${id}`, { signal }))
  return r.json()
}

// ---------- Menu Admin (lokal): isi harga Americano/Latte secara manual dari foto menu, tanpa Gemini ----------

export interface KafeAdmin {
  id: string
  nama: string
  kabupaten: string
  kecamatan: string
  alamat: string
  kategori: string
  rating: number | null
  lat: number
  lng: number
  buka_24_jam: string
  /** Ada koreksi admin untuk kafe ini. */
  dikoreksi: boolean
  /** Disembunyikan admin: tidak ikut menu Rekomendasi. */
  disembunyikan: boolean
  harga_americano: number | null
  harga_latte: number | null
  manual: boolean
  maps: string
  foto: string | null
  menu: string[]
}

export interface DaftarAdmin {
  total_data: number
  total_kosong: number
  jumlah: number
  kafe: KafeAdmin[]
}

export type StatusHarga = 'kosong' | 'terisi' | 'manual' | 'koreksi' | 'tersembunyi' | 'semua'

export async function ambilDaftarAdmin(
  q: { kabupaten: string; kecamatan: string; cari: string; status: StatusHarga; offset: number; limit: number },
  signal?: AbortSignal
): Promise<DaftarAdmin> {
  const u = new URLSearchParams(Object.entries(q).map(([k, v]) => [k, String(v)]))
  const r = await mintaAdmin(`/api/admin/kafe?${u}`, { signal })
  return r.json()
}

export const simpanHargaAdmin = (id: string, harga_americano: number | null, harga_latte: number | null) =>
  kirimAdmin<{ id: string }>('/api/admin/harga', { id, harga_americano, harga_latte })

/** Koreksi data scraping. Nilai '' = kembali ke data scraping; { reset: true } = hapus semua koreksi kafe ini. */
export const simpanKoreksi = (id: string, ubah: Record<string, string | boolean>) =>
  kirimAdmin<{ id: string; koreksi: Record<string, string> }>('/api/admin/koreksi', { id, ubah })

// ---------- Sinkronisasi data (admin) ----------

export interface StatusSinkron {
  data: { nama: string; ukuran: number; sha1: string; diubah: number; jumlah_kafe: number } | null
  harga_manual: number
  koreksi: number
  foto: string[]
}

export async function ambilStatusSinkron(signal?: AbortSignal): Promise<StatusSinkron> {
  return (await mintaAdmin('/api/admin/sinkron', { signal })).json()
}

async function unggahAdmin<T>(path: string, berkas: [string, File][]): Promise<T> {
  const f = new FormData()
  berkas.forEach(([medan, b]) => f.append(medan, b, b.name))
  return (await mintaAdmin(path, { method: 'POST', body: f })).json()
}

export const unggahDataInduk = (b: File) => unggahAdmin<{ nama: string; jumlah_kafe: number }>('/api/admin/sinkron/data', [['berkas', b]])
export const unggahCsvAdmin = (b: File) => unggahAdmin<{ nama: string; jumlah: number }>('/api/admin/sinkron/csv', [['berkas', b]])
export const unggahFotoAdmin = (daftar: File[]) =>
  unggahAdmin<{ tersimpan: string[]; dilewati: string[] }>('/api/admin/sinkron/foto', daftar.map(b => ['foto', b] as [string, File]))

/** Unduh kafe.xlsx / harga_manual.csv / koreksi.csv dari server sebagai berkas di perangkat ini. */
export async function unduhBerkasAdmin(nama: string) {
  const blob = await (await mintaAdmin(`/api/admin/sinkron/unduh/${encodeURIComponent(nama)}`)).blob()
  const a = Object.assign(document.createElement('a'), { href: URL.createObjectURL(blob), download: nama })
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 1000)
}

export interface UsulanHarga {
  harga: number
  teks: string
  foto: string
}
/** Usulan harga dari foto menu yang sudah diambil (OCR lokal). Tidak disimpan sampai admin menekan Simpan. */
export const bacaHargaOtomatis = (id: string) =>
  kirimAdmin<{ id: string; americano: UsulanHarga | null; latte: UsulanHarga | null }>('/api/admin/baca-harga', { id })

export const ambilFotoMenu = (id: string) => kirimAdmin<{ id: string; menu: string[]; pesan: string | null }>('/api/admin/foto-menu', { id })

/** Foto bawaan dilayani backend (`/foto/...`); foto unggahan sudah berupa data-URI. */
export const urlFoto = (foto: string | null) => (!foto ? null : foto.startsWith('/') ? API_URL + foto : foto)

/** "18.000", "18000", "18k", "18" -> 18000. Kosong -> null. Angka < 1000 dianggap ribuan (menu sering menulis "18"). */
export function bacaRupiah(teks: string): number | null {
  const t = teks.trim().toLowerCase().replace(/^rp\.?\s*/, '')
  if (!t) return null
  const k = /k$/.test(t)
  const n = Number(t.replace(/k$/, '').replace(/[.\s]/g, '').replace(',', '.'))
  if (!Number.isFinite(n) || n <= 0) return NaN
  return Math.round(k || n < 1000 ? n * 1000 : n)
}

export const koma = (v: number, d = 1) => v.toFixed(d).replace('.', ',')

export const rupiah = (v: number) => 'Rp ' + Math.round(v).toLocaleString('id-ID')

/** Parameter di hash, mis. #/app?kab=Kabupaten%20Bantul */
export function paramHash(): URLSearchParams {
  const i = window.location.hash.indexOf('?')
  return new URLSearchParams(i >= 0 ? window.location.hash.slice(i + 1) : '')
}
