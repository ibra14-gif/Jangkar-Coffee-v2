import { lazy, Suspense, useEffect, useState } from 'react'
import CoreHero from '@/components/ui/syntra-hero'

// Halaman aplikasi (peta, carousel) dimuat saat dibutuhkan supaya beranda tetap ringan.
const AplikasiPage = lazy(() => import('@/pages/AplikasiPage'))
const ScrapingPage = lazy(() => import('@/pages/ScrapingPage'))
const AdminPage = lazy(() => import('@/pages/AdminPage'))

// Halaman dipisah lewat hash supaya jalan di GitHub Pages tanpa pengaturan server:
//   #/          beranda
//   #/app       menu Rekomendasi (fuzzy Tsukamoto, memanggil API Python); #/app?kab=... memilih kabupaten
//   #/scraping  menu Scraping (hanya bila backend lokal dijalankan dengan SCRAPER_AKTIF=1)
//   #/admin     menu Admin: isi harga Americano/Latte manual dari foto menu (lokal; juga terbuka lewat alamat /admin)
type Halaman = 'beranda' | 'app' | 'scraping' | 'admin'
const halamanSekarang = (): Halaman => {
  const h = window.location.hash
  if (h.startsWith('#/admin') || (!h && /\/admin\/?$/.test(window.location.pathname))) return 'admin'
  if (h.startsWith('#/scraping')) return 'scraping'
  if (h.startsWith('#/app')) return 'app'
  return 'beranda'
}

export default function Demo() {
  const [halaman, setHalaman] = useState(halamanSekarang)
  const [hash, setHash] = useState(window.location.hash)
  useEffect(() => {
    const ubah = () => {
      const baru = halamanSekarang()
      setHalaman(lama => {
        if (lama !== baru) window.scrollTo(0, 0)
        return baru
      })
      setHash(window.location.hash)
    }
    window.addEventListener('hashchange', ubah)
    return () => window.removeEventListener('hashchange', ubah)
  }, [])

  if (halaman === 'beranda') return <CoreHero onStart={() => (window.location.hash = '#/app')} />
  return (
    <Suspense fallback={<div className='min-h-screen bg-[#f8f7f3]' />}>
      {/* key: #/app?kab=... dari menu Scraping membuka halaman baru dengan kabupaten itu terpilih */}
      {halaman === 'admin' ? <AdminPage /> : halaman === 'scraping' ? <ScrapingPage /> : <AplikasiPage key={hash} />}
    </Suspense>
  )
}
