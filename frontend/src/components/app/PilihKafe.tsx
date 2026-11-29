import { useMemo, useState } from 'react'
import { Search, X } from 'lucide-react'
import type { KafeDaftar } from '@/lib/api'
import { cn } from '@/lib/utils'

const TAMPIL = 60

/**
 * Mode 'Bandingkan pilihan saya': cari kafe di wilayah yang dipilih lalu centang yang ingin dibandingkan.
 * Sistem hanya mengurutkan kafe yang dicentang (dihitung di Python).
 */
export default function PilihKafe({
  kafe,
  pilihan,
  ubah
}: {
  kafe: KafeDaftar[]
  pilihan: string[]
  ubah: (ids: string[]) => void
}) {
  const [cari, setCari] = useState('')
  const terpilih = useMemo(() => new Set(pilihan), [pilihan])
  // Urutan daftar tidak berubah saat dicentang, supaya posisi gulir tetap dan kafe berikutnya langsung bisa dicentang.
  const daftar = useMemo(() => {
    const q = cari.trim().toLowerCase()
    return q ? kafe.filter(k => k.nama.toLowerCase().includes(q) || k.kecamatan.toLowerCase().includes(q)) : kafe
  }, [kafe, cari])
  const namaPilihan = useMemo(() => {
    const per = new Map(kafe.map(k => [k.id, k.nama]))
    return pilihan.filter(id => per.has(id)).map(id => ({ id, nama: per.get(id)! }))
  }, [kafe, pilihan])

  const alih = (id: string) => ubah(terpilih.has(id) ? pilihan.filter(x => x !== id) : [...pilihan, id])

  return (
    <div>
      <label className='border-garis focus-within:border-aksen flex items-center gap-2 rounded-full border bg-white px-3.5 py-2'>
        <Search className='text-abu size-4 shrink-0' />
        <input
          value={cari}
          onChange={e => setCari(e.target.value)}
          placeholder={`Cari di ${kafe.length} kafe`}
          aria-label='Cari nama kafe'
          className='w-full bg-transparent text-sm outline-none'
        />
      </label>
      <ul className='border-garis mt-2 max-h-72 overflow-y-auto rounded-[16px] border bg-white' aria-label='Daftar kafe'>
        {daftar.slice(0, TAMPIL).map(k => (
          <li key={k.id} className='border-garis border-b last:border-0'>
            <label className={cn('flex cursor-pointer items-start gap-2.5 px-3 py-2 text-sm hover:bg-panel/50', terpilih.has(k.id) && 'bg-aksen/10')}>
              <input type='checkbox' checked={terpilih.has(k.id)} onChange={() => alih(k.id)} className='accent-aksen mt-0.5 size-4 shrink-0' />
              <span className='min-w-0'>
                <span className='block truncate'>{k.nama}</span>
                <span className='text-abu block truncate text-xs'>
                  {k.kecamatan}
                  {!k.berharga && ' · harga belum ada'}
                </span>
              </span>
            </label>
          </li>
        ))}
        {daftar.length > TAMPIL && <li className='text-abu px-3 py-2 text-xs'>{daftar.length - TAMPIL} kafe lain: ketik nama untuk mencari.</li>}
        {!daftar.length && <li className='text-abu px-3 py-4 text-center text-xs'>Tidak ada kafe yang cocok.</li>}
      </ul>
      {/* Di bawah daftar: bila di atas, daftar terdorong turun tiap kali ada centang baru. */}
      {namaPilihan.length > 0 && (
        <div className='mt-3 flex flex-wrap gap-1.5'>
          {namaPilihan.map(k => (
            <button
              key={k.id}
              type='button'
              onClick={() => alih(k.id)}
              className='bg-tinta flex max-w-full cursor-pointer items-center gap-1 rounded-full py-1 pr-2 pl-3 text-xs text-white'
              title='Lepas dari pilihan'
            >
              <span className='truncate'>{k.nama}</span>
              <X className='size-3 shrink-0' />
            </button>
          ))}
          <button type='button' onClick={() => ubah([])} className='text-abu hover:text-tinta cursor-pointer px-1 text-xs underline'>
            Kosongkan
          </button>
        </div>
      )}
    </div>
  )
}
