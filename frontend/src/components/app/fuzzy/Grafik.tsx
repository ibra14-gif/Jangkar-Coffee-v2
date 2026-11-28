import type { AturanSimulasi, Variabel } from '@/lib/api'
import { koma } from '@/lib/api'

/** Satu warna per makna di semua grafik: biru = sisi baik, jingga = sisi buruk, hijau toska = sedang. */
export const WARNA: Record<string, string> = {
  dekat: '#257de0',
  rating_tinggi: '#257de0',
  murah: '#257de0',
  tinggi: '#257de0',
  sedang: '#00b894',
  jauh: '#f47230',
  rating_rendah: '#f47230',
  mahal: '#f47230',
  rendah: '#f47230'
}

const GARIS = '#e7e7e7'
const SUMBU = '#c2c2c2'
const TINTA = '#171717'
const ABU = '#666666'

export function Titik({ warna }: { warna: string }) {
  return <span aria-hidden className='inline-block size-2.5 shrink-0 rounded-full' style={{ background: warna }} />
}

export function labelNilai(kunci: Variabel['kunci'], v: number) {
  if (kunci === 'jarak') return `${koma(v, 2)} km`
  if (kunci === 'rating') return koma(v, 1)
  return `Rp ${Math.round(v).toLocaleString('id-ID')}`
}

function labelSumbu(kunci: Variabel['kunci'], v: number) {
  if (kunci === 'harga') return `${(v / 1000).toLocaleString('id-ID', { maximumFractionDigits: 1 })} rb`
  return v.toLocaleString('id-ID', { maximumFractionDigits: 1 })
}

const LANGKAH = { jarak: 0.01, rating: 0.1, harga: 500 }

/** Fungsi keanggotaan satu variabel. Garis vertikal = masukan; klik atau seret grafik untuk mengubahnya. */
export function GrafikKeanggotaan({ v, onUbah }: { v: Variabel; onUbah: (x: number) => void }) {
  const L = 36, R = 24, T = 30, B = 30, W = 560, H = 230
  const [d0, d1] = v.domain
  const x = (n: number) => L + ((n - d0) / (d1 - d0 || 1)) * (W - L - R)
  const y = (mu: number) => T + (1 - mu) * (H - T - B)

  // Label sumbu: titik patah didahulukan; label yang akan bertumpuk dilewati.
  const ujung = [v.titik[0], v.titik[v.titik.length - 1]]
  const label: number[] = []
  for (const n of [...v.titik.slice(1, -1), ...ujung]) if (label.every(m => Math.abs(x(m) - x(n)) >= 46)) label.push(n)

  const geser = (e: React.PointerEvent<SVGSVGElement>) => {
    const kotak = e.currentTarget.getBoundingClientRect()
    const px = ((e.clientX - kotak.left) / kotak.width) * W
    const mentah = d0 + ((px - L) / (W - L - R)) * (d1 - d0)
    const langkah = LANGKAH[v.kunci]
    const bulat = Math.round(mentah / langkah) * langkah
    onUbah(+Math.min(d1, Math.max(d0, bulat)).toFixed(2))
  }

  const posisi = x(v.nilai)
  return (
    <svg
      viewBox={`0 0 ${W} ${H}`}
      className='w-full cursor-ew-resize select-none'
      style={{ touchAction: 'pan-y' }}
      role='img'
      aria-label={`Fungsi keanggotaan ${v.nama}. Masukan ${labelNilai(v.kunci, v.nilai)}: ${v.himpunan.map(h => `${h.nama} ${koma(h.nilai, 3)}`).join(', ')}.`}
      onPointerDown={e => {
        e.currentTarget.setPointerCapture(e.pointerId)
        geser(e)
      }}
      onPointerMove={e => e.currentTarget.hasPointerCapture(e.pointerId) && geser(e)}
    >
      {[0, 0.5, 1].map(mu => (
        <g key={mu}>
          <line x1={L} x2={W - R} y1={y(mu)} y2={y(mu)} stroke={mu === 0 ? SUMBU : GARIS} />
          <text x={L - 8} y={y(mu) + 4} textAnchor='end' fontSize='12' fill={ABU}>
            {koma(mu, mu === 0.5 ? 1 : 0)}
          </text>
        </g>
      ))}
      {label.map(n => (
        <g key={n}>
          <line x1={x(n)} x2={x(n)} y1={y(0)} y2={y(0) + 4} stroke={SUMBU} />
          <text x={x(n)} y={H - 10} textAnchor='middle' fontSize='12' fill={ABU}>
            {labelSumbu(v.kunci, n)}
          </text>
        </g>
      ))}
      {v.himpunan.map(h => (
        <polyline
          key={h.kunci}
          points={h.kurva.map(([a, mu]) => `${x(a)},${y(mu)}`).join(' ')}
          fill='none'
          stroke={WARNA[h.kunci]}
          strokeWidth='2.5'
          strokeLinejoin='round'
          strokeLinecap='round'
        />
      ))}
      <line x1={posisi} x2={posisi} y1={T - 8} y2={y(0)} stroke={TINTA} strokeWidth='1.5' />
      <text
        x={posisi}
        y={T - 14}
        textAnchor={posisi < 90 ? 'start' : posisi > W - 90 ? 'end' : 'middle'}
        fontSize='13'
        fontWeight='600'
        fill={TINTA}
      >
        {labelNilai(v.kunci, v.nilai)}
      </text>
      {v.himpunan.map(h => (
        <circle key={h.kunci} cx={posisi} cy={y(h.nilai)} r='6' fill={WARNA[h.kunci]} stroke='#fff' strokeWidth='2'>
          <title>{`${h.nama}: ${koma(h.nilai, 3)}`}</title>
        </circle>
      ))}
    </svg>
  )
}

/** Konsekuen monoton satu aturan: tarik α mendatar sampai garis, lalu turun untuk membaca z. */
export function GrafikKonsekuen({ a }: { a: AturanSimulasi }) {
  const L = 30, R = 16, T = 12, B = 26, W = 260, H = 160
  const x = (z: number) => L + (z / 100) * (W - L - R)
  const y = (mu: number) => T + (1 - mu) * (H - T - B)
  const naik = a.konsekuen === 'tinggi'
  const warna = WARNA[a.konsekuen]
  return (
    <svg
      viewBox={`0 0 ${W} ${H}`}
      className='w-full'
      role='img'
      aria-label={`${a.kode}: himpunan skor ${a.konsekuen}. Alpha ${koma(a.alpha, 3)} menghasilkan z ${koma(a.z, 2)}.`}
    >
      {[0, 1].map(mu => (
        <g key={mu}>
          <line x1={L} x2={W - R} y1={y(mu)} y2={y(mu)} stroke={mu === 0 ? SUMBU : GARIS} />
          <text x={L - 7} y={y(mu) + 4} textAnchor='end' fontSize='11' fill={ABU}>
            {mu}
          </text>
        </g>
      ))}
      {[0, 50, 100].map(z => (
        <text key={z} x={x(z)} y={H - 8} textAnchor='middle' fontSize='11' fill={ABU}>
          {z}
        </text>
      ))}
      <line x1={x(0)} y1={y(naik ? 0 : 1)} x2={x(100)} y2={y(naik ? 1 : 0)} stroke={warna} strokeWidth='2.5' strokeLinecap='round' />
      <polyline points={`${x(0)},${y(a.alpha)} ${x(a.z)},${y(a.alpha)} ${x(a.z)},${y(0)}`} fill='none' stroke={TINTA} strokeWidth='1.25' />
      <circle cx={x(a.z)} cy={y(a.alpha)} r='5.5' fill={warna} stroke='#fff' strokeWidth='2' />
    </svg>
  )
}

/** Tiap aturan: bobotnya (α) dan nilai z-nya, dengan garis z* sebagai rata-rata terbobot. */
export function GrafikDefuzzifikasi({ aturan, z }: { aturan: AturanSimulasi[]; z: number }) {
  const kolom = 'grid grid-cols-[2.5rem_minmax(0,1fr)_minmax(0,2fr)] items-center gap-x-4'
  return (
    <div>
      <div className={`${kolom} text-abu pb-2 text-xs`}>
        <span>Aturan</span>
        <span>Bobot α (0–1)</span>
        <span>Nilai z (0–100)</span>
      </div>
      {aturan.map(a => (
        <div key={a.kode} className={`${kolom} border-garis border-t py-2 text-sm`} title={a.teks}>
          <span className='font-medium'>{a.kode}</span>
          <span className='flex items-center gap-2'>
            <span className='h-3 flex-1'>
              <span className='block h-full rounded-r-[4px]' style={{ width: `${a.alpha * 100}%`, background: WARNA[a.konsekuen] }} />
            </span>
            <span className='w-12 text-right tabular-nums'>{koma(a.alpha, 3)}</span>
          </span>
          <span className='flex items-center gap-3'>
            <span className='relative h-5 flex-1'>
              <span className='bg-garis absolute inset-x-0 top-1/2 h-px' />
              <span className='bg-tinta absolute inset-y-[-0.5rem] w-0.5 -translate-x-1/2' style={{ left: `${z}%` }} />
              <span
                className='absolute top-1/2 size-3 -translate-x-1/2 -translate-y-1/2 rounded-full ring-2 ring-white'
                style={{ left: `${a.z}%`, background: WARNA[a.konsekuen], opacity: a.alpha > 0 ? 1 : 0.3 }}
              />
            </span>
            <span className='w-12 text-right tabular-nums'>{koma(a.z, 2)}</span>
          </span>
        </div>
      ))}
      <div className='text-abu mt-3 flex flex-wrap gap-x-5 gap-y-1 text-xs'>
        <span className='flex items-center gap-1.5'>
          <Titik warna={WARNA.tinggi} /> aturan skor tinggi
        </span>
        <span className='flex items-center gap-1.5'>
          <Titik warna={WARNA.rendah} /> aturan skor rendah
        </span>
        <span className='flex items-center gap-1.5'>
          <span aria-hidden className='bg-tinta inline-block h-3 w-0.5' /> z* = {koma(z, 2)}
        </span>
        <span>Titik pudar = aturan tidak aktif (α = 0)</span>
      </div>
    </div>
  )
}
