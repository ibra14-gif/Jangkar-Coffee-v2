"""Membuka Google Maps lewat Chrome/Edge sungguhan (jendelanya terlihat) dan membaca daftar kafe.

Bila Google meminta verifikasi (CAPTCHA), selesaikan sendiri di jendela itu; skrip menunggu maksimal 2 menit.
Hanya jalan di laptop sendiri: butuh Chrome dengan profil yang sudah login Google (`python -m scraper login`).
"""
import io
import re
import time
from datetime import datetime
from urllib.parse import unquote

from playwright.sync_api import Error as GalatPlaywright
from playwright.sync_api import sync_playwright

from . import gemini
from .pengaturan import FOTO_UKURAN, PROFIL
from .parse import (
    KATA_KUNCI, buat_kueri, cocok_wilayah, jarak_km, kunci_tempat, parse_harga, parse_jam, parse_koordinat,
    parse_makan_di_tempat, parse_rating, parse_wilayah, teks_harga, url_cari,
)

BATAS_AMAN = 400  # batas per kata kunci supaya daftar tak berujung tidak menggantung
_LAMBAT_MS = 30_000

# Semua isian dibaca sekaligus: membuka jadwal jam atau tab Menu mengganti isi panel (nama dan rating hilang dari DOM).
JS_BACA = r"""() => {
  const txt = (e) => e?.innerText?.replace(/\s+/g, " ").trim() ?? "";
  const after = (s) => (s ?? "").replace(/^[^:]*:\s*/, "").trim();
  const attr = (sel) => document.querySelector(sel)?.getAttribute("aria-label");
  const panel = txt(document.querySelector('div[role="main"]'));
  return {
    nama: txt(document.querySelector("h1")),
    fotoUrl: [...document.querySelectorAll('div[role="main"] img')].map((i) => i.src)
      .find((s) => /googleusercontent\.com\/(p|gps-cs-s|gps-proxy)\//.test(s)) ?? "",
    kategori: txt(document.querySelector("button.DkEaL")),
    ratingTeks: txt(document.querySelector("div.F7nice")),
    alamat: after(attr('button[data-item-id="address"]')),
    telepon: after(attr('button[data-item-id^="phone"]')),
    website: document.querySelector('a[data-item-id="authority"]')?.href ?? "",
    jamBaris: [...document.querySelectorAll("tr.y0skZc")].map((tr) => ({
      hari: tr.querySelector("td.ylH6lf")?.innerText.trim(),
      items: [...tr.querySelectorAll("li.G8aQO")].map((li) => li.innerText.trim()),
    })),
    atas: panel.split(/Ringkasan ulasan/)[0],
    header: panel.split(/\bRute\b/)[0],
    layanan: [...document.querySelectorAll('div[role="group"][aria-label]')].map((e) => e.getAttribute("aria-label"))
      .filter((l) => /makan di tempat|bawa pulang|pengiriman|pesan antar|dine-?in|take ?away|delivery/i.test(l)),
  };
}"""
JS_JAM = r"""() => [...document.querySelectorAll("tr.y0skZc")].map((tr) => ({
  hari: tr.querySelector("td.ylH6lf")?.innerText.trim(),
  items: [...tr.querySelectorAll("li.G8aQO")].map((li) => li.innerText.trim()),
}))"""


def _lapor_kosong(_teks):
    pass


def buka_browser(pw):
    galat = None
    for channel in ("chrome", "msedge"):
        try:
            ctx = pw.chromium.launch_persistent_context(
                str(PROFIL), channel=channel, headless=False, locale="id-ID", viewport={"width": 1280, "height": 900},
            )
            ctx.set_default_navigation_timeout(_LAMBAT_MS)
            return ctx
        except GalatPlaywright as e:
            galat = e
    raise RuntimeError(
        f"Chrome/Edge tidak bisa dibuka. Pastikan tidak ada Chrome lain yang memakai profil {PROFIL}. ({galat})"
    )


def lewati_tantangan(page, lapor):
    if "consent.google" in page.url:
        try:
            page.get_by_role("button", name="Tolak semua").first.click(timeout=5000)
        except GalatPlaywright:
            pass
    if "/sorry/" in page.url:
        lapor("Google meminta verifikasi. Selesaikan di jendela browser (maks. 2 menit)...")
        page.wait_for_url(lambda u: "/sorry/" not in u, timeout=120_000)


def kumpulkan_tautan(page, maks, lapor, label):
    feed = page.locator('div[role="feed"]')
    try:
        feed.wait_for(timeout=20_000)
    except GalatPlaywright:
        pass
    if not feed.count():
        return [page.url] if "/maps/place/" in page.url else []
    batas = maks or BATAS_AMAN
    macet, sebelum = 0, 0
    while macet < 5:
        tautan = page.eval_on_selector_all("a.hfpxzc", "els => els.map(a => a.href)")
        lapor(f'"{label}": mengumpulkan daftar ({len(tautan)})')
        if len(tautan) >= batas:
            break
        macet = macet + 1 if len(tautan) == sebelum else 0
        sebelum = len(tautan)
        if page.get_by_text("telah mencapai akhir daftar").count() or page.get_by_text("reached the end of the list").count():
            break
        feed.evaluate("el => el.scrollBy(0, el.scrollHeight)")
        time.sleep(1.2)
    semua = page.eval_on_selector_all("a.hfpxzc", "els => els.map(a => a.href)")
    return list(dict.fromkeys(semua))[:batas]


def _unduh(context, url):
    try:
        res = context.request.get(url, timeout=15_000)
        if res.ok:
            isi = res.body()
            return isi if len(isi) > 1000 else None
    except GalatPlaywright:
        pass
    return None


def _ubah_ukuran(url, akhiran):
    """Bagian '=w408-h306-k-no' di ujung URL googleusercontent menentukan ukuran gambar."""
    return re.sub(r"=[wsh]\d[^/]*$", akhiran, url) if re.search(r"=[wsh]\d[^/]*$", url) else url + akhiran


MAKS_FOTO_MENU = 12  # tab Menu Maps biasanya memuat ~12 foto; halaman harga kopi sering bukan di 4 foto pertama


def _kompres(isi: bytes) -> bytes:
    """Perkecil foto menu (sisi terpanjang 1600 px, JPEG 82) supaya ±200 KB, bukan 2–3 MB. Tetap terbaca OCR/admin."""
    try:
        from PIL import Image

        gambar = Image.open(io.BytesIO(isi)).convert("RGB")
        gambar.thumbnail((1600, 1600))
        keluar = io.BytesIO()
        gambar.save(keluar, "JPEG", quality=82, optimize=True)
        return keluar.getvalue()
    except Exception:  # Pillow tidak ada / format aneh: simpan apa adanya
        return isi


def ambil_foto_menu(page, maks=MAKS_FOTO_MENU) -> list[bytes]:
    """Buka tab Menu dan unduh semua fotonya (maks. `maks`). Dipanggil setelah semua isian lain dibaca.

    Strip foto di tab Menu hanya memuat 4 gambar. Penampil foto (klik 'Foto ke-1') menampilkan semuanya, dan alamat
    halamannya memuat URL foto yang sedang tampil (`!6s<url>`), jadi foto dikumpulkan dengan menekan panah kanan.
    """
    # Deretan tab (Ringkasan/Menu/Ulasan/Tentang) sering muncul belakangan dari judul; tunggu dulu agar kafe yang
    # punya menu tidak terlewat ketika jaringan lambat.
    try:
        page.wait_for_selector('button[role="tab"]', timeout=8000)
        time.sleep(0.8)
    except GalatPlaywright:
        pass
    tab = page.locator('button[role="tab"]', has_text=re.compile(r"^Menu$")).first
    if not tab.count():
        return []
    try:
        tab.click(timeout=3000)
    except GalatPlaywright:
        return []
    time.sleep(2.5)
    urls = []
    pertama = page.locator('div[role="main"] button[aria-label^="Foto ke-1 "]').first
    if pertama.count():
        m = re.search(r"(\d+)\s*$", pertama.get_attribute("aria-label") or "")
        total = min(int(m.group(1)) if m else maks, maks)
        try:
            pertama.click(timeout=3000)
            time.sleep(2.0)
            for _ in range(total + 3):
                m = re.search(r"!6s(https[^!?]+)", page.url)
                if m:
                    u = unquote(m.group(1))
                    if u.split("=")[0] not in {x.split("=")[0] for x in urls}:
                        urls.append(u)
                if len(urls) >= total:
                    break
                page.keyboard.press("ArrowRight")
                time.sleep(1.0)
        except GalatPlaywright:
            pass
    if not urls:  # cara lama: gambar yang terlihat di tab Menu
        srcs = page.eval_on_selector_all(
            'div[role="main"] img',
            r"els => els.map(x => x.src).filter(u => /googleusercontent\.com\/(grass-cs|gps-cs-s|p)\//.test(u))",
        )
        urls = list({s.split("=")[0]: s for s in srcs if not re.search(r"=w1\d\d-h1\d\d", s)}.values())
    fotos = []
    for src in urls[:maks]:
        isi = _unduh(page.context, _ubah_ukuran(src, "=w1600"))
        if isi:
            fotos.append(_kompres(isi))
    return fotos


def pembaca_harga(nama):
    """'ocr' (lokal, tanpa kuota), 'gemini' (butuh kunci + kuota), atau None. Modul dengan antre(fotos) -> Future."""
    if nama == "gemini":
        return gemini if gemini.ada_kunci() else None
    if nama == "ocr":
        from . import ocr

        return ocr if ocr.tersedia() else None
    return None


def baca_tempat(page, url) -> dict:
    page.goto(url, wait_until="domcontentloaded")
    page.wait_for_selector("h1", timeout=15_000)
    time.sleep(0.9)
    m = page.evaluate(JS_BACA)
    if not m["jamBaris"]:
        # Jadwal per hari tersembunyi sampai tombol "Lihat jam lainnya" diklik.
        tombol = page.locator('button[aria-label*="jam lainnya"]').first
        if tombol.count():
            try:
                tombol.click(timeout=3000)
                page.wait_for_selector("tr.y0skZc", timeout=3000)
            except GalatPlaywright:
                pass
            m["jamBaris"] = page.evaluate(JS_JAM)

    rating, ulasan = parse_rating(m["ratingTeks"])
    lat, lng = parse_koordinat(page.url)
    per_hari, buka24, jam_teks = parse_jam(m["jamBaris"], m["atas"])
    hmin, hmax = parse_harga(m["header"])
    foto = _unduh(page.context, _ubah_ukuran(m["fotoUrl"], f"=w{FOTO_UKURAN[0]}-h{FOTO_UKURAN[1]}-c-k-no")) if m["fotoUrl"] else None
    return {
        "nama_maps": m["nama"], "kategori": m["kategori"], "alamat": m["alamat"], "telepon": m["telepon"],
        "website": m["website"], "rating": rating, "jumlah_ulasan": ulasan, "lat": lat, "lng": lng,
        "harga_min": hmin, "harga_max": hmax, "harga_teks": teks_harga(m["header"]),
        "bisa_di_tempat": parse_makan_di_tempat(m["layanan"]), "layanan": "; ".join(m["layanan"]),
        "buka_24_jam": buka24, "jam_teks": jam_teks, "_jam": per_hari, "_foto": foto,
    }


def terapkan_harga(item: dict, fotos: list[bytes], hasil):
    """Isi kolom harga dari hasil pembaca (OCR/Gemini) dan sisakan hanya foto menu kopi.

    `_harga_dicoba` = sudah terbaca (ada harga atau memang tidak ada). Foto menu yang disimpan (`_menu_foto`) dipangkas
    menjadi halaman yang memuat Americano/Latte saja; halaman makanan dan minuman lain dibuang. Bila pembaca gagal
    (kuota habis), semua foto tetap disimpan supaya bisa dibaca ulang nanti.
    """
    if hasil is gemini.GAGAL:
        return
    item["_harga_dicoba"] = True
    hasil = hasil or {}
    kopi = list(hasil.get("foto_kopi") or [])
    for nama in ("americano", "latte"):  # Gemini tidak memberi foto_kopi: pakai foto tempat harganya terbaca
        ke = (hasil.get(nama) or {}).get("foto_ke")
        if ke and ke not in kopi:
            kopi.append(ke)
    kopi = sorted(k for k in kopi if 1 <= k <= len(fotos))
    item["_menu_foto"] = [fotos[k - 1] for k in kopi]
    if not hasil.get("americano") and not hasil.get("latte"):
        return
    item["termasuk_pajak"] = hasil["pajak"]
    item["model_harga"] = hasil["model"]
    for nama in ("americano", "latte"):
        h = hasil[nama]
        if not h:
            continue
        item[f"harga_{nama}"] = h["harga"]
        item[f"varian_{nama}"] = h["varian"]
        item[f"_sumber_{nama}"] = kopi.index(h["foto_ke"]) + 1 if h.get("foto_ke") in kopi else None


def _selesaikan_harga(antrean, lapor):
    if antrean:
        lapor(f"Menunggu pembaca harga menyelesaikan foto menu ({len(antrean)} kafe)...")
    for item, fotos, tugas in antrean:
        try:
            terapkan_harga(item, fotos, tugas.result())
        except Exception as e:  # satu kafe gagal dibaca tidak menghentikan yang lain
            print(f"Gagal membaca harga {item['nama_maps']}: {str(e).splitlines()[0]}")


def cari(desa="", kecamatan="", kabupaten="", lokasi=None, radius_km=None, maks=None, saring=True, ambil_menu=True,
         baca_harga="ocr", lapor=_lapor_kosong, saat_baris=None, simpan_sementara=None) -> dict:
    """Cari kafe dengan semua KATA_KUNCI di wilayah/lokasi itu dan gabungkan hasilnya tanpa duplikat.

    `saring` membuang tempat yang alamatnya jelas di luar kecamatan/kabupaten. `lokasi` (lat, lng) + `radius_km`
    menyimpan hanya tempat dalam radius itu. `desa` hanya memusatkan pencarian (alamat Maps tidak selalu memuat desa).
    `ambil_menu` mengunduh semua foto tab Menu tiap kafe (item['_menu_foto']). `baca_harga` = 'ocr' | 'gemini' | None:
    pembaca harga Americano/Latte dari foto itu.
    """
    pembaca = pembaca_harga(baca_harga)
    tanggal = datetime.now().strftime("%Y-%m-%d %H:%M")
    wilayah_dicari = ", ".join(x.strip() for x in (desa, kecamatan, kabupaten) if x and x.strip())
    rows, per_kunci, luar_jarak, antrean = [], {}, set(), []
    dibuang = 0

    def jarak(lat, lng):
        return jarak_km(lokasi[0], lokasi[1], lat, lng) if lokasi and lat is not None and lng is not None else None

    with sync_playwright() as pw:
        ctx = buka_browser(pw)
        try:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            # Tanpa login Google, Maps hanya memberi "tampilan terbatas": harga dan opsi makan di tempat tidak muncul.
            login = any(c["name"] in ("SID", "__Secure-1PSID", "SAPISID") for c in ctx.cookies("https://www.google.com"))
            if baca_harga and not pembaca:
                lapor("Pembaca harga tidak tersedia (OCR: pasang requirements-scraper.txt; Gemini: isi GEMINI_API_KEY)."
                      " Harga dilewati; foto menu tetap diambil.")
            if not login:
                lapor("Belum login Google: harga dan makan di tempat kemungkinan kosong (jalankan: python -m scraper login).")

            for k, kata in enumerate(KATA_KUNCI, start=1):
                lapor(f'Kata kunci {k}/{len(KATA_KUNCI)}: "{kata}"')
                page.goto(url_cari(buat_kueri(kata, kecamatan, kabupaten, desa), lokasi, radius_km), wait_until="domcontentloaded")
                lewati_tantangan(page, lapor)
                tautan = kumpulkan_tautan(page, maks, lapor, kata)

                for i, link in enumerate(tautan, start=1):
                    kunci = kunci_tempat(link)
                    if kunci in luar_jarak:
                        continue
                    if lokasi and radius_km:
                        d = jarak(*parse_koordinat(link))  # tautan di daftar sudah memuat koordinat tempat
                        if d is not None and d > radius_km:
                            luar_jarak.add(kunci)
                            dibuang += 1
                            continue
                    if kunci in per_kunci:
                        via = per_kunci[kunci]["_via"]
                        if kata not in via:
                            via.append(kata)
                        continue
                    lapor(f'"{kata}": membaca tempat {i}/{len(tautan)} (diterima {len(rows)}, dibuang {dibuang})')
                    for percobaan in range(2):
                        try:
                            item = baca_tempat(page, link)
                            lewati_tantangan(page, lapor)
                        except Exception as e:
                            if percobaan == 1:
                                print(f"Lewati {link[:90]}...: {str(e).splitlines()[0]}")
                            continue
                        if not item["nama_maps"]:
                            break
                        kec, kab = parse_wilayah(item["alamat"])
                        d = jarak(item["lat"], item["lng"])
                        item.update({
                            "kecamatan": kec, "kabupaten": kab,
                            "sesuai_wilayah": cocok_wilayah(kec, kab, kecamatan, kabupaten),
                            "jarak_km": round(d, 2) if d is not None else None,
                            "wilayah_dicari": wilayah_dicari, "tanggal_ambil": tanggal, "link_maps": link, "_via": [kata],
                        })
                        per_kunci[kunci] = item  # dicatat walau dibuang, supaya tidak dibaca ulang kata kunci berikutnya
                        if (saring and item["sesuai_wilayah"] == "Tidak") or (d is not None and radius_km and d > radius_km):
                            dibuang += 1
                            break
                        kuota_ok = pembaca is not gemini or not gemini.status_kuota()["habis"]
                        if ambil_menu or (pembaca and kuota_ok):
                            lapor(f'"{kata}": mengambil foto menu {item["nama_maps"]}')
                            fotos = ambil_foto_menu(page)
                            item["_menu_foto"] = fotos
                            if pembaca and kuota_ok:
                                if fotos:
                                    antrean.append((item, fotos, pembaca.antre(fotos)))
                                else:
                                    item["_harga_dicoba"] = True  # tidak ada foto menu: tidak ada yang bisa dibaca
                        rows.append(item)
                        if saat_baris:
                            saat_baris(item, rows)
                        break
        finally:
            ctx.close()

    # Chrome sudah selesai. Simpan dulu tanpa harga menu, supaya hasil tidak hilang bila antrean pembaca lama atau terputus;
    # kafe yang harganya belum terbaca bisa dilanjutkan dengan `isi-harga`.
    if simpan_sementara and antrean:
        simpan_sementara(rows)
    _selesaikan_harga(antrean, lapor)
    kuota_habis = gemini.status_kuota()["habis"]
    if kuota_habis:
        lapor("Kuota Gemini habis: kafe yang belum terbaca dibiarkan kosong. Lanjutkan besok dengan: python -m scraper isi-harga <nama>")
    return {"rows": rows, "dibuang": dibuang, "login": login, "kuota_habis": kuota_habis,
            "tanggal": tanggal, "wilayah_dicari": wilayah_dicari}


_KOPI = re.compile(r"kopi|coffee|cofee|caf[eé]|kafe|espresso|roaster|barista", re.I)
_BUKAN_KOPI = re.compile(r"angkringan|warung|warmindo|resto|rumah makan|bakso|mie|soto|penyetan|wedang", re.I)


def prioritas_menu(r) -> int:
    """Urutan pembacaan menu: kedai kopi dulu (paling mungkin punya foto menu berharga), angkringan/resto terakhir."""
    teks = f"{r.get('nama_maps') or ''} {r.get('kategori') or ''}"
    if _BUKAN_KOPI.search(teks) and not _KOPI.search(str(r.get("kategori") or "")):
        return 2
    return 0 if _KOPI.search(teks) else 1


def isi_harga_kosong(items: list[dict], maks=None, lapor=_lapor_kosong, baca_harga="ocr", foto_tersimpan=None) -> dict:
    """Baca harga kafe yang belum pernah terbaca dari foto menunya. Mengubah `items` di tempat.

    `foto_tersimpan(item)` -> foto menu yang sudah ada di disk; bila ada, Google Maps tidak dibuka lagi. Foto yang baru
    diunduh disimpan di item['_menu_foto'] supaya pemanggil bisa menyimpannya.
    """
    pembaca = pembaca_harga(baca_harga)
    if not pembaca:
        raise RuntimeError("Pembaca harga tidak tersedia. OCR: pip install -r requirements-scraper.txt;"
                           " Gemini: isi GEMINI_API_KEY di backend/scraper/.env.")

    def belum(r):
        return not r.get("_harga_dicoba") and not r.get("harga_americano") and not r.get("harga_latte")

    target = sorted((r for r in items if belum(r) and r.get("link_maps")), key=prioritas_menu)
    dibuka = target[:maks] if maks else target
    antrean, perlu_maps, kosong_beruntun, gangguan = [], [], [], False
    for r in dibuka:
        fotos = foto_tersimpan(r) if foto_tersimpan else []
        if fotos:
            antrean.append((r, fotos, pembaca.antre(fotos)))
        else:
            perlu_maps.append(r)
    if perlu_maps:
        with sync_playwright() as pw:
            ctx = buka_browser(pw)
            try:
                page = ctx.pages[0] if ctx.pages else ctx.new_page()
                for i, r in enumerate(perlu_maps, start=1):
                    if pembaca is gemini and gemini.status_kuota()["habis"]:
                        break
                    lapor(f"Mengambil foto menu {i}/{len(perlu_maps)}: {r['nama_maps']}")
                    try:
                        page.goto(r["link_maps"], wait_until="domcontentloaded")
                        page.wait_for_selector("h1", timeout=15_000)
                        time.sleep(0.9)
                        lewati_tantangan(page, lapor)
                        fotos = ambil_foto_menu(page)
                    except Exception as e:
                        print(f"Lewati {r['nama_maps']}: {str(e).splitlines()[0]}")
                        continue
                    if fotos:
                        kosong_beruntun.clear()
                        r["_menu_foto"] = fotos
                        antrean.append((r, fotos, pembaca.antre(fotos)))
                        continue
                    if not page.locator('button[role="tab"]').count():
                        # Halaman tidak termuat utuh (tanpa deretan tab Ringkasan/Ulasan): jangan tandai "sudah
                        # dicoba", supaya diulang nanti. Bila beruntun, Maps/jaringan sedang bermasalah: berhenti.
                        kosong_beruntun.append(r)
                        if len(kosong_beruntun) >= 5:
                            lapor("5 kafe berturut-turut halamannya tidak termuat; Google Maps mungkin bermasalah. Berhenti dulu.")
                            gangguan = True
                            break
                        continue
                    kosong_beruntun.clear()
                    r["_menu_foto"] = fotos
                    r["_harga_dicoba"] = True  # halaman lengkap tetapi memang tanpa tab Menu
            finally:
                ctx.close()
    _selesaikan_harga(antrean, lapor)
    return {
        "target": len(target), "dibuka": len(dibuka),
        "terisi": sum(1 for r in dibuka if r.get("harga_americano") or r.get("harga_latte")),
        "tersisa": sum(1 for r in items if belum(r)), "kuota_habis": gemini.status_kuota()["habis"], "gangguan": gangguan,
    }


def foto_menu_kafe(link: str, lapor=_lapor_kosong) -> list[bytes]:
    """Buka satu kafe di Google Maps dan unduh semua foto tab Menu-nya, tanpa Gemini. Dipakai menu Admin."""
    with sync_playwright() as pw:
        ctx = buka_browser(pw)
        try:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            page.goto(link, wait_until="domcontentloaded")
            lewati_tantangan(page, lapor)
            page.wait_for_selector("h1", timeout=20_000)
            time.sleep(0.9)
            return ambil_foto_menu(page)
        finally:
            ctx.close()


def foto_utama_kafe(links: list[str], lapor=_lapor_kosong) -> dict:
    """Ambil foto utama (500x700) untuk banyak kafe sekaligus: {link: bytes}. Satu jendela Chrome untuk semuanya."""
    hasil = {}
    if not links:
        return hasil
    with sync_playwright() as pw:
        ctx = buka_browser(pw)
        try:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            for i, link in enumerate(links, start=1):
                lapor(f"Mengambil foto kafe {i}/{len(links)}")
                try:
                    page.goto(link, wait_until="domcontentloaded")
                    lewati_tantangan(page, lapor)
                    page.wait_for_selector("h1", timeout=15_000)
                    time.sleep(1.2)
                    url = page.evaluate(JS_BACA)["fotoUrl"]
                    if url:
                        isi = _unduh(ctx, _ubah_ukuran(url, f"=w{FOTO_UKURAN[0]}-h{FOTO_UKURAN[1]}-c-k-no"))
                        if isi:
                            hasil[link] = isi
                except Exception as e:  # satu kafe gagal tidak menghentikan yang lain
                    print(f"Lewati foto {link[:80]}: {str(e).splitlines()[0]}")
        finally:
            ctx.close()
    return hasil
