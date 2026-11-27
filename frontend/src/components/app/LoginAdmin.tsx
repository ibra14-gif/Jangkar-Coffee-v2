import { useState } from 'react'
import { Loader2, LockKeyhole } from 'lucide-react'
import { loginAdmin } from '@/lib/api'

/** Form login admin. Password dikirim ke backend dan dicocokkan dengan hash di server; yang disimpan hanya token sesi. */
export default function LoginAdmin() {
  const [password, setPassword] = useState('')
  const [proses, setProses] = useState(false)
  const [galat, setGalat] = useState<string | null>(null)

  const masuk = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!password) return
    setProses(true)
    setGalat(null)
    try {
      await loginAdmin(password)
    } catch (err) {
      setGalat(err instanceof Error ? (err.message === 'Failed to fetch' ? 'Server tidak terjangkau.' : err.message) : 'Gagal login.')
      setProses(false)
    }
  }

  return (
    <form onSubmit={masuk} className='border-garis mx-auto mt-10 max-w-sm rounded-[24px] border bg-white p-6'>
      <LockKeyhole className='text-aksen size-7' strokeWidth={1.6} />
      <h2 className='mt-3 text-xl font-medium tracking-tight'>Masuk sebagai admin</h2>
      <p className='text-abu mt-1 text-sm'>Untuk mengoreksi data hasil scraping dan menyinkronkan data.</p>
      <label className='text-abu mt-5 block text-xs'>
        Password
        <input
          type='password'
          autoComplete='current-password'
          autoFocus
          value={password}
          onChange={e => setPassword(e.target.value)}
          className='border-garis focus:border-aksen focus:ring-aksen/20 text-tinta mt-1 w-full rounded-full border bg-white px-4 py-2 text-sm outline-none focus:ring-2'
        />
      </label>
      {galat && (
        <p role='alert' className='mt-2 text-sm text-red-700'>
          {galat}
        </p>
      )}
      <button
        type='submit'
        disabled={!password || proses}
        className='bg-tinta mt-4 flex w-full cursor-pointer items-center justify-center gap-2 rounded-full px-4 py-2.5 text-sm font-medium text-white disabled:cursor-default disabled:opacity-40'
      >
        {proses && <Loader2 className='size-4 animate-spin' />} Masuk
      </button>
      <p className='text-abu mt-3 text-center text-[11px]'>Sesi berlaku 8 jam dan berakhir saat tab ditutup.</p>
    </form>
  )
}
