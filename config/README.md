# Cara Mengubah Aturan Terra (tanpa menyentuh kode)

Folder ini berisi dua berkas yang mengatur perilaku Terra dan **sengaja
dipisahkan dari kode program** supaya bisa diubah oleh siapa pun di tim, bukan
hanya yang menulis kode.

| Berkas | Mengatur apa |
|---|---|
| `rule_base.yaml` | Rekomendasi penyaluran: komoditas + kondisi → 2-3 pilihan |
| `shelf_life.yaml` | Perkiraan sisa umur simpan → penanda "mendesak" |
| `direktori_osm.yaml` | Calon tempat penyaluran dari OpenStreetMap — **dihasilkan otomatis, jangan diedit tangan** |

Mengubah isi kedua berkas ini **tidak perlu deploy ulang saat pengembangan
lokal** — server membaca ulang berkas secara otomatis begitu tanggal ubahnya
berganti. Di Vercel, perubahan tetap ikut pada deploy berikutnya.

---

## Aturan main format YAML

YAML sensitif terhadap spasi. Tiga hal yang paling sering bikin error:

1. **Gunakan spasi, jangan Tab.** Tekan spasi, jangan tombol Tab.
2. **Jumlah spasi harus konsisten.** Perhatikan baris di atas dan sejajarkan.
3. **Tanda `-` menandai satu item daftar.** Setiap pilihan rekomendasi diawali `-`.

Contoh menambah satu pilihan baru pada aturan yang sudah ada:

```yaml
      - nama: "Jual ke pabrik tepung singkong"
        prioritas: 4
        nilai_estimasi: {min: 1500, max: 2800, satuan: "Rp/kg"}
        tingkat_upaya: sedang
        jenis_usaha_pembeli: [pengolah_pangan]
        butuh_kesegaran: false
        catatan: "Menyerap volume besar sekaligus."
```

## Nilai yang boleh dipakai

| Kolom | Pilihan yang sah |
|---|---|
| `komoditas` | `tomat`, `kentang`, `wortel`, `jagung`, `daun` |
| `jenis_kondisi` | `K0` … `K6` (lihat PRD §11) |
| `keparahan` | `tidak_ada`, `ringan`, `sedang`, `berat` |
| `tingkat_upaya` | `rendah`, `sedang`, `tinggi` |
| `jenis_usaha_pembeli` | `pengolah_pangan`, `peternak`, `produsen_kompos`, `lainnya` |
| `butuh_kesegaran` | `true` atau `false` |

Menulis nilai di luar daftar ini akan ditolak saat berkas dibaca, lengkap
dengan nomor aturan yang bermasalah — jadi kesalahan ketik tidak akan diam-diam
lolos ke aplikasi.

## Yang TIDAK boleh dimasukkan ke sini

Jangan menambahkan biaya angkut, tarif per km, ongkos kirim, atau perhitungan
"nilai bersih setelah ongkir" ke `nilai_estimasi`. Kolom itu khusus untuk
**harga produk per kg saja**. Perhitungan logistik berada di luar lingkup
proyek — lihat PRD §3.2 dan `context.md` bagian "Explicit Non-Goals".

## Cara memastikan hasil ubahan tidak merusak apa pun

Jalankan pemeriksa berkas:

```bash
python -m terra.modules.recommendation.rules
```

Kalau formatnya benar, akan muncul ringkasan jumlah aturan dan pilihan yang
terbaca. Kalau salah, akan muncul pesan yang menyebut ID aturan dan bagian mana
yang bermasalah.

## Catatan status

Isi `rule_base.yaml` saat ini **berasal dari studi literatur, belum divalidasi
lewat wawancara pembeli** (PRD §15). Angka-angka nilai estimasi adalah
perkiraan awal dan memang diharapkan berubah setelah data wawancara masuk.

---

## Cakupan aturan: sudah lengkap untuk komoditas yang ada

Basis aturan menutup **80 dari 80 kombinasi** `komoditas × jenis_kondisi ×
tingkat_keparahan` yang bisa dihasilkan pengklasifikasi. Artinya tidak ada lagi
petani yang menerima jawaban "belum ada aturan penyaluran" untuk kelima
komoditas yang didukung.

Sebelumnya ada 9 kombinasi kosong — semuanya K1 (cacat bentuk) dan K2 (memar)
pada tingkat `berat` untuk tomat, kentang, dan wortel. Kombinasi itu bukan
kasus langka: simulasi terhadap pengklasifikasi menunjukkan sekitar **4,6%–7,1%
klasifikasi cacat_mutu** jatuh ke sana (paling sering wortel). Ditutup oleh tiga
aturan baru: `TOM-K1-K2-BERAT`, `KEN-K1-K2-BERAT`, `WOR-K1-K2-BERAT`.

Cara memeriksa ulang cakupan setelah mengubah berkas:

```bash
python -m terra.modules.recommendation.rules
```

### Kalau menambah komoditas baru

Cakupan di atas berlaku untuk komoditas yang **sudah ada**. Menambah komoditas
baru berarti menambah baris aturan untuk **setiap** kombinasi kondisi ×
keparahan yang mungkin muncul — kalau ada yang terlewat, petani akan melihat
"belum ada aturan penyaluran" untuk kombinasi itu.

---

## Dari mana isi aturan ini berasal (sumber rujukan)

Bagian ini mendokumentasikan sumber untuk **keputusan penyaluran** — kondisi
mana diarahkan ke jenis pembeli mana, dan syarat penanganannya. Sumber lengkap
beserta ringkasan temuannya juga ditulis sebagai komentar di bagian atas
`rule_base.yaml`, tepat di atas aturan yang memakainya.

| Kode | Sumber | Dipakai untuk |
|---|---|---|
| **[S1]** | Marcos, C.N., de Evan, T., Molina-Alcaide, E., & Carro, M.D. (2019). *Nutritive value of tomato pomace for ruminants and its influence on in vitro methane production.* Animals, 9(6), 343. [doi.org/10.3390/ani9060343](https://doi.org/10.3390/ani9060343) | Tomat rusak berat sebagai pakan ruminansia (160 g protein kasar/kg BK; aman sampai 180 g/kg ransum) |
| **[S2]** | Heuzé, V., Tran, G., Boudon, A., Bastianelli, D., & Lebas, F. (2020). *Potato (Solanum tuberosum) by-products.* Feedipedia (INRAE, CIRAD, AFZ, FAO). [feedipedia.org/node/23075](https://www.feedipedia.org/node/23075) | Batas pemberian kentang (maks ~20% BK ransum) **dan peringatan racun solanin akibat luka/memar** |
| **[S3]** | EFSA CONTAM Panel, Schrenk, D., dkk. (2020). *Risk assessment of glycoalkaloids in feed and food, in particular in potatoes and potato-derived products.* EFSA Journal, 18(8), e06222. [doi.org/10.2903/j.efsa.2020.6222](https://doi.org/10.2903/j.efsa.2020.6222) | Mekanisme naiknya solanin saat menghijau/bertunas (tunas 2.000–7.300 mg/kg vs 20–100 mg/kg pada umbi sehat) |
| **[S4]** | Tran, G. (2016). *Carrot (Daucus carota).* Feedipedia (INRAE, CIRAD, AFZ, FAO). [feedipedia.org/node/539](https://www.feedipedia.org/node/539) | Wortel afkir sebagai pakan (sapi perah s.d. 25 kg/hari; naikkan porsi bertahap 8–10 hari; jangan beri yang berjamur) |
| **[S5]** | Badan Standardisasi Nasional (2004). *SNI 19-7030-2004: Spesifikasi kompos dari sampah organik domestik.* [pesta.bsn.go.id](https://pesta.bsn.go.id/produk/detail/6756-sni19-7030-2004) | Kompos sebagai tujuan penyaluran yang punya standar nasional (C/N akhir 10–20) |
| **[S6]** | Susetyo, H.P. (2023, 18 Des). *Seberapa pentingkah kerugian akibat Penyakit Pasca Panen pada komoditas Hortikultura.* Direktorat Jenderal Hortikultura, Kementerian Pertanian RI. [hortikultura.pertanian.go.id](https://hortikultura.pertanian.go.id/seberapa-pentingkah-kerugian-akibat-penyakit-pasca-panen-pada-komoditas-hortikultura/) | Alasan keparahan `berat` menutup jalur konsumsi manusia: luka mekanis membuka jalan masuk jamur dan bakteri |
| **[S7]** | Kazemi, M. (2025). *Recycling Agricultural Waste: Sustainable Solutions for Enhancing Livestock Nutrition.* Veterinary Medicine and Science, 11(3), e70321. [doi.org/10.1002/vms3.70321](https://doi.org/10.1002/vms3.70321) | Prinsip umum limbah pertanian jadi pakan, dan alasan setiap aturan meminta petani menyortir dulu |

### Temuan paling penting dari sumber-sumber ini

**Kentang rusak berat itu masalah keamanan, bukan sekadar masalah harga.**
Feedipedia [S2] menyebut "injury or wounding" — luka mekanis — sejajar dengan
menghijau dan terkena matahari sebagai penyebab menumpuknya glikoalkaloid di
kulit umbi, yang menimbulkan *"green potato death"* pada ruminansia (gemetar,
sempoyongan, kejang, lemas, diare, kematian mendadak). Karena keparahan `berat`
**adalah** luka itu sendiri, aturan `KEN-K1-K2-BERAT` menaikkan tingkat upaya ke
`sedang` dan mewajibkan sortir + rebus, bukan memperlakukannya sebagai pakan
biasa. Jangan turunkan peringatan itu tanpa sumber baru yang membantahnya.

---

## `direktori_osm.yaml` — calon tempat penyaluran dari data terbuka

Mesin rekomendasi bisa menyebut jenis tempat penyaluran ("titip ke pasar
induk", "jual ke pengolah pangan") walaupun belum ada pembeli terdaftar — tapi
selama ini tidak tahu **di mana** tempat-tempat itu berada. Berkas ini
mengisinya untuk tempat yang sifatnya fasilitas publik.

Perbarui dengan:

```bash
python -m scripts.ingest_osm                       # Lembang, radius 40 km
python -m scripts.ingest_osm --lat -7.2 --lon 112.7 --radius 30
```

### ⚠️ Kewajiban lisensi — jangan dihapus

Data ini berasal dari **OpenStreetMap** dan berlisensi **ODbL 1.0**. Dua
kewajiban melekat padanya:

1. **Atribusi.** Di mana pun entri ini ditampilkan — layar aplikasi, kartu
   berbagi, slide presentasi — harus tertulis **"© OpenStreetMap
   contributors"** beserta keterangan lisensinya. Ini bukan opsional.
2. **Share-alike.** Mengekstrak OSM ke berkas kita sendiri menghasilkan
   *Derivative Database* menurut ODbL. Karena itu entri OSM disimpan di
   **berkas terpisah** dan **tidak boleh dicampur** dengan entri hasil kurasi
   tim atau kontribusi petani — mengikuti panduan OSMF *"Collective
   Database"*, supaya kewajiban share-alike tidak ikut mengenai data milik tim
   sendiri.

Batas wajar Overpass API sekitar 10.000 permintaan/hari; skrip ini memakai
**satu** permintaan. Jangan dijadwalkan berulang — jalankan ulang hanya kalau
wilayahnya berubah.

### Yang sengaja TIDAK diambil

Tidak ada nomor telepon, email, atau nama pemilik. Dua alasan: OSM hampir
tidak punya data itu untuk wilayah ini (5 dari 172 entri bernama, dan tidak
satu pun relevan), dan nomor "usaha" milik usaha kecil di Indonesia biasanya
nomor pribadi — data pribadi menurut **UU 27/2022 (PDP)**. Nomor kontak masuk
ke direktori lewat persetujuan, tidak pernah lewat scraper.

### Kualitas data: jujur soal cakupannya

Hasil untuk Lembang radius 40 km:

| Jenis usaha | Jumlah | Penilaian |
|---|---|---|
| `lainnya` (pasar) | 83 | **Bagus.** 76 di antaranya bernama "Pasar …" — pasar tradisional sungguhan |
| `peternak` | 7 | Sedikit tapi nyata (peternakan ayam/sapi) |
| `produsen_kompos` | 1 | Sangat sedikit |
| `pengolah_pangan` | **0** | **Tidak ada sama sekali** |

Kesimpulan pentingnya: **data terbuka menyelesaikan masalah "pasar", bukan
masalah "pembeli industri".** Pengolah pangan — jenis pembeli bernilai
tertinggi di basis aturan — tidak terwakili sedikit pun. Kategori itu hanya
bisa diisi lewat pendaftaran mandiri, kurasi tim, atau kontribusi petani.

Semua entri ditandai `status_verifikasi: dari_sumber_terbuka`, artinya
aplikasi menampilkannya sebagai **belum diverifikasi dan tanpa kontak**.
Sebagian derau masih lolos (mis. "Nizer", "Paris Lubis"), dan itu memang
diterima — statusnya sudah jujur ke petani.

### Yang TIDAK didukung sumber: angka rupiah

Semua nilai `nilai_estimasi` (Rp/kg) di berkas ini **tidak berasal dari sumber
di atas**. Tidak ditemukan sumber akademik maupun resmi yang mencantumkan harga
produk afkir di tingkat petani Indonesia — kekosongan yang memang sudah dicatat
tim sebelumnya di master context. Untuk aturan `berat` yang baru, angkanya
sengaja **disalin dari aturan sebelah** pada komoditas dan tujuan penyaluran
yang sama, supaya berkas ini konsisten ke dalam alih-alih menambah satu set
angka karangan baru. Semua angka rupiah tetap provisional sampai ada data
wawancara.
