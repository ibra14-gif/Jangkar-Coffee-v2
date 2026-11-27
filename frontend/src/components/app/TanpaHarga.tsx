import { koma, type KafeRingkas } from '@/lib/api'

/** Kafe yang cocok dengan filter tetapi belum punya harga Americano/Latte: ditampilkan, tidak dirangking. */
export default function TanpaHarga({ kafe, total }: { kafe: KafeRingkas[]; total: number }) {
  return (
    <div className='border-garis max-h-[360px] overflow-auto rounded-[20px] border bg-white'>
      <table className='w-full border-collapse text-sm'>
        <thead>
          <tr className='text-abu'>
            <th className='bg-panel border-garis sticky top-0 border-b px-3 py-2.5 text-left font-medium'>Nama kafe</th>
            <th className='bg-panel border-garis sticky top-0 border-b px-3 py-2.5 text-left font-medium'>Kecamatan</th>
            <th className='bg-panel border-garis sticky top-0 border-b px-3 py-2.5 text-right font-medium'>Rating</th>
            <th className='bg-panel border-garis sticky top-0 border-b px-3 py-2.5 text-right font-medium'>Jarak (km)</th>
            <th className='bg-panel border-garis sticky top-0 border-b px-3 py-2.5 text-left font-medium'>Peta</th>
          </tr>
        </thead>
        <tbody>
          {kafe.map(k => (
            <tr key={k.id} className='border-garis border-b last:border-0'>
              <td className='max-w-[260px] truncate px-3 py-2.5' title={k.nama}>
                {k.nama}
              </td>
              <td className='px-3 py-2.5'>{k.kecamatan}</td>
              <td className='px-3 py-2.5 text-right tabular-nums'>{koma(k.rating)}</td>
              <td className='px-3 py-2.5 text-right tabular-nums'>{koma(k.jarak_km, 2)}</td>
              <td className='px-3 py-2.5'>
                <a href={k.maps} target='_blank' rel='noopener' className='text-aksen font-medium no-underline hover:underline'>
                  Buka
                </a>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {total > kafe.length && <p className='text-abu border-garis border-t px-3 py-2 text-xs'>Ditampilkan {kafe.length} dari {total} kafe terdekat.</p>}
    </div>
  )
}
