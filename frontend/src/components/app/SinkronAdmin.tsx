import { useCallback, useEffect, useRef, useState } from 'react'
import { Download, FileSpreadsheet, Images, Loader2, RefreshCw, Upload } from 'lucide-react'
import {
  API_URL, ambilStatusSinkron, unduhBerkasAdmin, unggahCsvAdmin, unggahDataInduk, unggahFotoAdmin, type StatusSinkron
} from '@/lib/api'

const PER_KIRIM = 20

/**
 * Sinkronisasi data dengan backend yang sedang dipakai web ini: lihat isinya, unggah data induk / CSV / foto dari
 * perangkat, atau unduh salinannya. Untuk mengirim semua data laptop sekaligus, lebih cepat lewat `python sinkron.py`.
 */
export default function SinkronAdmin({ onBerubah }: { onBerubah: () => void }) {
  const [status, setStatus] = useState<StatusSinkron | null>(null)
  const [proses, setProses] = useState<string | null>(null)
  const [pesan, setPesan] = useState<{ teks: string; galat?: boolean } | null>(null)
  const inputData = useRef<HTMLInputElement>(null)
  const inputCsv = useRef<HTMLInputElement>(null)
  const inputFoto = useRef<HTMLInputElement>(null)

  const muat = useCallback(() => {
    ambilStatusSinkron()
      .then(setStatus)
      .catch(e => setPesan({ teks: e instanceof Error ? e.message : 'Gagal memuat status.', galat: true }))
  }, [])
  useEffect(muat, [muat])

  const jalan = async (nama: string, kerja: () => Promise<string>) => {
    setProses(nama)
    setPesan(null)
    try {
      setPesan({ teks: await kerja() })
      muat()
      onBerubah()
    } catch (e) {
      setPesan({ teks: e instanceof Error ? e.message : 'Gagal.', galat: true })
    } finally {
      setProses(null)
    }
  }

  const kirimFoto = (daftar: File[]) =>
    jalan('foto', async () => {
      const ada = new Set(status?.foto ?? [])
      const baru = daftar.filter(f => !ada.has(f.name))
      let tersimpan = 0
      const dilewati: string[] = []
      for (let i = 0; i < baru.length; i += PER_KIRIM) {
        setPesan({ teks: `Mengirim foto ${i + 1}–${Math.min(i + PER_KIRIM, baru.length)} dari ${baru.length}...` })
        const r = await unggahFotoAdmin(baru.slice(i, i + PER_KIRIM))
        tersimpan += r.tersimpan.length
        dilewati.push(...r.dilewati)
      }
      return (
        `${tersimpan} foto baru tersimpan` +
        (daftar.length > baru.length ? `, ${daftar.length - baru.length} sudah ada` : '') +
        (dilewati.length ? `, ${dilewati.length} dilewati (bukan gambar, terlalu besar, atau nama tidak aman)` : '') +
        '.'
      )
    })

  const tombol =
    'border-garis hover:border-tinta flex cursor-pointer items-center gap-1.5 rounded-full border bg-white px-3.5 py-1.5 text-[13px] disabled:cursor-not-allowed disabled:opacity-50'
  const d = status?.data

  return (
    <section className='border-garis mt-6 rounded-[24px] border bg-white p-5'>
      <div className='flex flex-wrap items-center justify-between gap-3'>
        <div>
          <h2 className='text-lg font-medium tracking-tight'>Sinkronisasi data</h2>
          <p className='text-abu text-xs'>
            Backend: <code>{API_URL}</code>
          </p>
        </div>
        <button type='button' onClick={muat} className={tombol} aria-label='Muat ulang status'>
          <RefreshCw className='size-3.5' /> Muat ulang
        </button>
      </div>

      <dl className='mt-4 grid gap-3 text-sm sm:grid-cols-4'>
        {[
          ['Data induk', d ? `${d.jumlah_kafe} kafe` : '–', d ? `${d.nama} · ${Math.round(d.ukuran / 1024)} KB · ${new Date(d.diubah * 1000).toLocaleString('id-ID')}` : 'belum ada'],
          ['Foto kafe', status ? String(status.foto.length) : '–', 'berkas di server'],
          ['Harga manual', status ? String(status.harga_manual) : '–', 'kafe'],
          ['Koreksi', status ? String(status.koreksi) : '–', 'kafe']
        ].map(([t, v, ket]) => (
          <div key={t} className='bg-panel/60 rounded-2xl px-4 py-3'>
            <dt className='text-abu text-xs'>{t}</dt>
            <dd className='text-xl font-medium'>{v}</dd>
            <dd className='text-abu truncate text-[11px]' title={ket}>
              {ket}
            </dd>
          </div>
        ))}
      </dl>

      <div className='mt-4 flex flex-wrap gap-2'>
        <input ref={inputData} type='file' accept='.xlsx' hidden onChange={e => {
          const f = e.target.files?.[0]
          e.target.value = ''
          if (f) jalan('data', async () => `Data induk diganti: ${(await unggahDataInduk(f)).jumlah_kafe} kafe.`)
        }} />
        <input ref={inputCsv} type='file' accept='.csv' hidden onChange={e => {
          const f = e.target.files?.[0]
          e.target.value = ''
          if (f) jalan('csv', async () => {
            const r = await unggahCsvAdmin(f)
            return `${r.nama} digabung (perubahan terbaru per kafe menang): ${r.jumlah} baris.`
          })
        }} />
        <input ref={inputFoto} type='file' accept='image/jpeg,image/png,image/webp' multiple hidden onChange={e => {
          const daftar = Array.from(e.target.files ?? [])
          e.target.value = ''
          if (daftar.length) kirimFoto(daftar)
        }} />
        <button type='button' disabled={!!proses} onClick={() => inputData.current?.click()} className={tombol}>
          {proses === 'data' ? <Loader2 className='size-3.5 animate-spin' /> : <FileSpreadsheet className='size-3.5' />} Unggah data induk (.xlsx)
        </button>
        <button type='button' disabled={!!proses} onClick={() => inputCsv.current?.click()} className={tombol}>
          {proses === 'csv' ? <Loader2 className='size-3.5 animate-spin' /> : <Upload className='size-3.5' />} Gabung CSV harga/koreksi
        </button>
        <button type='button' disabled={!!proses} onClick={() => inputFoto.current?.click()} className={tombol}>
          {proses === 'foto' ? <Loader2 className='size-3.5 animate-spin' /> : <Images className='size-3.5' />} Unggah foto kafe
        </button>
        {['kafe.xlsx', 'harga_manual.csv', 'koreksi.csv'].map(n => (
          <button key={n} type='button' disabled={!!proses} onClick={() => jalan('unduh', async () => (await unduhBerkasAdmin(n), `${n} diunduh.`))} className={tombol}>
            <Download className='size-3.5' /> {n}
          </button>
        ))}
      </div>
      {pesan && (
        <p role={pesan.galat ? 'alert' : 'status'} className={pesan.galat ? 'mt-3 text-sm text-red-700' : 'text-abu mt-3 text-sm'}>
          {pesan.teks}
        </p>
      )}
      <p className='text-abu mt-3 text-[11px]'>
        Mengirim semua data laptop sekaligus (data induk, CSV dua arah, foto yang belum ada) lebih cepat dari terminal:{' '}
        <code className='bg-panel rounded px-1'>cd backend; python sinkron.py --server {API_URL}</code>
      </p>
    </section>
  )
}
