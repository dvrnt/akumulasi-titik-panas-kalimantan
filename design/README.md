# Peta titik panas Kalimantan

- **Membaca sebaran:** judul, periode, dan tiga angka tetap terlihat. Titik merah menunjukkan titik panas dengan kepercayaan tinggi. Persentase memakai jumlah titik panas dalam konsesi dibagi jumlah seluruh titik panas, bukan luas lahan.
- **Membandingkan lapisan:** aktifkan atau matikan tiap lapisan lewat label atau kotak centang. Pilihan tampilan tidak mengubah angka ringkasan. Ketuk area konsesi untuk melihat jenisnya. Tombol empat sudut mengembalikan cakupan awal.
- **Memeriksa sumber:** buka Sumber data pada ponsel atau gulir panel samping pada layar lebar.

## Tata letak dan gaya

Ukuran minimum yang diuji 320 × 480 piksel. Layar tegak menempatkan peta di antara ringkasan dan dua tombol. Hanya satu panel bawah terbuka pada suatu waktu. Tampilan ini juga menjadi bawaan pada komputer. Hanya layar pendek mendatar yang menggunakan kolom samping dengan bagian yang bisa digulir. Area peta tidak berada di balik panel.

Gunakan `tokens.css` untuk warna, tipografi dan jarak, `kit.css` untuk komponen, dan `../lite.css` untuk tata letak. Judul memakai Lora Bold lokal (lisensi di `OFL.txt`), diikuti periode dan tingkat kepercayaan. Teks lain memakai huruf sistem. Biru tua dan warna lapisan mengikuti versi awal. Kotak centang menunjukkan status tanpa bergantung pada warna. Label dan tombol peta memiliki area sentuh minimal 44 × 44 piksel.

## Pengujian

Di akar repositori, jalankan `python tests/test_responsive.py` dengan Playwright untuk Python dan Chromium terpasang. Variabel lingkungan `CHROMIUM_PATH` bersifat opsional. Tes membuka server lokal sementara dan memuat Leaflet dari CDN. Ubin peta diblokir saat tes otomatis. Periksa ubin sebenarnya secara terpisah melalui server HTTP lokal.
