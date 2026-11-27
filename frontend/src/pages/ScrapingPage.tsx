import { useEffect, useRef, useState } from 'react'
import { CheckCircle2, Crosshair, Loader2, Play, Receipt, ServerOff, TriangleAlert } from 'lucide-react'
import KepalaApp from '@/components/app/KepalaApp'
import {
  ambilMeta, ambilPekerjaan, ambilStatusScraper, mulaiIsiHarga, mulaiScraping, paramHash,
  type Meta, type ParamCari, type Pekerjaan, type StatusScraper
} from '@/lib/api'
import { cn } from '@/lib/utils'

const kotak = 'border-garis w-full rounded-full border bg-white px-4 py-2 text-sm outline-none focus:border-aksen focus:ring-2 focus:ring-aksen/20'
const judul = 'text-abu mb-2.5 text-xs font-medium tracking-[0.14em] uppercase'
const tombol = 'flex cursor-pointer items-center justify-center gap-2 rounded-full px-5 py-2.5 text-sm font-medium disabled:cursor-wait disabled:opacity-50'

function Kolom({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label className='text-abu block text-xs'>
      {label}
      <div className='mt-1'>{children}</div>
    </label>
  )
}

/** Menu Scraping: ambil data kafe dari Google Maps lewat backend lokal. Hasilnya otomatis masuk data induk menu Rekomendasi. */
export default function ScrapingPage() {
  const [status, setStatus] = useState<StatusScraper | null>(null)
  const [meta, setMeta] = useState<Meta | null>(null)
  const [galat, setGalat] = useState<string | null>(null)
  const [job, setJob] = useState<Pekerjaan | null>(null)
  const [f, setF] = useState<ParamCari>(() => ({
    desa: '', kecamatan: '', kabupaten: paramHash().get('kab') ?? '', lat: null, lng: null, radius_km: 3, maks: null, saring: true, ambil_menu: true, baca_harga: 'ocr'
  }))
  const [pakaiLokasi, setPakaiLokasi] = useState(false)
  const [lokasiPesan, setLokasiPesan] = useState<string | null>(null)
  const [maksHarga, setMaksHarga] = useState(20)
  const logRef = useRef<HTMLDivElement>(null)

  const ubah = (b: Partial<ParamCari>) => setF(x => ({ ...x, ...b }))
  const berjalan = job?.status === 'berjalan'

  const segarkan = () =>
    Promise.all([ambilStatusScraper(), ambilMeta()])
      .then(([s, m]) => {
        setStatus(s)
        setMeta(m)
        if (s.pekerjaan) setJob(j => j ?? s.pekerjaan)
      })
      .catch(e => setGalat(e instanceof Error ? e.message : 'Backend tidak terjangkau.'))

  useEffect(() => {
    segarkan()
  }, [])

  // Pantau pekerjaan yang berjalan tiap 2 detik.
  useEffect(() => {
    if (!job || job.status !== 'berjalan') return
    const id = setInterval(() => {
      ambilPekerjaan(job.id)
        .then(j => {
          setJob(j)
          if (j.status !== 'berjalan') segarkan()
        })
        .catch(() => {})
    }, 2000)
    return () => clearInterval(id)
  }, [job?.id, job?.status])

  useEffect(() => {
    logRef.current?.scrollTo({ top: logRef.current.scrollHeight })
  }, [job?.log.length])

  const ambilLokasi = () => {
    setLokasiPesan('Meminta lokasi...')
    if (!navigator.geolocation) return setLokasiPesan('Browser ini tidak mendukung lokasi.')
    navigator.geolocation.getCurrentPosition(
      pos => {
        ubah({ lat: +pos.coords.latitude.toFixed(6), lng: +pos.coords.longitude.toFixed(6) })
        setPakaiLokasi(true)
        setLokasiPesan(`Akurasi sekitar ${Math.round(pos.coords.accuracy)} m.`)
      },
      () => setLokasiPesan('Lokasi tidak diizinkan. Izinkan lewat ikon di address bar, atau isi wilayahnya saja.'),
      { enableHighAccuracy: true, timeout: 15000 }
    )
  }

  const mulai = async (e: React.FormEvent) => {
    e.preventDefault()
    setGalat(null)
    try {
      setJob(await mulaiScraping({ ...f, lat: pakaiLokasi ? f.lat : null, lng: pakaiLokasi ? f.lng : null }))
    } catch (err) {
      setGalat(err instanceof Error ? err.message : 'Gagal memulai.')
    }
  }

  const isiHarga = async () => {
    setGalat(null)
    try {
      setJob(await mulaiIsiHarga(maksHarga || null, status?.ocr || !g?.ada_kunci ? 'ocr' : 'gemini'))
    } catch (err) {
      setGalat(err instanceof Error ? err.message : 'Gagal memulai.')
    }
  }

  const lihat = `#/app${f.kabupaten.trim() ? `?kab=${encodeURIComponent(f.kabupaten.trim())}` : ''}`
  const g = status?.gemini

  return (
    <div className='bg-krem text-tinta min-h-screen font-sans'>
      <KepalaApp aktif='scraping' />

      <div className='mx-auto max-w-[1100px] px-5 py-8'>
        <p className='text-abu flex items-center gap-2.5 text-xs font-medium tracking-[0.22em] uppercase'>
          <span className='bg-aksen size-2 rounded-full' /> Ambil data dari Google Maps
        </p>
        <h1 className='mt-2 text-[clamp(2rem,4vw,3.2rem)] leading-[1.08] font-normal tracking-[-0.03em]'>
          Tambah data kafe lewat <em className='text-aksen not-italic'>scraping.</em>
        </h1>
        <p className='text-abu mt-3 max-w-2xl text-sm'>
          Chrome akan terbuka sendiri dan membaca Google Maps dengan 18 kata kunci (cafe untuk nugas, wifi kencang, buka 24 jam, dan lainnya).
          Kafe yang ditemukan langsung masuk data induk dan bisa dinilai di menu Rekomendasi. Jangan tutup jendela Chrome sampai selesai;
          bila Google meminta verifikasi, selesaikan di jendela itu.
        </p>

        {galat && (
          <div role='alert' className='mt-6 flex items-start gap-3 rounded-[20px] border border-red-200 bg-red-50 p-4 text-sm text-red-900'>
            <ServerOff className='mt-0.5 size-5 shrink-0' />
            <p className='font-medium'>{galat}</p>
          </div>
        )}

        {status && !status.aktif && (
          <div className='border-garis mt-8 rounded-[20px] border bg-white p-6 text-sm'>
            <p className='text-lg font-medium'>Scraping belum aktif di backend ini</p>
            <p className='text-abu mt-1'>
              Scraping hanya bisa di laptop sendiri (butuh Chrome yang login Google). Jalankan backend dengan:
            </p>
            <code className='bg-panel mt-3 block rounded-xl px-4 py-3 text-[13px]'>cd backend; $env:SCRAPER_AKTIF="1"; uvicorn api:app --port 8000</code>
          </div>
        )}

        {status?.aktif && (
          <div className='mt-8 grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]'>
            <form onSubmit={mulai} className='border-garis flex flex-col gap-5 rounded-[24px] border bg-white p-6'>
              <section>
                <p className={judul}>Wilayah</p>
                <div className='grid gap-3'>
                  <Kolom label='Desa / kelurahan (opsional)'>
                    <input className={kotak} value={f.desa} onChange={e => ubah({ desa: e.target.value })} placeholder='mis. Caturtunggal' />
                  </Kolom>
                  <div className='grid grid-cols-2 gap-3'>
                    <Kolom label='Kecamatan'>
                      <input className={kotak} value={f.kecamatan} onChange={e => ubah({ kecamatan: e.target.value })} placeholder='mis. Depok' />
                    </Kolom>
                    <Kolom label='Kabupaten / kota'>
                      <input className={kotak} value={f.kabupaten} onChange={e => ubah({ kabupaten: e.target.value })} placeholder='mis. Sleman' />
                    </Kolom>
                  </div>
                </div>
              </section>

              <section>
                <p className={judul}>Atau sekitar lokasi</p>
                <button
                  type='button'
                  onClick={ambilLokasi}
                  className='border-garis hover:border-tinta flex w-full cursor-pointer items-center justify-center gap-2 rounded-full border bg-white px-4 py-2 text-sm'
                >
                  <Crosshair className='size-4' /> {pakaiLokasi ? 'Ambil ulang lokasi saya' : 'Ambil lokasi saya'}
                </button>
                {pakaiLokasi && f.lat != null && (
                  <p className='mt-2 text-xs'>
                    {f.lat}, {f.lng}{' '}
                    <button type='button' onClick={() => setPakaiLokasi(false)} className='text-aksen cursor-pointer underline'>
                      hapus
                    </button>
                  </p>
                )}
                {lokasiPesan && <p className='text-abu mt-1 text-xs'>{lokasiPesan}</p>}
                <label className={cn('text-abu mt-3 flex items-center justify-between text-xs', !pakaiLokasi && 'opacity-50')}>
                  Jarak jangkauan
                  <b className='text-tinta text-sm font-medium'>{f.radius_km} km</b>
                </label>
                <input
                  type='range'
                  min={0.5}
                  max={20}
                  step={0.5}
                  disabled={!pakaiLokasi}
                  value={f.radius_km}
                  onChange={e => ubah({ radius_km: Number(e.target.value) })}
                  className='accent-aksen mt-1 w-full'
                  aria-label='Jarak jangkauan (km)'
                />
              </section>

              <section>
                <p className={judul}>Opsi</p>
                <Kolom label='Maks. kafe per kata kunci (kosong = semua; uji coba: 2–5)'>
                  <input
                    className={kotak}
                    inputMode='numeric'
                    value={f.maks ?? ''}
                    onChange={e => ubah({ maks: Number(e.target.value) > 0 ? Number(e.target.value) : null })}
                    placeholder='semua'
                  />
                </Kolom>
                <label className='mt-3 flex cursor-pointer items-start gap-2.5 text-sm'>
                  <input type='checkbox' checked={f.saring} onChange={e => ubah({ saring: e.target.checked })} className='accent-aksen mt-0.5 size-4' />
                  Buang kafe yang alamatnya di luar kecamatan/kabupaten ini
                </label>
                <label className='mt-2 flex cursor-pointer items-start gap-2.5 text-sm'>
                  <input type='checkbox' checked={f.ambil_menu} onChange={e => ubah({ ambil_menu: e.target.checked })} className='accent-aksen mt-0.5 size-4' />
                  Ambil foto menu kopi tiap kafe (halaman yang ada Americano/Latte saja; ±15 detik per kafe; tampil di Admin dan Excel)
                </label>
                <Kolom label='Baca harga Americano dan Café Latte dari foto menu'>
                  <select
                    className={cn(kotak, 'cursor-pointer')}
                    value={f.baca_harga ?? ''}
                    onChange={e => ubah({ baca_harga: (e.target.value || null) as ParamCari['baca_harga'] })}
                  >
                    <option value='ocr'>OCR lokal (tanpa kuota){status && !status.ocr ? ' — belum terpasang' : ''}</option>
                    <option value='gemini'>Gemini (kuota harian terbatas)</option>
                    <option value=''>Jangan baca harga</option>
                  </select>
                </Kolom>
                {f.baca_harga === 'ocr' && status && !status.ocr && (
                  <p className='mt-1 text-xs text-red-700'>OCR belum terpasang: pip install -r requirements-scraper.txt. Foto menu tetap diambil.</p>
                )}
              </section>

              <button type='submit' disabled={berjalan} className={cn(tombol, 'bg-tinta text-white hover:bg-black')}>
                {berjalan ? <Loader2 className='size-4 animate-spin' /> : <Play className='size-4' />} Mulai scraping
              </button>
            </form>

            <div className='flex flex-col gap-6'>
              <section className='border-garis rounded-[24px] border bg-white p-6'>
                <p className={judul}>Proses</p>
                {!job && <p className='text-abu text-sm'>Belum ada proses. Isi wilayah atau ambil lokasi, lalu klik Mulai scraping.</p>}
                {job && (
                  <>
                    <p className='flex items-start gap-2 text-sm font-medium'>
                      {job.status === 'berjalan' && <Loader2 className='text-aksen mt-0.5 size-4 shrink-0 animate-spin' />}
                      {job.status === 'selesai' && <CheckCircle2 className='mt-0.5 size-4 shrink-0 text-green-700' />}
                      {job.status === 'gagal' && <TriangleAlert className='mt-0.5 size-4 shrink-0 text-red-700' />}
                      <span>{job.status === 'gagal' ? `Gagal: ${job.error}` : job.status === 'selesai' ? (job.hasil?.pesan ?? 'Selesai.') : job.progress}</span>
                    </p>
                    <div ref={logRef} className='bg-panel mt-3 max-h-56 overflow-y-auto rounded-xl px-3 py-2 font-mono text-[11.5px] leading-relaxed'>
                      {job.log.map((l, i) => (
                        <div key={i}>{l}</div>
                      ))}
                    </div>
                    {job.status === 'selesai' && (
                      <a href={lihat} className={cn(tombol, 'bg-aksen text-tinta mt-4 no-underline hover:brightness-105')}>
                        Lihat rekomendasi
                      </a>
                    )}
                  </>
                )}
              </section>

              <section className='border-garis rounded-[24px] border bg-white p-6'>
                <p className={judul}>Lengkapi harga menu</p>
                <p className='text-abu text-sm'>
                  Kafe tanpa harga Americano/Latte tidak ikut dirangking. Tombol ini membaca harga kafe di data induk yang belum pernah dibaca:
                  foto menu yang sudah ada dibaca langsung, yang belum ada diambil dulu dari Google Maps. Pembaca: {status?.ocr ? 'OCR lokal (tanpa kuota)' : 'Gemini'}.
                  Hasilnya tebakan mesin; periksa di menu Admin.
                </p>
                {g && (
                  <p className='mt-2 text-xs'>
                    {g.ada_kunci ? (
                      <>
                        Model {g.model}: {g.dipakai}
                        {g.batas ? ` / ${g.batas}` : ''} permintaan hari ini
                        {g.habis && <b className='text-red-700'> · kuota habis, coba lagi setelah reset (±15.00 WIB)</b>}
                      </>
                    ) : (
                      <b className='text-red-700'>GEMINI_API_KEY belum diisi di backend/scraper/.env</b>
                    )}
                  </p>
                )}
                <div className='mt-3 flex items-end gap-3'>
                  <Kolom label='Maks. kafe sekali jalan'>
                    <input className={cn(kotak, 'w-28')} inputMode='numeric' value={maksHarga} onChange={e => setMaksHarga(Number(e.target.value) || 0)} />
                  </Kolom>
                  <button
                    type='button'
                    onClick={isiHarga}
                    disabled={berjalan || (!status?.ocr && !g?.ada_kunci)}
                    className={cn(tombol, 'border-garis hover:border-tinta border bg-white')}
                  >
                    <Receipt className='size-4' /> Lengkapi harga
                  </button>
                </div>
              </section>

              {meta?.wilayah && meta.wilayah.length > 0 && (
                <section className='border-garis rounded-[24px] border bg-white p-6'>
                  <p className={judul}>Data induk sekarang</p>
                  <p className='text-sm'>
                    {meta.jumlah} kafe, {meta.berharga ?? 0} sudah punya harga Americano/Latte.
                  </p>
                  <ul className='mt-3 grid gap-1 text-sm'>
                    {meta.wilayah.map(w => (
                      <li key={w.kabupaten} className='flex justify-between gap-3'>
                        <a href={`#/app?kab=${encodeURIComponent(w.kabupaten)}`} className='text-tinta truncate no-underline hover:underline'>
                          {w.kabupaten}
                        </a>
                        <span className='text-abu shrink-0 tabular-nums'>
                          {w.jumlah} kafe · {w.berharga} berharga
                        </span>
                      </li>
                    ))}
                  </ul>
                </section>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
