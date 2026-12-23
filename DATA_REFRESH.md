# Kebijakan pembaruan data — Indonesia Coal Terminal

## Status implementasi (23 Desember 2026)

Tahap pertama memasang pemeriksaan integritas otomatis. GitHub Actions menjalankannya setiap hari pukul 00.30 WIB dan dapat dijalankan manual dari tab **Actions**. Pemeriksaan ini **tidak mengubah JSON dan tidak mengklaim data menjadi lebih baru**.

Pembaruan otomatis per modul belum diaktifkan karena setiap sumber memiliki metode akses, periode rilis, dan metadata yang berbeda. Mengganti angka hanya karena workflow berjalan akan menghasilkan tanggal pembaruan palsu.

## Audit sumber dan langkah integrasi

| Modul | Sumber rujukan saat ini | Frekuensi sumber | Status otomatisasi |
|---|---|---|---|
| HBA | Pengumuman Kementerian ESDM | Umumnya dua periode per bulan | Manual sampai tersedia feed/API resmi yang dapat diakses stabil |
| Produksi, ekspor, domestik, cadangan | HEESI/ESDM; BPS untuk statistik kepabeanan | Bulanan/tahunan sesuai seri | ESDM tetap manual; seri BPS berat bersih dan nilai ekspor batubara otomatis dari tabel 2324/2323 |
| Harga batubara Australia | World Bank Commodity Markets / Pink Sheet, Monthly Prices workbook | Bulanan | **Otomatis**: cek tanggal 5-7 setiap bulan; update hanya jika seri bulanan berubah |
| Emiten | Laporan keuangan, paparan publik, keterbukaan informasi BEI | Kuartalan/ketika ada keterbukaan | Manual; tidak mengambil angka dari media sebagai pengganti laporan primer |
| Katalis | Sumber resmi dan berita yang ditautkan per item | Harian/ketika ada publikasi | Kurasi manual; tidak membuat berita atau sentimen otomatis |
| Cuaca kecamatan | BMKG Data Terbuka | Prakiraan 3 hari, diperbarui 2 kali sehari | **Otomatis**: 202 dari 206 desa/kelurahan pada 15 kecamatan; empat kode belum tersedia di endpoint BMKG dan tidak diestimasi |
| Pasang surut Mahakam/Barito | Halaman BMKG Maritim/Stasiun Meteorologi yang dicantumkan | Mengikuti produk BMKG | Manual sampai tersedia endpoint data terbuka yang sesuai |

## Aturan keselamatan data

1. Jangan mengubah angka atau tanggal sumber jika pengambilan gagal.
2. Simpan tanggal referensi sumber terpisah dari waktu workflow mengambil data.
3. Jangan mencampur statistik ekspor BPS berbasis dokumen kepabeanan dengan statistik produksi/ekspor ESDM tanpa menjelaskan perbedaan cakupan.
4. Simpan URL, nama sumber, periode referensi, satuan, dan waktu pengambilan untuk setiap seri yang diotomatisasi.
5. Validasi struktur, nilai numerik, rentang tanggal, dan kelengkapan sebelum mengganti file yang sedang dipakai dashboard.
6. Jika data baru tidak lolos validasi, pertahankan data terakhir yang valid dan laporkan kegagalan pada GitHub Actions.

## Referensi teknis awal

- BMKG Data Prakiraan Cuaca: https://www.bmkg.go.id/data/prakiraan-cuaca
- BMKG Ketentuan Penggunaan: https://www.bmkg.go.id/ketentuan-penggunaan
- BPS WebAPI: https://webapi.bps.go.id/developer/
- BPS Ekspor-Impor: https://www.bps.go.id/id/exim
- Kemendag Satu Data Perdagangan: https://satudata.kemendag.go.id/data-informasi/perdagangan-luar-negeri/ekspor-non-migas-komoditi
- World Bank Commodity Markets: https://www.worldbank.org/en/research/commodity-markets

## Implementasi BMKG (23 Desember 2026)\n\n- Uji endpoint resmi berhasil untuk 15/15 sampel, masing-masing mengembalikan 18 titik prakiraan. Uji cakupan penuh menemukan 202 kode berhasil dan empat kode Satui mengembalikan HTTP 404; satu ejaan desa disesuaikan dengan label yang dikembalikan BMKG.\n- `data/cuaca-locations.json` memetakan 206 desa/kelurahan pada 15 kecamatan memakai kode ADM4 dari dataset wilayah Kemendagri yang dirujuk ke Kepmendagri 2025. Empat kode yang tidak dilayani endpoint BMKG ditandai tidak didukung dan dikeluarkan dari agregasi.\n- `scripts/update_bmkg_weather.py` mengambil prakiraan dari 202 desa yang didukung, memeriksa nama desa/kecamatan, tanggal, suhu, dan `analysis_date`, lalu merangkum kondisi cuaca dengan risiko tertinggi serta rentang suhu per kecamatan. Empat desa yang tidak tersedia tidak diisi dengan estimasi.\n- `.github/workflows/update-bmkg-weather.yml` dijadwalkan dua kali sehari pukul 02.30 dan 14.30 WIB. Data hanya ditulis setelah seluruh 202 permintaan yang didukung lolos; jika satu lokasi gagal atau siklus data berbeda lebih dari enam jam, file lama dipertahankan. Dashboard menampilkan cakupan 202/206.\n- Setiap pembaruan yang benar-benar berubah akan memicu commit dan deployment Pages.\n\n## Implementasi harga batubara Australia (23 Desember 2026)\n\n- `scripts/update_worldbank_coal.py` membaca tautan workbook Monthly Prices dari halaman resmi World Bank, lalu mengambil kolom `Coal, Australian`.\n- Seri bulanan mulai dari periode bulanan yang sudah ada pada dashboard; data tahunan dan kuartalan yang sudah ada dipertahankan.\n- Workflow dijadwalkan pukul 09.00 WIB pada tanggal 5, 6, dan 7 setiap bulan. Jika World Bank belum menerbitkan bulan baru, data lama tidak ditimpa.\n- Nilai November 2026 pada Pink Sheet Desember 2026 adalah US$146,4/mt.\n\n## Implementasi BPS WebAPI (23 Desember 2026)

- Secret GitHub Actions yang digunakan bernama `INDONESIA_COAL_TERMINAL`. API key tidak disimpan di source code, JSON publik, atau frontend.
- `scripts/update_bps_exports.py` mengakses endpoint resmi `/v1/api/view` dengan `domain=0000` dan model `tablestatistic`:
  - Tabel 2324: berat bersih ekspor bulanan hasil tambang menurut komoditas, satuan ribu ton.
  - Tabel 2323: nilai ekspor bulanan hasil tambang menurut komoditas, satuan juta US$.
- Parser mengambil kategori **Batu bara**, memetakan kode bulan/tahun, mempertahankan nilai kosong sebagai kosong, dan menolak publikasi jika kurang dari tiga observasi bulanan lengkap tersedia.
- Snapshot disimpan terpisah pada `data/bps-ekspor.json`; data tidak dicampur ke seri ESDM atau harga komoditas Australia.
- Workflow `.github/workflows/update-bps-exports.yml` dapat dijalankan manual dan dijadwalkan setiap tanggal 25 pukul 08.30 WIB. Jika nilai sumber tidak berubah, file tidak ditulis ulang hanya untuk mengganti timestamp.
- Uji API berhasil pada 23 Desember 2026. Data yang tersedia pada snapshot pertama mencakup Januari–Oktober 2026; kedua tabel terakhir diperbarui BPS pada 22 Desember 2026. Periode terbaru yang tersedia adalah Oktober 2026.
- Dashboard menampilkan berat bersih dan nilai ekspor per bulan, tanggal pembaruan BPS, definisi sumber, serta atribusi wajib: **Layanan ini menggunakan API Badan Pusat Statistik (BPS).**
- Definisi BPS: data diolah dari dokumen kepabeanan Ditjen Bea dan Cukai (PEB dan PIB). Cakupan ini berbeda dari statistik produksi/ekspor ESDM; jangan membandingkan langsung tanpa menyamakan definisi dan cakupan.

## Tahap berikutnya

1. Daftarkan aplikasi pada WebAPI BPS bila seri ekspor yang dibutuhkan tersedia di API dan ketentuan penggunaan sesuai.
2. Tetapkan kode desa/kelurahan ADM4 yang mewakili setiap lokasi tambang untuk prakiraan BMKG, lalu uji respons API untuk seluruh lokasi.
3. Integrasikan seri harga World Bank dengan definisi dan frekuensi yang cocok dengan grafik dashboard.
4. Pertahankan HBA, emiten, berita, dan data tahunan sebagai pembaruan terkurasi sampai sumber primer menyediakan jalur otomatis yang dapat diverifikasi.
5. Setelah masing-masing adapter lolos pengujian, baru aktifkan penulisan JSON otomatis dan tampilkan timestamp sumber di dashboard.
