import { useState } from 'react'
import { Loader2, RotateCcw } from 'lucide-react'
import { simpanKoreksi, type KafeAdmin } from '@/lib/api'
import { cn } from '@/lib/utils'

const kotak = 'border-garis w-full rounded-xl border bg-white px-3 py-1.5 text-sm outline-none focus:border-aksen focus:ring-2 focus:ring-aksen/20'

type Kolom = 'nama_maps' | 'kategori' | 'kabupaten' | 'kecamatan' | 'alamat' | 'rating' | 'lat' | 'lng' | 'buka_24_jam'
const KOLOM: { k: Kolom; t: string; lebar?: boolean; angka?: boolean }[] = [
  { k: 'nama_maps', t: 'Nama', lebar: true },
  { k: 'kategori', t: 'Kategori (Kedai Kopi / Kafe / lainnya)' },
  { k: 'buka_24_jam', t: 'Buka 24 jam' },
  { k: 'kabupaten', t: 'Kabupaten/kota' },
  { k: 'kecamatan', t: 'Kecamatan' },
  { k: 'alamat', t: 'Alamat', lebar: true },
  { k: 'rating', t: 'Rating (1–5)', angka: true },
  { k: 'lat', t: 'Latitude', angka: true },
  { k: 'lng', t: 'Longitude', angka: true }
]

const awal = (k: KafeAdmin): Record<Kolom, string> => ({
  nama_maps: k.nama,
  kategori: k.kategori,
  kabupaten: k.kabupaten,
  kecamatan: k.kecamatan,
  alamat: k.alamat,
  rating: k.rating == null ? '' : String(k.rating),
  lat: String(k.lat),
  lng: String(k.lng),
  buka_24_jam: k.buka_24_jam
})

/** Perbaiki data hasil scraping yang kurang lengkap/salah. Hanya kolom yang diubah yang dikirim; data Excel tidak disentuh. */
export default function EditKafe({ k, onTersimpan }: { k: KafeAdmin; onTersimpan: () => void }) {
  const [nilai, setNilai] = useState(() => awal(k))
  const [sembunyi, setSembunyi] = useState(k.disembunyikan)
  const [proses, setProses] = useState(false)
  const [pesan, setPesan] = useState<{ teks: string; galat?: boolean } | null>(null)
  const asli = awal(k)
  const ubah = Object.fromEntries(KOLOM.filter(c => nilai[c.k].trim() !== asli[c.k]).map(c => [c.k, nilai[c.k].trim()]))
  const adaUbah = Object.keys(ubah).length > 0 || sembunyi !== k.disembunyikan

  const kirim = async (isi: Record<string, string | boolean>, sukses: string) => {
    setProses(true)
    setPesan(null)
    try {
      await simpanKoreksi(k.id, isi)
      setPesan({ teks: sukses })
      onTersimpan()
    } catch (e) {
      setPesan({ teks: e instanceof Error ? e.message : 'Gagal menyimpan.', galat: true })
    } finally {
      setProses(false)
    }
  }

  return (
    <form
      onSubmit={e => {
        e.preventDefault()
        if (adaUbah) kirim({ ...ubah, sembunyikan: sembunyi ? '1' : '' }, 'Koreksi tersimpan dan langsung dipakai di menu Rekomendasi.')
      }}
      className='bg-panel/50 mt-3 rounded-2xl p-3'
    >
      <div className='grid gap-2 sm:grid-cols-3'>
        {KOLOM.map(c => (
          <label key={c.k} className={cn('text-abu text-[11px]', c.lebar && 'sm:col-span-3')}>
            {c.t}
            {c.k === 'buka_24_jam' ? (
              <select value={nilai[c.k]} onChange={e => setNilai(v => ({ ...v, [c.k]: e.target.value }))} className={cn(kotak, 'text-tinta mt-0.5 cursor-pointer')}>
                {!['Ya', 'Tidak'].includes(nilai[c.k]) && <option value={nilai[c.k]}>{nilai[c.k] || 'Tidak diketahui'}</option>}
                <option value='Ya'>Ya</option>
                <option value='Tidak'>Tidak</option>
              </select>
            ) : (
              <input
                value={nilai[c.k]}
                inputMode={c.angka ? 'decimal' : undefined}
                onChange={e => setNilai(v => ({ ...v, [c.k]: e.target.value }))}
                className={cn(kotak, 'text-tinta mt-0.5', nilai[c.k].trim() !== asli[c.k] && 'border-aksen')}
              />
            )}
          </label>
        ))}
      </div>
      <label className='mt-3 flex cursor-pointer items-center gap-2 text-sm'>
        <input type='checkbox' checked={sembunyi} onChange={e => setSembunyi(e.target.checked)} className='accent-aksen size-4' />
        Sembunyikan dari Rekomendasi (bukan kafe, tutup permanen, atau data ganda)
      </label>
      <div className='mt-3 flex flex-wrap items-center gap-2'>
        <button
          type='submit'
          disabled={!adaUbah || proses}
          className='bg-tinta flex cursor-pointer items-center gap-1.5 rounded-full px-4 py-1.5 text-sm font-medium text-white disabled:cursor-default disabled:opacity-40'
        >
          {proses && <Loader2 className='size-4 animate-spin' />} Simpan koreksi
        </button>
        {k.dikoreksi && (
          <button
            type='button'
            disabled={proses}
            onClick={() => kirim({ reset: true }, 'Koreksi dihapus, kafe kembali memakai data scraping.')}
            className='border-garis hover:border-tinta flex cursor-pointer items-center gap-1.5 rounded-full border bg-white px-3.5 py-1.5 text-[13px]'
          >
            <RotateCcw className='size-3.5' /> Kembalikan ke data scraping
          </button>
        )}
        {pesan && <span className={cn('text-xs', pesan.galat ? 'text-red-700' : 'text-abu')}>{pesan.teks}</span>}
      </div>
    </form>
  )
}
