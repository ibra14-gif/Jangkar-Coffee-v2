import { Suspense, lazy, useCallback, useEffect, useState } from 'react'
import { ListChecks, Loader2, MapPinOff, ServerOff, Upload } from 'lucide-react'
import CarouselKafe from '@/components/app/CarouselKafe'
import FormPreferensi, { type Mode } from '@/components/app/FormPreferensi'
import KepalaApp from '@/components/app/KepalaApp'
import PanelKendala from '@/components/app/PanelKendala'
import PenjelasanFuzzy from '@/components/app/fuzzy/PenjelasanFuzzy'
import TabelHasil from '@/components/app/TabelHasil'
import TanpaHarga from '@/components/app/TanpaHarga'
import { API_URL, ambilMeta, cariRekomendasi, paramHash, type Hasil, type Meta, type Param, type Wilayah } from '@/lib/api'

// Pustaka peta cukup besar, jadi dimuat terpisah setelah hasil tampil.
const PetaKafe = lazy(() => import('@/components/app/PetaKafe'))

const AWAL: Param = {
  lat: -7.76, lng: 110.409, hemat: true, maks_km: 10, kabupaten: [], kecamatan: [], jenis: [], hanya_24: false, min_ulasan: 0, limit: 10, pilihan: []
}
const SIMPAN_PILIHAN = 'jangkar-pilihan'
const SIMPAN_MODE = 'jangkar-mode'

function Judul({ children }: { children: React.ReactNode }) {
  return <h2 className='mt-10 mb-3 text-xl font-medium tracking-tight'>{children}</h2>
}

function Kotak({ ikon: Ikon, judul, children }: { ikon: typeof Upload; judul: string; children: React.ReactNode }) {
  return (
    <div className='border-garis mt-8 rounded-[20px] border bg-white p-8 text-center'>
      <Ikon className='text-aksen mx-auto size-8' strokeWidth={1.6} />
      <p className='mt-3 text-lg font-medium'>{judul}</p>
      <div className='text-abu mx-auto mt-1 max-w-md text-sm'>{children}</div>
    </div>
  )
}

const bacaPilihan = (): string[] => {
  try {
    const v = JSON.parse(localStorage.getItem(SIMPAN_PILIHAN) ?? '[]')
    return Array.isArray(v) ? v.filter(x => typeof x === 'string') : []
  } catch {
    return []
  }
}

/** "bantul" atau "Kabupaten Bantul" dari #/app?kab=... -> nama kabupaten di data (bila ada). */
function cocokkanKabupaten(teks: string, wilayah: Wilayah[]) {
  const t = teks.trim().toLowerCase()
  if (!t) return null
  return (
    wilayah.find(w => w.kabupaten.toLowerCase() === t)?.kabupaten ??
    wilayah.find(w => w.kabupaten.toLowerCase().replace(/^(kabupaten|kota) /, '') === t.replace(/^(kabupaten|kota|kab\.?) /, ''))?.kabupaten ??
    null
  )
}

export default function AplikasiPage() {
  const [p, setP] = useState<Param>(() => ({ ...AWAL, pilihan: bacaPilihan() }))
  const [mode, setMode] = useState<Mode>(() => (localStorage.getItem(SIMPAN_MODE) === 'pilih' ? 'pilih' : 'otomatis'))
  const [meta, setMeta] = useState<Meta | null>(null)
  const [siap, setSiap] = useState(false)
  const [hasil, setHasil] = useState<Hasil | null>(null)
  const [memuat, setMemuat] = useState(false)
  const [galat, setGalat] = useState<string | null>(null)
  const [pilih, setPilih] = useState(0)
  const [lokasiGalat, setLokasiGalat] = useState<string | null>(null)
  const [kabTidakAda, setKabTidakAda] = useState<string | null>(null)

  // Lokasi yang ditentukan pengguna sendiri (lokasi saya, ketik, klik peta) tidak ditimpa saat ganti kabupaten.
  const [lokasiSendiri, setLokasiSendiri] = useState(false)
  const ubah = useCallback((b: Partial<Param>) => setP(x => ({ ...x, ...b })), [])
  const ubahForm = useCallback(
    (b: Partial<Param>) => {
      if (b.lat !== undefined || b.lng !== undefined) setLokasiSendiri(true)
      const kab = b.kabupaten?.[0]
      const w = kab && !lokasiSendiri ? meta?.wilayah.find(x => x.kabupaten === kab) : undefined
      ubah(w ? { ...b, lat: +w.pusat.lat.toFixed(6), lng: +w.pusat.lng.toFixed(6) } : b)
    },
    [ubah, lokasiSendiri, meta]
  )

  useEffect(() => localStorage.setItem(SIMPAN_PILIHAN, JSON.stringify(p.pilihan)), [p.pilihan])
  useEffect(() => localStorage.setItem(SIMPAN_MODE, mode), [mode])

  // Data induk: titik awal di tengah data, kabupaten dari #/app?kab=. Bila backend mati, tampilkan petunjuk menyalakannya.
  useEffect(() => {
    const ac = new AbortController()
    ambilMeta(ac.signal)
      .then(m => {
        setMeta(m)
        const kabMinta = paramHash().get('kab') ?? ''
        const kab = cocokkanKabupaten(kabMinta, m.wilayah)
        if (kabMinta && !kab) setKabTidakAda(kabMinta)
        const pusat = (kab && m.wilayah.find(w => w.kabupaten === kab)?.pusat) || m.pusat
        if (pusat) setP(x => ({ ...x, lat: +pusat.lat.toFixed(6), lng: +pusat.lng.toFixed(6), kabupaten: kab ? [kab] : [] }))
        setSiap(true)
      })
      .catch(e => {
        if (ac.signal.aborted) return
        setGalat(`Backend tidak terjangkau di ${API_URL}. ${e instanceof Error ? e.message : ''}`)
        setSiap(true)
      })
    return () => ac.abort()
  }, [])

  // Hitung ulang (di Python) tiap input berubah, dengan jeda singkat supaya tidak membanjiri server.
  const perluData = siap && !!meta && !meta.tersedia
  const perluPilihan = mode === 'pilih' && !p.pilihan.length

  useEffect(() => {
    if (!siap || perluData || perluPilihan) return
    const ac = new AbortController()
    const id = setTimeout(() => {
      setMemuat(true)
      cariRekomendasi({ ...p, pilihan: mode === 'pilih' ? p.pilihan : [] }, null, [], ac.signal)
        .then(h => {
          setHasil(h)
          setGalat(null)
          setPilih(0)
        })
        .catch(e => {
          if (ac.signal.aborted) return
          setGalat(e instanceof Error ? (e.message === 'Failed to fetch' ? `Backend tidak terjangkau di ${API_URL}.` : e.message) : 'Terjadi kesalahan.')
        })
        .finally(() => {
          if (!ac.signal.aborted) setMemuat(false)
        })
    }, 350)
    return () => {
      clearTimeout(id)
      ac.abort()
    }
  }, [siap, perluData, perluPilihan, p, mode])

  const lokasiSaya = () => {
    setLokasiGalat(null)
    if (!navigator.geolocation) return setLokasiGalat('Browser ini tidak mendukung lokasi.')
    navigator.geolocation.getCurrentPosition(
      pos => ubahForm({ lat: +pos.coords.latitude.toFixed(6), lng: +pos.coords.longitude.toFixed(6) }),
      () => setLokasiGalat('Lokasi tidak diizinkan. Ketik koordinat atau klik peta.')
    )
  }

  const kafe = hasil?.hasil ?? []
  const terpilih = kafe[pilih] ?? kafe[0]
  const wilayah = meta?.wilayah ?? []
  const scraperAktif = !!meta?.scraper

  return (
    <div className='bg-krem text-tinta min-h-screen font-sans'>
      <KepalaApp aktif='app' />

      <div className='mx-auto grid max-w-[1360px] gap-8 px-5 py-8 lg:grid-cols-[320px_minmax(0,1fr)]'>
        <aside className='lg:sticky lg:top-6 lg:max-h-[calc(100vh-3rem)] lg:self-start lg:overflow-y-auto lg:pr-2'>
          <FormPreferensi
            p={p}
            ubah={ubahForm}
            wilayah={wilayah}
            kafe={meta?.kafe ?? []}
            mode={mode}
            setMode={setMode}
            scraperAktif={scraperAktif}
            onLokasiSaya={lokasiSaya}
            lokasiGalat={lokasiGalat}
          />
        </aside>

        <main className='min-w-0'>
          <p className='text-abu flex items-center gap-2.5 text-xs font-medium tracking-[0.22em] uppercase'>
            <span className='bg-aksen size-2 rounded-full' /> Sistem Pendukung Keputusan
          </p>
          <h1 className='mt-2 text-[clamp(2rem,4vw,3.2rem)] leading-[1.08] font-normal tracking-[-0.03em]'>
            Temukan kafe terbaik dengan Fuzzy <em className='text-aksen not-italic'>Tsukamoto.</em>
          </h1>

          {galat && (
            <div role='alert' className='mt-6 flex items-start gap-3 rounded-[20px] border border-red-200 bg-red-50 p-4 text-sm text-red-900'>
              <ServerOff className='mt-0.5 size-5 shrink-0' />
              <div>
                <p className='font-medium'>{galat}</p>
                <p className='mt-1 text-red-800/80'>
                  Nyalakan backend Python: <code className='rounded bg-white/70 px-1.5 py-0.5'>cd backend; uvicorn api:app --port 8000</code>
                </p>
              </div>
            </div>
          )}

          {kabTidakAda && (
            <Kotak ikon={MapPinOff} judul={`Belum ada data untuk ${kabTidakAda}`}>
              {scraperAktif ? (
                <>
                  Ambil datanya dulu lewat{' '}
                  <a href={`#/scraping?kab=${encodeURIComponent(kabTidakAda)}`} className='text-aksen font-medium'>
                    menu Scraping
                  </a>
                  , lalu kembali ke sini.
                </>
              ) : (
                'Data wilayah ini belum dikumpulkan. Untuk sementara pilih wilayah lain di panel kiri.'
              )}
              <button type='button' onClick={() => setKabTidakAda(null)} className='text-abu hover:text-tinta mt-3 block w-full cursor-pointer text-xs underline'>
                Tutup
              </button>
            </Kotak>
          )}

          {perluPilihan && !galat && (
            <Kotak ikon={ListChecks} judul='Pilih kafe yang ingin dibandingkan'>
              Centang beberapa kafe di panel kiri (bagian <b>Cara memilih → Pilih sendiri</b>). Sistem akan mengurutkan mana yang terbaik di
              antaranya.
            </Kotak>
          )}

          {hasil && !perluData && !perluPilihan && (
            <div className={memuat ? 'opacity-60 transition-opacity' : 'transition-opacity'} aria-busy={memuat}>
              <div className='mt-8 mb-1 flex items-center gap-3'>
                <h2 className='text-xl font-medium tracking-tight'>
                  {hasil.jumlah} kafe dirangking
                  <span className='text-abu text-sm font-normal'>
                    {' '}
                    · {mode === 'pilih' ? 'dari pilihanmu' : `${p.kabupaten[0] ?? 'semua wilayah'}`} · mode {hasil.mode}
                  </span>
                </h2>
                {memuat && <Loader2 className='text-abu size-4 animate-spin' aria-label='Menghitung' />}
              </div>
              <p className='text-abu mb-4 text-sm'>
                {hasil.harga_rata_label
                  ? `Rata-rata harga Americano di wilayah ini ${hasil.harga_rata_label}: murah penuh bila ≤ 80% rata-rata, mahal penuh bila ≥ 120%.`
                  : 'Belum ada kafe berharga Americano/Latte di wilayah ini, jadi belum ada yang bisa dirangking.'}
                {hasil.jumlah_tanpa_harga > 0 && ` ${hasil.jumlah_tanpa_harga} kafe belum punya harga dan tidak ikut dirangking.`}
              </p>

              {hasil.kendala && <PanelKendala kendala={hasil.kendala} kafe={terpilih} hemat={hasil.mode === 'Hemat'} />}

              {hasil.jumlah_wilayah === 0 ? (
                <Kotak ikon={MapPinOff} judul='Belum ada data untuk wilayah ini'>
                  {scraperAktif ? (
                    <a href={`#/scraping?kab=${encodeURIComponent(p.kabupaten[0] ?? '')}`} className='text-aksen font-medium'>
                      Ambil lewat menu Scraping
                    </a>
                  ) : (
                    'Pilih wilayah lain.'
                  )}
                </Kotak>
              ) : kafe.length ? (
                <>
                  <CarouselKafe kafe={kafe} aktif={pilih} onAktif={setPilih} />

                  <Judul>Tabel hasil</Judul>
                  <TabelHasil kafe={kafe} terpilih={pilih} onPilih={setPilih} />

                  <Judul>Peta</Judul>
                  <Suspense fallback={<div className='bg-panel text-abu grid h-[440px] place-items-center rounded-[20px] text-sm'>Memuat peta…</div>}>
                    <PetaKafe
                      lat={p.lat}
                      lng={p.lng}
                      maksKm={p.maks_km}
                      peta={hasil.peta}
                      hasil={kafe}
                      terpilih={pilih}
                      onKlik={(lat, lng) => ubahForm({ lat, lng })}
                      onPilih={setPilih}
                    />
                  </Suspense>
                  <p className='text-abu mt-2 text-xs'>
                    Klik peta untuk memindahkan lokasimu, klik pin untuk memilih kafe. Pin bernomor = rekomendasi (hitam = terpilih), titik abu-abu = kafe
                    lain, titik biru = lokasimu, garis putus-putus = jarak maksimum.
                  </p>

                  {terpilih && (
                    <>
                      <Judul>Perhitungan fuzzy Tsukamoto</Judul>
                      <PenjelasanFuzzy kafe={kafe} pilih={pilih} onPilih={setPilih} hemat={hasil.mode === 'Hemat'} />
                    </>
                  )}
                </>
              ) : (
                <div className='border-garis text-abu rounded-[20px] border bg-white p-8 text-center text-sm'>
                  {hasil.jumlah_tanpa_harga
                    ? 'Kafe yang cocok belum punya harga Americano/Latte, jadi belum bisa dirangking. Lihat daftarnya di bawah.'
                    : 'Tidak ada kafe yang cocok. Coba perbesar jarak maksimum atau kurangi filter.'}
                </div>
              )}

              {hasil.tanpa_harga.length > 0 && (
                <>
                  <Judul>Belum dirangking: harga belum ada ({hasil.jumlah_tanpa_harga})</Judul>
                  <TanpaHarga kafe={hasil.tanpa_harga} total={hasil.jumlah_tanpa_harga} />
                </>
              )}
            </div>
          )}

          {perluData && !galat && (
            <Kotak ikon={Upload} judul='Belum ada data kafe'>
              Data kafe belum tersedia di server. Admin perlu menyinkronkan data hasil scraping terlebih dahulu.
            </Kotak>
          )}

          {!hasil && !galat && !perluData && !perluPilihan && (
            <div className='text-abu mt-10 flex items-center gap-2 text-sm'>
              <Loader2 className='size-4 animate-spin' /> Menghubungi backend Python…
            </div>
          )}
        </main>
      </div>
    </div>
  )
}
