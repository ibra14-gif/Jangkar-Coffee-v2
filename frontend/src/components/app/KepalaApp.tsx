import { useEffect, useState } from 'react'
import { ArrowLeft } from 'lucide-react'
import { ambilStatusScraper, tokenAdmin } from '@/lib/api'
import { cn } from '@/lib/utils'

/** Kepala halaman aplikasi: Rekomendasi (fuzzy), Scraping dan Admin (hanya bila backend lokal mengizinkan). */
export default function KepalaApp({ aktif }: { aktif: 'app' | 'scraping' | 'admin' }) {
  const [scraper, setScraper] = useState(aktif === 'scraping')
  const [admin, setAdmin] = useState(aktif === 'admin')
  useEffect(() => {
    const ac = new AbortController()
    ambilStatusScraper(ac.signal)
      .then(s => {
        setScraper(s.aktif)
        // Di server, menu Admin sengaja tidak ditampilkan (akses lewat alamat /admin); muncul setelah login.
        setAdmin(!!s.admin && (!s.login || !!tokenAdmin() || aktif === 'admin'))
      })
      .catch(() => {})
    return () => ac.abort()
  }, [])

  const menu = [
    { id: 'app', label: 'Rekomendasi', href: '#/app' },
    ...(scraper ? [{ id: 'scraping', label: 'Scraping', href: '#/scraping' }] : []),
    ...(admin ? [{ id: 'admin', label: 'Admin', href: '#/admin' }] : [])
  ]

  return (
    <header className='border-garis border-b'>
      <div className='mx-auto flex max-w-[1360px] items-center justify-between gap-4 px-5 py-4'>
        <a href='#/' className='text-tinta flex items-center gap-2.5 no-underline'>
          <img src='./favicon.svg' alt='' className='size-8' />
          <span className='text-[22px] font-medium tracking-[-0.04em]'>Jangkar Coffee</span>
        </a>
        <nav aria-label='Menu aplikasi' className='border-garis flex gap-1 rounded-full border bg-white p-1'>
          {menu.map(m => (
            <a
              key={m.id}
              href={m.href}
              aria-current={aktif === m.id ? 'page' : undefined}
              className={cn(
                'rounded-full px-4 py-1.5 text-sm no-underline transition-colors',
                aktif === m.id ? 'bg-tinta text-white' : 'text-abu hover:text-tinta'
              )}
            >
              {m.label}
            </a>
          ))}
        </nav>
        <a href='#/' className='text-abu hover:text-tinta hidden items-center gap-1.5 text-sm no-underline sm:flex'>
          <ArrowLeft className='size-4' /> Beranda
        </a>
      </div>
    </header>
  )
}
