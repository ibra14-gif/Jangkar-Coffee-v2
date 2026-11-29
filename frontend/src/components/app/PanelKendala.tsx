import LabelKendala from '@/components/app/LabelKendala'
import { koma, type Kafe, type Kendala } from '@/lib/api'

const BANDING = [
  ['Pertanyaan', 'Boleh ikut atau tidak?', 'Seberapa cocok?'],
  ['Nilai', 'Ya atau tidak (0 atau 1)', 'Derajat dari 0 sampai 1'],
  ['Bila kurang terpenuhi', 'Kafe dibuang', 'Skor turun, kafe tetap ikut'],
  ['Bisa ditutupi kelebihan lain', 'Tidak', 'Bisa'],
  ['Kapan diterapkan', 'Sebelum perangkingan', 'Fuzzy Tsukamoto: fuzzifikasi sampai skor']
]

function Syarat({ k }: { k: Kendala }) {
  return (
    <ol className='mt-3 text-sm'>
      <li className='flex justify-between gap-3 py-1.5'>
        <span>Semua kafe di data</span>
        <b className='font-semibold tabular-nums'>{k.total}</b>
      </li>
      {k.langkah.map(s => (
        <li key={s.kunci} className={`border-garis border-t py-1.5 ${s.aktif ? '' : 'text-abu'}`}>
          <div className='flex items-baseline justify-between gap-3'>
            <span className='min-w-0'>
              {s.nama} <span className='text-abu'>· {s.nilai}</span>
            </span>
            {s.aktif ? (
              <span className='shrink-0 tabular-nums'>
                <span className='text-abu mr-3 text-xs'>{s.gugur ? `${s.gugur} gugur` : 'tidak ada yang gugur'}</span>
                <b className='font-semibold'>{s.tersisa}</b>
              </span>
            ) : (
              <span className='shrink-0 text-xs'>dilewati</span>
            )}
          </div>
          {s.aktif && (
            <span className='bg-panel mt-1 block h-1.5 rounded-full'>
              <span className='bg-tinta block h-full rounded-full' style={{ width: `${k.total ? (s.tersisa / k.total) * 100 : 0}%` }} />
            </span>
          )}
        </li>
      ))}
    </ol>
  )
}

function Preferensi({ kafe, hemat }: { kafe?: Kafe; hemat: boolean }) {
  const f = kafe?.perhitungan.fuzzifikasi
  const daftar = [
    { nama: 'Dekat', ket: 'penuh di 0 km, habis di 10 km', mu: f?.dekat },
    { nama: 'Rating tinggi', ket: 'mulai di 4,2, penuh di 5,0', mu: f?.rating_tinggi },
    {
      nama: 'Harga cocok',
      ket: hemat ? 'penuh di 80% rata-rata wilayah, habis di 120%' : 'mode Bebas: semua harga cocok',
      mu: f?.cocok
    }
  ]
  return (
    <>
      <p className='text-abu mt-3 text-xs'>{kafe ? <>Contoh pada kafe terpilih: <b className='text-tinta font-medium'>{kafe.nama}</b></> : 'Belum ada kafe yang dinilai.'}</p>
      <ul className='mt-1'>
        {daftar.map(d => (
          <li key={d.nama} className='border-garis border-t py-2 text-sm first:border-0'>
            <div className='flex items-baseline justify-between gap-3'>
              <span>
                {d.nama} <span className='text-abu'>· {d.ket}</span>
              </span>
              {d.mu != null && <b className='shrink-0 font-semibold tabular-nums'>{koma(d.mu, 3)}</b>}
            </div>
            {d.mu != null && (
              <span className='bg-panel mt-1 block h-1.5 rounded-full'>
                <span className='bg-aksen block h-full rounded-full' style={{ width: `${d.mu * 100}%` }} />
              </span>
            )}
          </li>
        ))}
      </ul>
      {kafe && (
        <p className='border-garis flex justify-between border-t pt-2 text-sm'>
          <span>Digabung 6 aturan Tsukamoto menjadi skor</span>
          <b className='font-semibold tabular-nums'>{koma(kafe.skor, 2)}</b>
        </p>
      )}
    </>
  )
}

/** Perbedaan hard constraint (saringan tegas) dan soft constraint (penilaian fuzzy), memakai hasil pencarian saat ini. */
export default function PanelKendala({ kendala: k, kafe, hemat }: { kendala: Kendala; kafe?: Kafe; hemat: boolean }) {
  const jarak = k.langkah.find(s => s.kunci === 'jarak' && s.aktif)
  return (
    <details open className='group mb-6'>
      <summary className='cursor-pointer text-xl font-medium tracking-tight'>Hard constraint dan soft constraint</summary>

      <div className='mt-3 grid gap-3 xl:grid-cols-2'>
        <section className='border-tinta rounded-[20px] border bg-white p-5' aria-label='Hard constraint'>
          <div className='flex items-center gap-2.5'>
            <LabelKendala jenis='hard' />
            <h3 className='font-medium'>Menyaring</h3>
          </div>
          <p className='text-abu mt-2 text-sm'>Syarat wajib. Satu saja tidak terpenuhi, kafe dibuang, setinggi apa pun skornya.</p>
          <Syarat k={k} />
        </section>

        <section className='border-aksen rounded-[20px] border bg-white p-5' aria-label='Soft constraint'>
          <div className='flex items-center gap-2.5'>
            <LabelKendala jenis='soft' />
            <h3 className='font-medium'>Menilai</h3>
          </div>
          <p className='text-abu mt-2 text-sm'>Preferensi yang boleh terpenuhi sebagian. Menentukan urutan, tidak membuang kafe.</p>
          <Preferensi kafe={kafe} hemat={hemat} />
        </section>
      </div>

      <div className='mt-3 grid gap-3 xl:grid-cols-2'>
        <div className='border-garis overflow-x-auto rounded-[20px] border bg-white p-5'>
          <table className='w-full border-collapse text-left text-sm'>
            <thead>
              <tr className='border-garis border-b'>
                <th className='py-2 pr-3 font-medium'>Perbedaan</th>
                <th className='px-3 py-2 font-semibold'>Hard</th>
                <th className='py-2 pl-3 font-semibold'>Soft</th>
              </tr>
            </thead>
            <tbody>
              {BANDING.map(([sifat, hard, soft]) => (
                <tr key={sifat} className='border-garis border-b align-top last:border-0'>
                  <th scope='row' className='text-abu py-2 pr-3 font-normal'>{sifat}</th>
                  <td className='px-3 py-2'>{hard}</td>
                  <td className='py-2 pl-3'>{soft}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className='border-garis rounded-[20px] border bg-white p-5 text-sm'>
          <h3 className='font-medium'>Bukti dari pencarian ini</h3>
          {k.tersingkir.length ? (
            <>
              <p className='text-abu mt-1'>Kafe dengan skor soft tertinggi yang tetap gugur karena hard constraint:</p>
              <ul className='mt-2'>
                {k.tersingkir.map(t => (
                  <li key={`${t.nama}-${t.jarak_km}`} className='border-garis flex items-start justify-between gap-3 border-t py-2'>
                    <span className='min-w-0'>
                      {t.nama}
                      <span className='text-abu block text-xs'>Gugur: {t.alasan.join(', ')} (jarak {koma(t.jarak_km, 2)} km)</span>
                    </span>
                    <span className='shrink-0 text-right tabular-nums'>
                      <span className='text-abu line-through'>{koma(t.skor, 2)}</span>
                      <span className='text-abu block text-xs'>tidak dirangking</span>
                    </span>
                  </li>
                ))}
              </ul>
            </>
          ) : (
            <p className='text-abu mt-1'>
              Belum ada kafe di wilayah ini yang gugur karena jarak, jenis, jam buka, jumlah ulasan, atau pilihanmu. Coba perkecil jarak maksimum atau centang
              buka 24 jam.
            </p>
          )}
          {jarak && (
            <p className='bg-krem mt-3 rounded-2xl p-3'>
              <b className='font-semibold'>Jarak dipakai di keduanya.</b> Sebagai hard constraint, kafe {jarak.nilai.replace('≤', 'lebih jauh dari')} dibuang. Sebagai soft
              constraint, di antara yang lolos, yang lebih dekat mendapat derajat lebih tinggi.
            </p>
          )}
          <p className='text-abu mt-3 text-xs'>
            Pilihan wilayah juga menentukan rata-rata harga, sehingga ikut menggeser batas murah dan mahal pada soft constraint.
          </p>
        </div>
      </div>
    </details>
  )
}
