import { useCallback, useEffect, useRef, useState } from 'react'
import { ChevronLeft, ChevronRight, Maximize2, Minimize2, RotateCcw } from 'lucide-react'
import { GrafikDefuzzifikasi, GrafikKeanggotaan, GrafikKonsekuen, Titik, WARNA, labelNilai } from '@/components/app/fuzzy/Grafik'
import { ambilSimulasi, koma, rupiah, type Kafe, type MasukanSimulasi, type Simulasi } from '@/lib/api'
import { cn } from '@/lib/utils'

const TAHAP = ['Masukan', 'Fuzzifikasi', 'Inferensi', 'Defuzzifikasi', 'Hasil']
const KUNCI_MASUKAN = { jarak: 'jarak_km', rating: 'rating', harga: 'harga' } as const

const kecil = 'text-abu text-xs font-medium tracking-[0.14em] uppercase'
const tombol =
  'border-garis hover:border-tinta flex cursor-pointer items-center gap-1.5 rounded-full border bg-white px-4 py-2 text-sm disabled:cursor-default disabled:opacity-40 disabled:hover:border-garis'

function Penggeser(p: { nama: string; teks: string; nilai: number; min: number; maks: number; langkah: number; onUbah: (v: number) => void }) {
  return (
    <label className='block'>
      <span className='text-abu flex items-baseline justify-between gap-2 text-xs'>
        {p.nama}
        <b className='text-tinta text-base font-semibold tabular-nums'>{p.teks}</b>
      </span>
      <input
        type='range'
        className='accent-aksen mt-1 w-full'
        min={p.min}
        max={p.maks}
        step={p.langkah}
        value={p.nilai}
        onChange={e => p.onUbah(Number(e.target.value))}
        aria-valuetext={p.teks}
      />
    </label>
  )
}

function Masukan({ s, kafe, simulasi }: { s: Simulasi; kafe: Kafe; simulasi: boolean }) {
  const m = s.masukan
  const asal = kafe.perhitungan.harga
  const kartu = [
    { nama: 'Jarak', nilai: labelNilai('jarak', m.jarak_km), ket: 'Dari lokasimu ke kafe, rumus Haversine.' },
    { nama: 'Rating', nilai: labelNilai('rating', m.rating), ket: 'Rating Google Maps.' },
    {
      nama: 'Harga Americano',
      nilai: rupiah(m.harga),
      ket:
        !simulasi && asal.sumber === 'latte' && asal.latte != null
          ? `Diisi dari kafe dengan harga Café Latte ${rupiah(asal.latte)} yang sama atau terdekat.`
          : `Rata-rata wilayah ${rupiah(m.rata_rata)}.`
    }
  ]
  return (
    <>
      <div className='grid gap-3 md:grid-cols-3'>
        {kartu.map(k => (
          <div key={k.nama} className='bg-krem rounded-2xl p-5'>
            <p className={kecil}>{k.nama}</p>
            <p className='mt-2 text-3xl font-semibold tracking-tight'>{k.nilai}</p>
            <p className='text-abu mt-2 text-sm'>{k.ket}</p>
          </div>
        ))}
      </div>
      <p className='mt-4 text-sm leading-relaxed'>
        Mode <b>{m.hemat ? 'Hemat' : 'Bebas'}</b>. Rata-rata harga Americano {rupiah(m.rata_rata)}: murah penuh bila ≤ {rupiah(m.murah_penuh)}, mahal
        penuh bila ≥ {rupiah(m.mahal_penuh)}, di antaranya bernilai sebagian. Ketiga angka tegas ini diubah menjadi derajat keanggotaan (0 sampai 1) pada
        tahap berikutnya.
      </p>
    </>
  )
}

function Fuzzifikasi({ s, onUbah, penuh }: { s: Simulasi; onUbah: (b: Partial<MasukanSimulasi>) => void; penuh: boolean }) {
  // Layar penuh yang lebar: ketiga variabel berdampingan supaya terlihat sekaligus.
  return (
    <>
      <p className='text-abu text-sm'>Garis hitam adalah nilai masukan; titik potongnya dengan tiap garis adalah derajat keanggotaan μ. Seret grafik untuk mencoba nilai lain.</p>
      <div className={cn(penuh && 'xl:grid xl:grid-cols-3 xl:gap-8')}>
        {s.variabel.map(v => (
          <section
            key={v.kunci}
            className={cn('border-garis mt-4 grid content-start gap-5 border-t pt-4 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]', penuh && 'xl:grid-cols-1 xl:gap-2')}
          >
            <div>
              <h4 className='text-sm font-medium'>
                {v.nama} {v.kunci === 'jarak' && <span className='text-abu font-normal'>(km)</span>}
              </h4>
              <GrafikKeanggotaan v={v} onUbah={x => onUbah({ [KUNCI_MASUKAN[v.kunci]]: x })} />
            </div>
            <ul className='self-center'>
              {v.himpunan.map(h => (
                <li key={h.kunci} className='py-1.5'>
                  <p className='flex items-center gap-2 text-sm'>
                    <Titik warna={WARNA[h.kunci]} />
                    μ {h.nama}
                    <b className='ml-auto text-lg font-semibold tabular-nums'>{koma(h.nilai, 3)}</b>
                  </p>
                  <p className='text-abu pl-[18px] text-[13px] tabular-nums'>{h.rumus}</p>
                </li>
              ))}
              {v.kunci === 'harga' && (
                <li className='bg-krem mt-2 rounded-2xl p-3 text-sm'>
                  <p className='font-medium'>Derajat harga yang dipakai aturan</p>
                  <p className='mt-1 tabular-nums'>Cocok: {s.harga_cocok.rumus}</p>
                  <p className='tabular-nums'>Tidak cocok: {s.harga_cocok.rumus_tidak_cocok}</p>
                </li>
              )}
            </ul>
          </section>
        ))}
      </div>
    </>
  )
}

function Inferensi({ s }: { s: Simulasi }) {
  return (
    <>
      <p className='text-abu text-sm'>
        Kekuatan aturan α: AND mengambil nilai terkecil (min), OR mengambil nilai terbesar (max). Tiap α lalu dibaca balik pada konsekuen monotonnya untuk
        mendapat z: skor tinggi z = 100·α, skor rendah z = 100·(1 − α).
      </p>
      <div className='mt-4 grid gap-3 md:grid-cols-2 xl:grid-cols-3'>
        {s.aturan.map(a => (
          <article key={a.kode} className='border-garis flex flex-col rounded-2xl border p-4'>
            <p className='flex items-start gap-2 text-sm'>
              <b className='font-semibold'>{a.kode}</b>
              <span className='flex-1'>{a.teks}</span>
              {a.alpha === 0 && <span className='bg-panel text-abu shrink-0 rounded-full px-2 py-0.5 text-xs'>tidak aktif</span>}
            </p>
            <p className='text-abu mt-2 text-[13px]'>{a.premis.map(p => `${p.nama} = ${koma(p.nilai, 3)}`).join(' · ')}</p>
            <p className='mt-1 text-sm font-medium tabular-nums'>α = {a.rumus_alpha}</p>
            <div className={cn('mx-auto mt-auto w-full max-w-[19rem] pt-2', a.alpha === 0 && 'opacity-50')}>
              <GrafikKonsekuen a={a} />
            </div>
            <p className='text-sm font-medium tabular-nums'>z = {a.rumus_z}</p>
          </article>
        ))}
      </div>
    </>
  )
}

function Defuzzifikasi({ s }: { s: Simulasi }) {
  const d = s.defuzzifikasi
  return (
    <>
      <p className='text-abu mb-4 text-sm'>Semua z digabung menjadi satu skor dengan rata-rata terbobot: z* = Σ(α × z) / Σα.</p>
      <GrafikDefuzzifikasi aturan={s.aturan} z={d.z} />
      <div className='bg-krem mt-5 space-y-2 rounded-2xl p-4 text-sm leading-relaxed tabular-nums'>
        <p>
          <b>Σ(α × z)</b> = {d.pembilang} = <b>{koma(d.jumlah_alpha_z, 2)}</b>
        </p>
        <p>
          <b>Σα</b> = {d.penyebut} = <b>{koma(d.jumlah_alpha, 3)}</b>
        </p>
        <p className='text-base'>
          <b>z*</b> = {d.rumus}
        </p>
      </div>
      <p className='text-abu mt-3 text-sm'>
        Cek ringkas: aturan berpasangan, jadi hasil yang sama didapat dari rata-rata α aturan R1, R3, R5: {d.ringkas}. Angka tampil dibulatkan.
      </p>
    </>
  )
}

function HasilAkhir({ s, kafe, semua, pilih, onPilih, simulasi }: { s: Simulasi; kafe: Kafe; semua: Kafe[]; pilih: number; onPilih: (i: number) => void; simulasi: boolean }) {
  const mulai = Math.max(0, Math.min(pilih - 4, semua.length - 10))
  return (
    <div className='grid gap-8 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]'>
      <div>
        <p className={kecil}>{simulasi ? 'Skor simulasi' : 'Skor akhir'}</p>
        <p className='text-aksen mt-1 text-7xl font-semibold tracking-tight'>{koma(s.defuzzifikasi.z, 2)}</p>
        <p className='text-abu text-sm'>dari 100</p>
        <p className='mt-4 text-sm leading-relaxed'>
          {simulasi
            ? `Ini hasil angka yang digeser. Skor asli ${kafe.nama} adalah ${koma(kafe.skor, 2)} (peringkat ${kafe.peringkat}).`
            : `${kafe.nama} berada di peringkat ${kafe.peringkat}. Kafe diurutkan dari z* tertinggi; bila sama, yang lebih dekat didahulukan.`}
        </p>
      </div>
      <div>
        <p className={`${kecil} mb-2`}>Posisi di hasil rekomendasi</p>
        <ol>
          {semua.slice(mulai, mulai + 10).map((k, i) => {
            const aktif = mulai + i === pilih
            return (
              <li key={k.id}>
                <button
                  type='button'
                  onClick={() => onPilih(mulai + i)}
                  aria-current={aktif}
                  className={cn('hover:bg-krem grid w-full cursor-pointer grid-cols-[2rem_minmax(0,1fr)_minmax(0,1fr)_3.5rem] items-center gap-2 rounded-lg px-2 py-1.5 text-left text-sm', aktif && 'bg-krem font-semibold')}
                >
                  <span className='text-abu tabular-nums'>{k.peringkat}</span>
                  <span className='truncate'>{k.nama}</span>
                  <span className='h-2.5'>
                    <span className={cn('block h-full rounded-r-[4px]', aktif ? 'bg-aksen' : 'bg-[#bdbab3]')} style={{ width: `${k.skor}%` }} />
                  </span>
                  <span className='text-right tabular-nums'>{koma(k.skor, 2)}</span>
                </button>
              </li>
            )
          })}
        </ol>
      </div>
    </div>
  )
}

/** Perhitungan fuzzy Tsukamoto tahap demi tahap untuk presentasi. Semua angka dan rumus dihitung di backend Python. */
export default function PenjelasanFuzzy({ kafe, pilih, onPilih, hemat }: { kafe: Kafe[]; pilih: number; onPilih: (i: number) => void; hemat: boolean }) {
  const dipilih = kafe[pilih] ?? kafe[0]
  const rata = dipilih.perhitungan.harga.rata_rata
  const asli: MasukanSimulasi = { jarak_km: dipilih.jarak_km, rating: dipilih.rating, harga: dipilih.perhitungan.harga.americano }

  // Angka geseran berlaku hanya untuk kafe dan data yang sama; ganti kafe atau lokasi kembali ke data asli.
  const kunci = [dipilih.id, asli.jarak_km, asli.rating, asli.harga, rata, hemat].join('|')
  const [geser, setGeser] = useState<{ kunci: string; nilai: MasukanSimulasi } | null>(null)
  const simulasi = geser?.kunci === kunci
  const { jarak_km, rating, harga } = geser?.kunci === kunci ? geser.nilai : asli
  const ubah = (b: Partial<MasukanSimulasi>) => setGeser({ kunci, nilai: { jarak_km, rating, harga, ...b } })

  const [data, setData] = useState<Simulasi | null>(null)
  const [galat, setGalat] = useState<string | null>(null)
  useEffect(() => {
    const ac = new AbortController()
    const id = setTimeout(() => {
      ambilSimulasi({ jarak_km, rating, harga }, rata, hemat, ac.signal)
        .then(s => {
          setData(s)
          setGalat(null)
        })
        .catch(e => {
          if (!ac.signal.aborted) setGalat(e instanceof Error ? e.message : 'Terjadi kesalahan.')
        })
    }, 40)
    return () => {
      clearTimeout(id)
      ac.abort()
    }
  }, [jarak_km, rating, harga, rata, hemat])

  const [tahap, setTahap] = useState(0)
  const pindah = useCallback((d: number) => setTahap(t => Math.min(TAHAP.length - 1, Math.max(0, t + d))), [])

  const panel = useRef<HTMLDivElement>(null)
  const [penuh, setPenuh] = useState(false)
  useEffect(() => {
    const cek = () => setPenuh(!!panel.current && document.fullscreenElement === panel.current)
    document.addEventListener('fullscreenchange', cek)
    return () => document.removeEventListener('fullscreenchange', cek)
  }, [])
  // Layar penuh: tombol panah dan PageUp/PageDown (remote presentasi) berpindah tahap.
  useEffect(() => {
    if (!penuh) return
    const tekan = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLSelectElement) return
      const arah = e.key === 'ArrowRight' || e.key === 'PageDown' ? 1 : e.key === 'ArrowLeft' || e.key === 'PageUp' ? -1 : 0
      if (!arah) return
      e.preventDefault()
      pindah(arah)
    }
    window.addEventListener('keydown', tekan)
    return () => window.removeEventListener('keydown', tekan)
  }, [penuh, pindah])

  const bulat500 = (v: number, f: (n: number) => number) => f(v / 500) * 500

  return (
    <div ref={panel} className={cn('border-garis rounded-[20px] border bg-white p-5', penuh && 'overflow-y-auto rounded-none border-0 px-8 py-4')}>
      <div className='flex flex-wrap items-center gap-3'>
        <label className='flex min-w-0 flex-1 items-center gap-2 text-sm'>
          <span className='text-abu shrink-0'>Kafe</span>
          <select
            className='border-garis focus:border-aksen min-w-0 flex-1 rounded-full border bg-white px-4 py-2 font-medium outline-none sm:max-w-md'
            value={dipilih.id}
            onChange={e => onPilih(kafe.findIndex(k => k.id === e.target.value))}
          >
            {kafe.map(k => (
              <option key={k.id} value={k.id}>
                {k.peringkat}. {k.nama} ({koma(k.skor, 2)})
              </option>
            ))}
          </select>
        </label>
        <button type='button' className={tombol} onClick={() => (penuh ? document.exitFullscreen() : panel.current?.requestFullscreen())}>
          {penuh ? <Minimize2 className='size-4' /> : <Maximize2 className='size-4' />}
          {penuh ? 'Keluar layar penuh' : 'Layar penuh'}
        </button>
      </div>

      <div className='mt-4 grid gap-4 sm:grid-cols-3'>
        <Penggeser nama='Jarak' teks={labelNilai('jarak', jarak_km)} nilai={jarak_km} min={0} maks={Math.max(15, Math.ceil(asli.jarak_km))} langkah={0.01} onUbah={v => ubah({ jarak_km: v })} />
        <Penggeser nama='Rating' teks={labelNilai('rating', rating)} nilai={rating} min={Math.min(3, asli.rating)} maks={5} langkah={0.1} onUbah={v => ubah({ rating: v })} />
        <Penggeser
          nama='Harga Americano'
          teks={rupiah(harga)}
          nilai={harga}
          min={Math.max(1000, bulat500(Math.min(0.4 * rata, asli.harga), Math.floor))}
          maks={bulat500(Math.max(1.6 * rata, asli.harga), Math.ceil)}
          langkah={500}
          onUbah={v => ubah({ harga: v })}
        />
      </div>
      <div className='mt-2 flex min-h-9 flex-wrap items-center gap-3 text-sm' aria-live='polite'>
        {simulasi ? (
          <>
            <span className='bg-aksen/15 rounded-full px-3 py-1 text-xs font-medium'>Simulasi: angka sudah digeser</span>
            <button type='button' className='text-abu hover:text-tinta flex cursor-pointer items-center gap-1 text-xs underline' onClick={() => setGeser(null)}>
              <RotateCcw className='size-3.5' /> Kembalikan ke data kafe
            </button>
          </>
        ) : (
          <span className='text-abu text-xs'>Angka dari data kafe. Geser untuk melihat pengaruhnya.</span>
        )}
        {data && (
          <span className='ml-auto'>
            Skor z* <b className='text-aksen text-xl font-semibold tabular-nums'>{koma(data.defuzzifikasi.z, 2)}</b>
          </span>
        )}
      </div>

      <nav aria-label='Tahap perhitungan' className='border-garis mt-3 border-t pt-4'>
        <ol className='flex flex-wrap gap-2'>
          {TAHAP.map((nama, i) => (
            <li key={nama}>
              <button
                type='button'
                aria-current={i === tahap ? 'step' : undefined}
                onClick={() => setTahap(i)}
                className={cn('cursor-pointer rounded-full border px-4 py-1.5 text-sm transition-colors', i === tahap ? 'border-tinta bg-tinta text-white' : 'border-garis hover:border-tinta bg-white')}
              >
                {i + 1}. {nama}
              </button>
            </li>
          ))}
        </ol>
      </nav>

      {galat && (
        <p role='alert' className='mt-4 rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-900'>
          Rincian perhitungan tidak bisa diambil: {galat} Pastikan backend Python sudah versi terbaru dan dinyalakan ulang.
        </p>
      )}

      <div className='mt-5'>
        <h3 className='mb-2 text-xl font-medium tracking-tight'>
          Tahap {tahap + 1}: {TAHAP[tahap]}
        </h3>
        {!data ? (
          !galat && <p className='text-abu text-sm'>Menghitung di backend Python…</p>
        ) : tahap === 0 ? (
          <Masukan s={data} kafe={dipilih} simulasi={simulasi} />
        ) : tahap === 1 ? (
          <Fuzzifikasi s={data} onUbah={ubah} penuh={penuh} />
        ) : tahap === 2 ? (
          <Inferensi s={data} />
        ) : tahap === 3 ? (
          <Defuzzifikasi s={data} />
        ) : (
          <HasilAkhir s={data} kafe={dipilih} semua={kafe} pilih={pilih} onPilih={onPilih} simulasi={simulasi} />
        )}
      </div>

      <div className='border-garis mt-6 flex justify-between border-t pt-4'>
        <button type='button' className={tombol} onClick={() => pindah(-1)} disabled={tahap === 0}>
          <ChevronLeft className='size-4' /> Kembali
        </button>
        <button type='button' className={tombol} onClick={() => pindah(1)} disabled={tahap === TAHAP.length - 1}>
          Lanjut <ChevronRight className='size-4' />
        </button>
      </div>
    </div>
  )
}
