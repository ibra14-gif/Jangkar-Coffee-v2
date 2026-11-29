import { useEffect, useRef, useState } from 'react'
import type { FeatureCollection, Point, Polygon } from 'geojson'
import maplibregl from 'maplibre-gl'
import 'maplibre-gl/dist/maplibre-gl.css'
import { koma, urlFoto, type Kafe, type TitikPeta } from '@/lib/api'
import { cn } from '@/lib/utils'

// Peta vektor gratis tanpa kunci API: https://openfreemap.org
const GAYA = 'https://tiles.openfreemap.org/styles/liberty'

/** Poligon lingkaran beradius `km` di sekitar satu titik. Hanya untuk digambar; penyaringan jarak tetap di Python. */
function lingkaran(lat: number, lng: number, km: number): FeatureCollection<Polygon> {
  const rad = Math.PI / 180
  const d = km / 6371
  const p1 = lat * rad
  const titik = Array.from({ length: 97 }, (_, i) => {
    const arah = (i / 96) * 2 * Math.PI
    const p2 = Math.asin(Math.sin(p1) * Math.cos(d) + Math.cos(p1) * Math.sin(d) * Math.cos(arah))
    const dl = Math.atan2(Math.sin(arah) * Math.sin(d) * Math.cos(p1), Math.cos(d) - Math.sin(p1) * Math.sin(p2))
    return [lng + dl / rad, p2 / rad]
  })
  return { type: 'FeatureCollection', features: [{ type: 'Feature', properties: {}, geometry: { type: 'Polygon', coordinates: [titik] } }] }
}

const titikLain = (peta: TitikPeta[]): FeatureCollection<Point> => ({
  type: 'FeatureCollection',
  features: peta.map(t => ({ type: 'Feature', properties: { nama: t.nama }, geometry: { type: 'Point', coordinates: [t.lng, t.lat] } }))
})

/** Peta rekomendasi: klik peta untuk memindahkan lokasimu, klik pin untuk memilih kafe. */
export default function PetaKafe({
  lat,
  lng,
  maksKm,
  peta,
  hasil,
  terpilih,
  onKlik,
  onPilih
}: {
  lat: number
  lng: number
  maksKm: number
  peta: TitikPeta[]
  hasil: Kafe[]
  terpilih: number
  onKlik: (lat: number, lng: number) => void
  onPilih: (i: number) => void
}) {
  const wadah = useRef<HTMLDivElement>(null)
  const petaRef = useRef<maplibregl.Map | null>(null)
  const pin = useRef<maplibregl.Marker[]>([])
  const saya = useRef<maplibregl.Marker | null>(null)
  const sudahPas = useRef(false)
  const aksi = useRef({ onKlik, onPilih })
  aksi.current = { onKlik, onPilih }

  // Lapisan (lingkaran, titik abu-abu) baru bisa diisi setelah gaya peta termuat; pin tidak perlu menunggu.
  const [siap, setSiap] = useState(false)
  const [galat, setGalat] = useState<string | null>(null)

  useEffect(() => {
    let m: maplibregl.Map
    try {
      m = new maplibregl.Map({
        container: wadah.current!,
        style: GAYA,
        center: [lng, lat],
        zoom: 12,
        scrollZoom: false,
        dragRotate: false,
        pitchWithRotate: false,
        touchPitch: false
      })
    } catch {
      setGalat('Peta tidak bisa ditampilkan di browser ini (WebGL tidak tersedia).')
      return
    }
    petaRef.current = m
    sudahPas.current = false
    m.touchZoomRotate.disableRotation()
    m.keyboard.disableRotation()
    m.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-right')
    m.on('click', e => aksi.current.onKlik(+e.lngLat.lat.toFixed(6), +e.lngLat.lng.toFixed(6)))

    const nama = new maplibregl.Popup({ closeButton: false, closeOnClick: false, offset: 8 })
    m.on('load', () => {
      m.addSource('radius', { type: 'geojson', data: titikLain([]) })
      m.addLayer({ id: 'radius', type: 'line', source: 'radius', paint: { 'line-color': '#171717', 'line-width': 1.5, 'line-dasharray': [3, 3], 'line-opacity': 0.7 } })
      m.addSource('lain', { type: 'geojson', data: titikLain([]) })
      m.addLayer({ id: 'lain', type: 'circle', source: 'lain', paint: { 'circle-radius': 4, 'circle-color': '#74716c', 'circle-opacity': 0.55 } })
      m.on('mouseenter', 'lain', e => {
        const f = e.features?.[0]
        if (f?.geometry.type !== 'Point') return
        m.getCanvas().style.cursor = 'pointer'
        nama.setLngLat(f.geometry.coordinates as [number, number]).setText(String(f.properties.nama)).addTo(m)
      })
      m.on('mouseleave', 'lain', () => {
        m.getCanvas().style.cursor = ''
        nama.remove()
      })
      setGalat(null)
      setSiap(true)
    })
    m.on('error', () => {
      if (!m.loaded() && !m.getSource('lain')) setGalat('Latar peta gagal dimuat. Periksa koneksi internet.')
    })

    return () => {
      m.remove()
      petaRef.current = null
      setSiap(false)
    }
    // Peta dibuat sekali; perubahan lokasi dan data ditangani efek di bawah.
  }, [])

  useEffect(() => {
    const m = petaRef.current
    if (!m || !siap) return
    ;(m.getSource('radius') as maplibregl.GeoJSONSource).setData(lingkaran(lat, lng, maksKm))
    ;(m.getSource('lain') as maplibregl.GeoJSONSource).setData(titikLain(peta))
  }, [siap, lat, lng, maksKm, peta])

  useEffect(() => {
    const m = petaRef.current
    if (!m) return
    const el = document.createElement('div')
    el.title = 'Lokasimu'
    el.className = 'size-[18px] rounded-full border-[3px] border-white bg-[#257de0] shadow-[0_0_0_8px_rgba(37,125,224,0.22)]'
    saya.current = new maplibregl.Marker({ element: el }).setLngLat([lng, lat]).addTo(m)
    return () => void saya.current?.remove()
  }, [lat, lng])

  useEffect(() => {
    const m = petaRef.current
    if (!m) return
    pin.current = hasil.map((k, i) => {
      const tombol = document.createElement('button')
      tombol.type = 'button'
      tombol.title = `#${k.peringkat} ${k.nama}`
      tombol.setAttribute('aria-label', `#${k.peringkat} ${k.nama}, skor ${koma(k.skor, 2)}`)
      tombol.className = 'block cursor-pointer'
      const bentuk = document.createElement('span')
      const angka = document.createElement('b')
      angka.textContent = String(k.peringkat)
      angka.className = 'rotate-45'
      bentuk.append(angka)
      tombol.append(bentuk)
      tombol.addEventListener('click', e => {
        e.stopPropagation() // klik pin memilih kafe, bukan memindahkan lokasi
        aksi.current.onPilih(i)
      })
      return new maplibregl.Marker({ element: tombol, anchor: 'bottom', offset: [0, -6] }).setLngLat([k.lng, k.lat]).addTo(m)
    })
    return () => pin.current.forEach(p => p.remove())
  }, [hasil])

  // Pin terpilih lebih besar, hitam, dan paling depan.
  useEffect(() => {
    pin.current.forEach((p, i) => {
      const aktif = i === terpilih
      const tombol = p.getElement()
      tombol.style.zIndex = String(aktif ? 200 : 100 - i)
      tombol.setAttribute('aria-pressed', String(aktif))
      tombol.firstElementChild!.className = cn(
        'grid -rotate-45 place-items-center rounded-full rounded-bl-none border-2 border-white shadow-[0_2px_6px_rgba(0,0,0,0.3)]',
        aktif ? 'bg-tinta size-9 text-[15px] text-white' : 'bg-aksen text-tinta size-7 text-xs'
      )
    })
    const m = petaRef.current
    const k = hasil[terpilih]
    if (m && k && sudahPas.current && !m.getBounds().contains([k.lng, k.lat])) m.easeTo({ center: [k.lng, k.lat] })
  }, [hasil, terpilih])

  // Tampilkan lokasimu beserta semua rekomendasi setiap kali lokasi atau daftar rekomendasinya berubah.
  const daftar = hasil.map(k => k.id).join()
  useEffect(() => {
    const m = petaRef.current
    if (!m) return
    const batas = new maplibregl.LngLatBounds([lng, lat], [lng, lat])
    hasil.forEach(k => batas.extend([k.lng, k.lat]))
    m.fitBounds(batas, { padding: { top: 110, bottom: 45, left: 45, right: 55 }, maxZoom: 15, duration: sudahPas.current ? 600 : 0 })
    sudahPas.current = true
  }, [lat, lng, daftar])

  const k = hasil[terpilih] ?? hasil[0]
  const foto = k ? urlFoto(k.foto) : null

  return (
    <div className='border-garis bg-panel relative h-[440px] w-full overflow-hidden rounded-[20px] border'>
      <div ref={wadah} className='size-full' />
      {k && (
        <div className='border-garis absolute top-3 left-3 flex max-w-[calc(100%-4.5rem)] items-center gap-2 rounded-2xl border bg-white/95 p-2.5 shadow-lg sm:gap-3 sm:pr-4'>
          {foto ? (
            <img src={foto} alt='' className='size-14 shrink-0 rounded-xl object-cover max-sm:hidden' />
          ) : (
            <span aria-hidden className='bg-aksen grid size-14 shrink-0 place-items-center rounded-xl text-2xl font-medium text-white max-sm:hidden'>
              {k.nama.trim().charAt(0).toUpperCase()}
            </span>
          )}
          <div className='min-w-0'>
            <p className='line-clamp-2 text-sm leading-snug font-semibold'>
              #{k.peringkat} {k.nama}
            </p>
            <p className='text-abu text-xs'>
              ★ {koma(k.rating)} · {k.harga}
            </p>
            <p className='text-abu text-xs'>{koma(k.jarak_km, 2)} km</p>
          </div>
          <b className='text-aksen shrink-0 text-lg font-semibold tabular-nums sm:text-xl'>{koma(k.skor, 2)}</b>
        </div>
      )}
      {galat && (
        <p role='alert' className='border-garis absolute inset-x-3 bottom-10 rounded-2xl border bg-white p-3 text-sm'>
          {galat}
        </p>
      )}
    </div>
  )
}
