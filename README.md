# Data batubara Indonesia

Situs statis berisi harga acuan (HBA), produksi, ekspor, emiten, logistik, dan cuaca daerah tambang batubara Indonesia. Tidak perlu proses build.

## Isi

| Berkas | Isi |
|---|---|
| `index.html` | Halaman situs |
| `data/pasar.json` | HBA, harga Australia, riwayat pembaruan |
| `data/emiten.json` | Delapan emiten batubara |
| `data/katalis.json` | Berita katalis ekspor |
| `data/modul.json` | Pasar pembeli, logistik, Mahakam dan Barito |
| `data/cuaca.json` | Cuaca tambang dan prediksi hujan provinsi |
| `situs-satu-file.html` | Salinan dengan data di dalamnya, bisa dibuka tanpa server |

## Memasang di GitHub Pages

1. Buat repositori baru di GitHub.
2. Pilih **Add file > Upload files**, lalu seret semua isi folder ini, termasuk folder `data`.
3. Klik **Commit changes**.
4. Buka **Settings > Pages**. Pada **Source** pilih **Deploy from a branch**, lalu pilih `main` dan `/ (root)`, dan simpan.
5. Setelah beberapa menit, alamat situs muncul di halaman yang sama.

## Menjalankan di komputer

`index.html` memuat data lewat server, jadi tidak bisa dibuka dengan klik dua kali. Pakai `situs-satu-file.html`, atau jalankan di folder ini:

    python3 -m http.server 8000

lalu buka http://localhost:8000.

## Memperbarui data

Ganti berkas di folder `data`. `situs-satu-file.html` tidak ikut berubah.

## Catatan

Sumber tiap angka ditautkan di dalam situs. Data dan simulasi bersifat informasi, bukan rekomendasi investasi.
