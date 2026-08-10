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
