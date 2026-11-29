import { useEffect, useMemo, useState } from 'react'
import { Crosshair } from 'lucide-react'
import LabelKendala from '@/components/app/LabelKendala'
import PilihKafe from '@/components/app/PilihKafe'
import type { KafeDaftar, Param, Wilayah } from '@/lib/api'
import { cn } from '@/lib/utils'

const JENIS = ['Kedai Kopi', 'Kafe', 'Lainnya']
const MIN_ULASAN = [0, 25, 50, 100]

const kotak = 'border-garis w-full rounded-full border bg-white px-4 py-2 text-sm outline-none focus:border-aksen focus:ring-2 focus:ring-aksen/20'
const judul = 'text-abu mb-2.5 text-xs font-medium tracking-[0.14em] uppercase'

export type Mode = 'otomatis' | 'pilih'

function Chip({ aktif, onClick, children }: { aktif: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button
      type='button'
      aria-pressed={aktif}
      onClick={onClick}
      className={cn(
        'cursor-pointer rounded-full border px-3.5 py-1.5 text-[13px] transition-colors',
        aktif ? 'border-tinta bg-tinta text-white' : 'border-garis bg-white hover:border-tinta'
      )}
    >
      {children}
    </button>
  )
}

function Segmen<T extends string | boolean>({
  nilai,
  pilihan,
  onUbah,
  label
}: {
  nilai: T
  pilihan: { v: T; t: string }[]
  onUbah: (v: T) => void
  label: string
}) {
  return (
    <div className='border-garis grid grid-cols-2 gap-1 rounded-full border bg-white p-1' role='radiogroup' aria-label={label}>
      {pilihan.map(o => (
        <button
          key={String(o.v)}
          type='button'
          role='radio'
          aria-checked={nilai === o.v}
          onClick={() => onUbah(o.v)}
          className={cn('cursor-pointer rounded-full py-1.5 text-sm transition-colors', nilai === o.v ? 'bg-tinta text-white' : 'text-abu hover:text-tinta')}
        >
          {o.t}
        </button>
      ))}
    </div>
  )
}

/** Kolom angka yang boleh diketik bebas ("-7." tetap tampil); nilai dikirim ke atas hanya bila sudah angka sah. */
function KolomAngka({ nilai, onUbah, min, maks }: { nilai: number; onUbah: (v: number) => void; min: number; maks: number }) {
  const [teks, setTeks] = useState(String(nilai))
  useEffect(() => {
    setTeks(t => (Number(t) === nilai ? t : String(nilai)))
  }, [nilai])
  return (
    <input
      className={cn(kotak, 'mt-1 text-tinta')}
      inputMode='decimal'
      value={teks}
      onChange={e => {
        setTeks(e.target.value)
        const v = Number(e.target.value)
        if (e.target.value.trim() !== '' && Number.isFinite(v) && v >= min && v <= maks) onUbah(v)
      }}
    />
  )
}

const KRITERIA = [
  { nama: 'Jarak', ket: 'Makin dekat makin baik; derajat dekat habis di 10 km.' },
  { nama: 'Rating', ket: 'Makin tinggi makin baik; naik dari 4,2 sampai 5,0.' }
]

function Kelompok({ jenis, ket, children }: { jenis: 'hard' | 'soft'; ket: string; children: React.ReactNode }) {
  return (
    <div role='group' aria-label={`${jenis} constraint`} className={cn('flex flex-col gap-7 border-l-2 pl-4', jenis === 'hard' ? 'border-tinta' : 'border-aksen')}>
      <div>
        <LabelKendala jenis={jenis} />
        <p className='mt-2 text-xs'>{ket}</p>
      </div>
      {children}
    </div>
  )
}

const alih = (daftar: string[], x: string) => (daftar.includes(x) ? daftar.filter(d => d !== x) : [...daftar, x])

export default function FormPreferensi({
  p,
  ubah,
  wilayah,
  kafe,
  mode,
  setMode,
  scraperAktif,
  onLokasiSaya,
  lokasiGalat
}: {
  p: Param
  ubah: (b: Partial<Param>) => void
  wilayah: Wilayah[]
  kafe: KafeDaftar[]
  mode: Mode
  setMode: (m: Mode) => void
  scraperAktif: boolean
  onLokasiSaya: () => void
  lokasiGalat: string | null
}) {
  const kab = p.kabupaten[0] ?? ''
  const kecamatan = useMemo(() => wilayah.find(w => w.kabupaten === kab)?.kecamatan ?? [], [wilayah, kab])
  // Daftar untuk dicentang: kafe di wilayah yang sedang dipilih.
  const kafeWilayah = useMemo(
    () => kafe.filter(k => (!kab || k.kabupaten === kab) && (!p.kecamatan.length || p.kecamatan.includes(k.kecamatan))),
    [kafe, kab, p.kecamatan]
  )

  return (
    <div className='flex flex-col gap-7'>
      {/* Lokasi adalah masukan: dipakai saringan jarak (hard) dan penilaian dekat/jauh (soft). */}
      <section>
        <p className={judul}>Lokasi kamu</p>
        <div className='grid grid-cols-2 gap-2'>
          <label className='text-abu text-xs'>
            Latitude
            <KolomAngka nilai={p.lat} min={-90} maks={90} onUbah={lat => ubah({ lat })} />
          </label>
          <label className='text-abu text-xs'>
            Longitude
            <KolomAngka nilai={p.lng} min={-180} maks={180} onUbah={lng => ubah({ lng })} />
          </label>
        </div>
        <button
          type='button'
          onClick={onLokasiSaya}
          className='border-garis hover:border-tinta mt-2 flex w-full cursor-pointer items-center justify-center gap-2 rounded-full border bg-white px-4 py-2 text-sm'
        >
          <Crosshair className='size-4' /> Pakai lokasi saya
        </button>
        <p className='text-abu mt-2 text-xs'>{lokasiGalat ?? 'Atau klik peta di bawah untuk memilih titik.'}</p>
      </section>

      <Kelompok jenis='hard' ket='Syarat wajib. Kafe yang tidak memenuhi dibuang dan tidak dirangking.'>
        <section>
          <p className={judul}>Wilayah</p>
          <label className='text-abu text-xs' htmlFor='pilih-kabupaten'>
            Kabupaten / kota
          </label>
          <select
            id='pilih-kabupaten'
            value={kab}
            onChange={e => ubah({ kabupaten: e.target.value ? [e.target.value] : [], kecamatan: [] })}
            className={cn(kotak, 'mt-1 cursor-pointer appearance-none bg-[length:12px] bg-[right_1rem_center] bg-no-repeat pr-9')}
            style={{ backgroundImage: "url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 12 8'%3E%3Cpath d='M1 1l5 5 5-5' fill='none' stroke='%2374716c' stroke-width='1.6'/%3E%3C/svg%3E\")" }}
          >
            <option value=''>Semua wilayah</option>
            {wilayah.map(w => (
              <option key={w.kabupaten} value={w.kabupaten}>
                {w.kabupaten} ({w.jumlah} kafe{w.berharga ? `, ${w.berharga} berharga` : ''})
              </option>
            ))}
          </select>

          {kecamatan.length > 1 && (
            <>
              <p className='text-abu mt-3 mb-2 text-xs'>Kecamatan (boleh lebih dari satu)</p>
              <div className='flex flex-wrap gap-2'>
                {kecamatan.map(k => (
                  <Chip key={k.nama} aktif={p.kecamatan.includes(k.nama)} onClick={() => ubah({ kecamatan: alih(p.kecamatan, k.nama) })}>
                    {k.nama} <span className='opacity-60'>{k.jumlah}</span>
                  </Chip>
                ))}
              </div>
            </>
          )}
          <p className='text-abu mt-3 text-xs'>
            Wilayah belum ada di daftar?{' '}
            {scraperAktif ? (
              <a href='#/scraping' className='text-aksen font-medium no-underline hover:underline'>
                Tambahkan lewat menu Scraping
              </a>
            ) : (
              'Data baru ditambahkan lewat scraping di laptop pengelola.'
            )}
          </p>
        </section>

        <section>
          <p className={judul}>Cara memilih</p>
          <Segmen
            label='Cara memilih kafe'
            nilai={mode}
            onUbah={setMode}
            pilihan={[
              { v: 'otomatis', t: 'Rekomendasi' },
              { v: 'pilih', t: 'Pilih sendiri' }
            ]}
          />
          <p className='text-abu mt-2 text-xs'>
            {mode === 'otomatis'
              ? 'Sistem menilai semua kafe di wilayah ini dan menampilkan yang terbaik.'
              : 'Centang kafe incaranmu; sistem mengurutkan mana yang terbaik di antaranya.'}
          </p>
          {mode === 'pilih' && (
            <div className='mt-3'>
              <PilihKafe kafe={kafeWilayah} pilihan={p.pilihan} ubah={pilihan => ubah({ pilihan })} />
            </div>
          )}
        </section>

        <section>
          <p className={judul}>Filter</p>
          <label className='text-abu flex items-center justify-between text-xs'>
            Jarak maksimum
            <b className='text-tinta text-sm font-medium'>{p.maks_km} km</b>
          </label>
          <input
            type='range'
            min={1}
            max={30}
            value={p.maks_km}
            onChange={e => ubah({ maks_km: Number(e.target.value) })}
            className='accent-aksen mt-1 mb-4 w-full'
            aria-label='Jarak maksimum (km)'
          />

          <p className='text-abu mb-2 text-xs'>Jenis</p>
          <div className='mb-4 flex flex-wrap gap-2'>
            {JENIS.map(j => (
              <Chip key={j} aktif={p.jenis.includes(j)} onClick={() => ubah({ jenis: alih(p.jenis, j) })}>
                {j}
              </Chip>
            ))}
          </div>

          <p className='text-abu mb-2 text-xs'>Jumlah ulasan minimal</p>
          <div className='mb-2 flex flex-wrap gap-2' role='group' aria-label='Jumlah ulasan minimal'>
            {MIN_ULASAN.map(n => (
              <Chip key={n} aktif={p.min_ulasan === n} onClick={() => ubah({ min_ulasan: n })}>
                {n ? `${n}+` : 'Semua'}
              </Chip>
            ))}
          </div>
          <p className='text-abu mb-4 text-xs'>
            {p.min_ulasan ? `Kafe dengan ulasan kurang dari ${p.min_ulasan} tidak dirangking.` : 'Berapa pun jumlah ulasannya, kafe ikut dirangking.'}
          </p>

          <label className='flex cursor-pointer items-center gap-2.5 text-sm'>
            <input type='checkbox' checked={p.hanya_24} onChange={e => ubah({ hanya_24: e.target.checked })} className='accent-aksen size-4' />
            Hanya yang buka 24 jam
          </label>
        </section>
      </Kelompok>

      <Kelompok jenis='soft' ket='Dinilai bertahap (0 sampai 1) dengan fuzzy Tsukamoto. Memengaruhi urutan, tidak membuang kafe.'>
        <section>
          <p className={judul}>Preferensi harga</p>
          <Segmen
            label='Soal harga'
            nilai={p.hemat}
            onUbah={hemat => ubah({ hemat })}
            pilihan={[
              { v: true, t: 'Hemat' },
              { v: false, t: 'Bebas' }
            ]}
          />
          <p className='text-abu mt-2 text-xs'>
            {p.hemat ? 'Makin mahal Americano dibanding rata-rata wilayah, makin rendah nilainya.' : 'Harga tidak mengurangi skor.'}
          </p>
          <ul className='mt-4 text-sm'>
            {KRITERIA.map(k => (
              <li key={k.nama} className='border-garis border-t py-2'>
                {k.nama}
                <span className='text-abu block text-xs'>{k.ket}</span>
              </li>
            ))}
          </ul>
        </section>
      </Kelompok>
    </div>
  )
}

