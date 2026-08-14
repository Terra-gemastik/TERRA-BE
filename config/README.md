# Cara Mengubah Aturan Terra (tanpa menyentuh kode)

Folder ini berisi dua berkas yang mengatur perilaku Terra dan **sengaja
dipisahkan dari kode program** supaya bisa diubah oleh siapa pun di tim, bukan
hanya yang menulis kode.

| Berkas | Mengatur apa |
|---|---|
| `rule_base.yaml` | Rekomendasi penyaluran: komoditas + kondisi → 2-3 pilihan |
| `shelf_life.yaml` | Perkiraan sisa umur simpan → penanda "mendesak" |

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

## Tempat penyaluran (bukan berkas di folder ini)

Daftar pasar, peternakan, dan rumah kompos di sekitar petani **tidak lagi
disimpan sebagai berkas**. Dulu berupa YAML hasil satu kali pengambilan, yang
artinya hanya wilayah itu yang punya data — petani di luar Bandung Barat
melihat layar kosong berapa pun radiusnya.

Sekarang data diambil dari OpenStreetMap saat pertama kali ada yang membuka
wilayah tersebut, lalu disimpan di basis data (`tempat_penyaluran`). Cakupan
tumbuh sendiri seiring pemakaian.

Untuk menghangatkan wilayah lebih awal (mis. sebelum demo), supaya petani
pertama tidak menunggu:

```bash
python -m scripts.ingest_osm --lat -7.2575 --lon 112.7521 --radius 40
```

Lisensi ODbL tetap berlaku: atribusi "© OpenStreetMap contributors" wajib
tampil di mana pun data ini muncul, dan API mengirimkannya bersama data.

### Yang TIDAK didukung sumber: angka rupiah

Semua nilai `nilai_estimasi` (Rp/kg) di berkas ini **tidak berasal dari sumber
di atas**. Tidak ditemukan sumber akademik maupun resmi yang mencantumkan harga
produk afkir di tingkat petani Indonesia — kekosongan yang memang sudah dicatat
tim sebelumnya di master context. Untuk aturan `berat` yang baru, angkanya
sengaja **disalin dari aturan sebelah** pada komoditas dan tujuan penyaluran
yang sama, supaya berkas ini konsisten ke dalam alih-alih menambah satu set
angka karangan baru. Semua angka rupiah tetap provisional sampai ada data
wawancara.
