import { useCallback, useEffect, useMemo, useState } from 'react'
import { Camera, Check, ExternalLink, Loader2, LogOut, PencilLine, ScanText, Search, ServerOff, X } from 'lucide-react'
import EditKafe from '@/components/app/EditKafe'
import KepalaApp from '@/components/app/KepalaApp'
import LoginAdmin from '@/components/app/LoginAdmin'
import SinkronAdmin from '@/components/app/SinkronAdmin'
import {
  ambilDaftarAdmin, ambilFotoMenu, ambilMeta, ambilStatusScraper, bacaHargaOtomatis, bacaRupiah, rupiah, simpanHargaAdmin, simpanTokenAdmin,
  tokenAdmin, urlFoto,
  type DaftarAdmin, type KafeAdmin, type Meta, type StatusHarga
} from '@/lib/api'
import { cn } from '@/lib/utils'

const kotak = 'border-garis w-full rounded-full border bg-white px-4 py-2 text-sm outline-none focus:border-aksen focus:ring-2 focus:ring-aksen/20'
const PER_HALAMAN = 30
const STATUS: { v: StatusHarga; t: string }[] = [
  { v: 'kosong', t: 'Belum ada harga' },
  { v: 'terisi', t: 'Sudah ada' },
  { v: 'manual', t: 'Harga diisi admin' },
  { v: 'koreksi', t: 'Dikoreksi' },
  { v: 'tersembunyi', t: 'Disembunyikan' },
  { v: 'semua', t: 'Semua' }
]
const panah = "url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 12 8'%3E%3Cpath d='M1 1l5 5 5-5' fill='none' stroke='%2374716c' stroke-width='1.6'/%3E%3C/svg%3E\")"

/** Satu kafe: foto menu (diambil dari Google Maps tanpa Gemini), lalu admin mengetik harga Americano dan Latte. */
function BarisKafe({
  k,
  bisaAmbil,
  bisaOcr,
  onBesar,
  onBerubah
}: {
  k: KafeAdmin
  bisaAmbil: boolean
  bisaOcr: boolean
  onBesar: (src: string) => void
  onBerubah: () => void
}) {
  const [edit, setEdit] = useState(false)
  const [menu, setMenu] = useState(k.menu)
  const [americano, setAmericano] = useState(k.harga_americano ? String(k.harga_americano) : '')
  const [latte, setLatte] = useState(k.harga_latte ? String(k.harga_latte) : '')
  const [tersimpan, setTersimpan] = useState<{ a: number | null; l: number | null }>({ a: k.harga_americano, l: k.harga_latte })
  const [proses, setProses] = useState<'menu' | 'simpan' | 'ocr' | null>(null)
  const [pesan, setPesan] = useState<{ teks: string; galat?: boolean } | null>(null)

  const a = bacaRupiah(americano)
  const l = bacaRupiah(latte)
  const salah = Number.isNaN(a) || Number.isNaN(l)
  const berubah = !salah && (a !== tersimpan.a || l !== tersimpan.l)

  const ambilMenu = async () => {
    setProses('menu')
    setPesan({ teks: 'Membuka Google Maps di Chrome scraper... (10–20 detik)' })
    try {
      const r = await ambilFotoMenu(k.id)
      setMenu(r.menu)
      setPesan(r.pesan ? { teks: r.pesan } : { teks: `${r.menu.length} foto menu diambil.` })
    } catch (e) {
      setPesan({ teks: e instanceof Error ? e.message : 'Gagal mengambil foto menu.', galat: true })
    } finally {
      setProses(null)
    }
  }

  // OCR lokal mengisi kolom sebagai usulan; admin memeriksa foto lalu menekan Simpan.
  const bacaOtomatis = async () => {
    setProses('ocr')
    setPesan({ teks: 'Membaca foto menu dengan OCR lokal...' })
    try {
      const r = await bacaHargaOtomatis(k.id)
      if (r.americano) setAmericano(String(r.americano.harga))
      if (r.latte) setLatte(String(r.latte.harga))
      const bagian = [
        r.americano && `Americano ${rupiah(r.americano.harga)} ("${r.americano.teks}")`,
        r.latte && `Latte ${rupiah(r.latte.harga)} ("${r.latte.teks}")`
      ].filter(Boolean)
      setPesan(
        bagian.length
          ? { teks: `Usulan OCR: ${bagian.join(', ')}. Periksa fotonya, lalu Simpan.` }
          : { teks: 'OCR tidak menemukan Americano/Latte berharga di foto menu ini. Isi manual.' }
      )
    } catch (e) {
      setPesan({ teks: e instanceof Error ? e.message : 'Gagal membaca foto menu.', galat: true })
    } finally {
      setProses(null)
    }
  }

  const simpan = async (e: React.FormEvent) => {
    e.preventDefault()
    if (salah) return
    setProses('simpan')
    try {
      await simpanHargaAdmin(k.id, a, l)
      setTersimpan({ a, l })
      setPesan({ teks: a == null && l == null ? 'Harga manual dihapus.' : 'Tersimpan. Kafe ini ikut dirangking di menu Rekomendasi.' })
    } catch (err) {
      setPesan({ teks: err instanceof Error ? err.message : 'Gagal menyimpan.', galat: true })
    } finally {
      setProses(null)
    }
  }

  const foto = urlFoto(k.foto)
  return (
    <li className='border-garis grid gap-4 rounded-[22px] border bg-white p-4 md:grid-cols-[minmax(0,1fr)_260px]'>
      <div className='min-w-0'>
        <div className='flex gap-3'>
          {foto ? (
            <img src={foto} alt='' className='size-14 shrink-0 rounded-xl object-cover' loading='lazy' />
          ) : (
            <div className='bg-panel text-abu flex size-14 shrink-0 items-center justify-center rounded-xl text-xl font-medium'>{k.nama.charAt(0)}</div>
          )}
          <div className='min-w-0'>
            <p className='flex items-center gap-2 font-medium'>
              <span className='truncate'>{k.nama}</span>
              {k.disembunyikan && <span className='shrink-0 rounded-full bg-red-50 px-2 py-0.5 text-[11px] font-normal text-red-800'>Disembunyikan</span>}
              {k.dikoreksi && !k.disembunyikan && (
                <span className='bg-panel text-abu shrink-0 rounded-full px-2 py-0.5 text-[11px] font-normal'>Dikoreksi</span>
              )}
            </p>
            <p className='text-abu truncate text-xs'>
              {k.kecamatan} · {k.kabupaten}
            </p>
            <p className='text-abu line-clamp-1 text-xs'>{k.alamat}</p>
          </div>
        </div>

        <div className='mt-3 flex flex-wrap items-center gap-2'>
          {menu.map(src => (
            <button key={src} type='button' onClick={() => onBesar(urlFoto(src)!)} className='cursor-zoom-in' title='Perbesar'>
              <img src={urlFoto(src)!} alt='Foto menu' loading='lazy' className='border-garis h-20 w-16 rounded-lg border object-cover' />
            </button>
          ))}
          <button
            type='button'
            onClick={ambilMenu}
            disabled={!bisaAmbil || proses !== null}
            title={bisaAmbil ? undefined : 'Butuh backend dengan SCRAPER_AKTIF=1'}
            className='border-garis hover:border-tinta flex cursor-pointer items-center gap-1.5 rounded-full border bg-white px-3 py-1.5 text-xs disabled:cursor-not-allowed disabled:opacity-50'
          >
            {proses === 'menu' ? <Loader2 className='size-3.5 animate-spin' /> : <Camera className='size-3.5' />}
            {menu.length ? 'Ambil ulang foto menu' : 'Ambil foto menu'}
          </button>
          {menu.length > 0 && (
            <button
              type='button'
              onClick={bacaOtomatis}
              disabled={!bisaOcr || proses !== null}
              title={bisaOcr ? 'Isi kolom dari foto menu dengan OCR lokal' : 'OCR belum terpasang: pip install -r requirements-scraper.txt'}
              className='border-garis hover:border-tinta flex cursor-pointer items-center gap-1.5 rounded-full border bg-white px-3 py-1.5 text-xs disabled:cursor-not-allowed disabled:opacity-50'
            >
              {proses === 'ocr' ? <Loader2 className='size-3.5 animate-spin' /> : <ScanText className='size-3.5' />}
              Baca harga otomatis
            </button>
          )}
          <a
            href={k.maps}
            target='_blank'
            rel='noopener'
            className='text-aksen flex items-center gap-1 px-1 text-xs font-medium no-underline hover:underline'
          >
            Buka di Google Maps <ExternalLink className='size-3' />
          </a>
          <button
            type='button'
            aria-expanded={edit}
            onClick={() => setEdit(v => !v)}
            className='border-garis hover:border-tinta flex cursor-pointer items-center gap-1.5 rounded-full border bg-white px-3 py-1.5 text-xs'
          >
            <PencilLine className='size-3.5' /> {edit ? 'Tutup edit' : 'Edit data'}
          </button>
        </div>
        {pesan && <p className={cn('mt-2 text-xs', pesan.galat ? 'text-red-700' : 'text-abu')}>{pesan.teks}</p>}
        {edit && <EditKafe k={k} onTersimpan={onBerubah} />}
      </div>

      <form onSubmit={simpan} className='flex flex-col gap-2'>
        <div className='grid grid-cols-2 gap-2'>
          <label className='text-abu text-xs'>
            Americano
            <input
              className={cn(kotak, 'mt-1', Number.isNaN(a) && 'border-red-400')}
              inputMode='numeric'
              placeholder='mis. 18000'
              value={americano}
              onChange={e => setAmericano(e.target.value)}
            />
          </label>
          <label className='text-abu text-xs'>
            Café Latte
            <input
              className={cn(kotak, 'mt-1', Number.isNaN(l) && 'border-red-400')}
              inputMode='numeric'
              placeholder='mis. 22000'
              value={latte}
              onChange={e => setLatte(e.target.value)}
            />
          </label>
        </div>
        <p className='text-abu text-[11px]'>
          {salah
            ? 'Isi angka rupiah, mis. 18000, 18.000, atau 18k.'
            : [a != null && `Americano ${rupiah(a)}`, l != null && `Latte ${rupiah(l)}`].filter(Boolean).join(' · ') || 'Ambil versi termurah, harga normal (bukan member/promo).'}
        </p>
        <button
          type='submit'
          disabled={!berubah || proses !== null}
          className='bg-tinta flex cursor-pointer items-center justify-center gap-1.5 rounded-full px-4 py-2 text-sm font-medium text-white disabled:cursor-default disabled:opacity-40'
        >
          {proses === 'simpan' ? <Loader2 className='size-4 animate-spin' /> : !berubah && (tersimpan.a || tersimpan.l) ? <Check className='size-4' /> : null}
          {!berubah && (tersimpan.a || tersimpan.l) ? 'Tersimpan' : 'Simpan harga'}
        </button>
        {k.manual && !berubah && <p className='text-abu text-center text-[11px]'>Diisi admin</p>}
      </form>
    </li>
  )
}

/** Menu Admin: cari kafe di data induk, ambil foto menunya dari Google Maps, lalu isi harga Americano dan Latte. */
export default function AdminPage() {
  const [aktif, setAktif] = useState<{ admin: boolean; login: boolean; scraper: boolean; ocr: boolean } | null>(null)
  const [token, setToken] = useState(tokenAdmin)
  useEffect(() => {
    const ubah = () => setToken(tokenAdmin())
    window.addEventListener('admin-sesi', ubah)
    return () => window.removeEventListener('admin-sesi', ubah)
  }, [])
  const [meta, setMeta] = useState<Meta | null>(null)
  const [kabupaten, setKabupaten] = useState('')
  const [kecamatan, setKecamatan] = useState('')
  const [cari, setCari] = useState('')
  const [status, setStatus] = useState<StatusHarga>('kosong')
  const [data, setData] = useState<DaftarAdmin | null>(null)
  const [jumlahTampil, setJumlahTampil] = useState(PER_HALAMAN)
  const [memuat, setMemuat] = useState(false)
  const [galat, setGalat] = useState<string | null>(null)
  const [besar, setBesar] = useState<string | null>(null)

  useEffect(() => {
    Promise.all([ambilStatusScraper(), ambilMeta()])
      .then(([s, m]) => {
        setAktif({ admin: !!s.admin, login: !!s.login, scraper: s.aktif, ocr: !!s.ocr })
        setMeta(m)
      })
      .catch(e => setGalat(e instanceof Error ? e.message : 'Backend tidak terjangkau.'))
  }, [])

  const muat = useCallback(
    (signal?: AbortSignal) => {
      setMemuat(true)
      return ambilDaftarAdmin({ kabupaten, kecamatan, cari, status, offset: 0, limit: jumlahTampil }, signal)
        .then(d => {
          setData(d)
          setGalat(null)
        })
        .catch(e => {
          if (!signal?.aborted) setGalat(e instanceof Error ? e.message : 'Gagal memuat daftar.')
        })
        .finally(() => {
          if (!signal?.aborted) setMemuat(false)
        })
    },
    [kabupaten, kecamatan, cari, status, jumlahTampil]
  )

  // Boleh memakai menu Admin: backend lokal tanpa password, atau sudah login.
  const boleh = !!aktif?.admin && (!aktif.login || !!token)

  useEffect(() => {
    if (!boleh) return
    const ac = new AbortController()
    const id = setTimeout(() => muat(ac.signal), 300)
    return () => {
      clearTimeout(id)
      ac.abort()
    }
  }, [boleh, muat])

  // Filter berubah -> mulai dari halaman pertama lagi.
  useEffect(() => setJumlahTampil(PER_HALAMAN), [kabupaten, kecamatan, cari, status])

  const daftarKec = useMemo(() => meta?.wilayah.find(w => w.kabupaten === kabupaten)?.kecamatan ?? [], [meta, kabupaten])

  return (
    <div className='bg-krem text-tinta min-h-screen font-sans'>
      <KepalaApp aktif='admin' />
      <div className='mx-auto max-w-[1100px] px-5 py-8'>
        <p className='text-abu flex items-center gap-2.5 text-xs font-medium tracking-[0.22em] uppercase'>
          <span className='bg-aksen size-2 rounded-full' /> Admin
        </p>
        <div className='mt-2 flex flex-wrap items-start justify-between gap-3'>
          <h1 className='text-[clamp(2rem,4vw,3.2rem)] leading-[1.08] font-normal tracking-[-0.03em]'>
            Rapikan data <em className='text-aksen not-italic'>kafe</em>.
          </h1>
          {aktif?.login && token && (
            <button
              type='button'
              onClick={() => simpanTokenAdmin(null)}
              className='border-garis hover:border-tinta mt-2 flex cursor-pointer items-center gap-1.5 rounded-full border bg-white px-3.5 py-1.5 text-sm'
            >
              <LogOut className='size-4' /> Keluar
            </button>
          )}
        </div>
        <p className='text-abu mt-3 max-w-2xl text-sm'>
          Kafe tanpa harga tidak ikut dirangking. Isi harga Americano dan Latte dari foto menu, perbaiki data hasil scraping yang kurang lengkap
          lewat <b>Edit data</b> (nama, wilayah, kategori, rating, koordinat), atau sembunyikan yang bukan kafe. Perubahan langsung dipakai menu
          Rekomendasi, disimpan terpisah dari data scraping (<code className='bg-panel rounded px-1'>harga_manual.csv</code>,{' '}
          <code className='bg-panel rounded px-1'>koreksi.csv</code>), dan disatukan lewat <b>Sinkronisasi data</b>.
        </p>

        {galat && (
          <div role='alert' className='mt-6 flex items-start gap-3 rounded-[20px] border border-red-200 bg-red-50 p-4 text-sm text-red-900'>
            <ServerOff className='mt-0.5 size-5 shrink-0' />
            <p className='font-medium'>{galat}</p>
          </div>
        )}

        {aktif && !aktif.admin && (
          <div className='border-garis mt-8 rounded-[20px] border bg-white p-6 text-sm'>
            <p className='text-lg font-medium'>Menu Admin belum aktif di backend ini</p>
            <p className='text-abu mt-1'>
              Di server: isi variabel <code>ADMIN_PASSWORD_HASH</code> (lihat README bagian Admin). Di laptop tanpa password:
            </p>
            <code className='bg-panel mt-3 block rounded-xl px-4 py-3 text-[13px]'>cd backend; $env:SCRAPER_AKTIF="1"; uvicorn api:app --port 8000</code>
          </div>
        )}

        {aktif?.admin && aktif.login && !token && <LoginAdmin />}

        {boleh && aktif && (
          <>
            <SinkronAdmin onBerubah={() => muat()} />
            <div className='border-garis mt-8 grid gap-3 rounded-[24px] border bg-white p-4 md:grid-cols-[1fr_1fr_1.3fr]'>
              <select
                aria-label='Kabupaten / kota'
                value={kabupaten}
                onChange={e => {
                  setKabupaten(e.target.value)
                  setKecamatan('')
                }}
                className={cn(kotak, 'cursor-pointer appearance-none bg-[length:12px] bg-[right_1rem_center] bg-no-repeat pr-9')}
                style={{ backgroundImage: panah }}
              >
                <option value=''>Semua kabupaten/kota</option>
                {meta?.wilayah.map(w => (
                  <option key={w.kabupaten} value={w.kabupaten}>
                    {w.kabupaten} ({w.jumlah - w.berharga} belum berharga)
                  </option>
                ))}
              </select>
              <select
                aria-label='Kecamatan'
                value={kecamatan}
                disabled={!daftarKec.length}
                onChange={e => setKecamatan(e.target.value)}
                className={cn(kotak, 'cursor-pointer appearance-none bg-[length:12px] bg-[right_1rem_center] bg-no-repeat pr-9 disabled:opacity-50')}
                style={{ backgroundImage: panah }}
              >
                <option value=''>Semua kecamatan</option>
                {daftarKec.map(k => (
                  <option key={k.nama} value={k.nama}>
                    {k.nama} ({k.jumlah})
                  </option>
                ))}
              </select>
              <label className='border-garis focus-within:border-aksen flex items-center gap-2 rounded-full border bg-white px-3.5 py-2'>
                <Search className='text-abu size-4 shrink-0' />
                <input value={cari} onChange={e => setCari(e.target.value)} placeholder='Cari nama kafe atau alamat' aria-label='Cari kafe' className='w-full bg-transparent text-sm outline-none' />
                {cari && (
                  <button type='button' onClick={() => setCari('')} aria-label='Hapus pencarian' className='text-abu cursor-pointer'>
                    <X className='size-4' />
                  </button>
                )}
              </label>
              <div className='flex flex-wrap gap-1.5 md:col-span-3' role='radiogroup' aria-label='Status harga'>
                {STATUS.map(s => (
                  <button
                    key={s.v}
                    type='button'
                    role='radio'
                    aria-checked={status === s.v}
                    onClick={() => setStatus(s.v)}
                    className={cn(
                      'cursor-pointer rounded-full border px-3.5 py-1.5 text-[13px] transition-colors',
                      status === s.v ? 'border-tinta bg-tinta text-white' : 'border-garis bg-white hover:border-tinta'
                    )}
                  >
                    {s.t}
                  </button>
                ))}
              </div>
            </div>

            {data && (
              <p className='text-abu mt-4 flex items-center gap-2 text-sm'>
                {data.jumlah} kafe cocok · seluruh data: {data.total_data - data.total_kosong} dari {data.total_data} kafe sudah punya harga
                {memuat && <Loader2 className='size-4 animate-spin' />}
              </p>
            )}

            <ul className='mt-4 flex flex-col gap-3'>
              {data?.kafe.map(k => (
                <BarisKafe
                  key={`${k.id}-${k.dikoreksi}-${k.disembunyikan}-${k.nama}`}
                  k={k}
                  bisaAmbil={!!aktif.scraper}
                  bisaOcr={!!aktif.ocr}
                  onBesar={setBesar}
                  onBerubah={() => muat()}
                />
              ))}
            </ul>
            {data && !data.kafe.length && (
              <p className='border-garis text-abu mt-4 rounded-[20px] border bg-white p-8 text-center text-sm'>Tidak ada kafe yang cocok dengan filter ini.</p>
            )}
            {data && data.kafe.length < data.jumlah && (
              <button
                type='button'
                onClick={() => setJumlahTampil(n => n + PER_HALAMAN)}
                className='border-garis hover:border-tinta mx-auto mt-5 flex cursor-pointer rounded-full border bg-white px-5 py-2 text-sm'
              >
                Tampilkan {Math.min(PER_HALAMAN, data.jumlah - data.kafe.length)} lagi
              </button>
            )}
          </>
        )}
      </div>

      {besar && (
        <div role='dialog' aria-label='Foto menu' onClick={() => setBesar(null)} className='fixed inset-0 z-50 flex cursor-zoom-out items-center justify-center bg-black/80 p-4'>
          <img src={besar} alt='Foto menu' className='max-h-full max-w-full rounded-xl object-contain' />
          <button type='button' aria-label='Tutup' className='absolute top-4 right-4 rounded-full bg-white/15 p-2 text-white'>
            <X className='size-5' />
          </button>
        </div>
      )}
    </div>
  )
}
