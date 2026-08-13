"""End-to-end flow check, start to finish, with no clicking.

    python -m scripts.smoke_flow                       # against localhost:8000
    python -m scripts.smoke_flow --url https://…       # against a deployment

Walks the full PRD §10 path -- classify → publish → recommend → match →
notify → transact → report → reputation → impact -- and prints what came back
at each step.

WHY A SCRIPT AND NOT A TEST PAGE
    context.md is explicit: no web frontend, including throwaway test
    scaffolding. Where Swagger UI is awkward (multi-step flows, checking that
    a buyer got notified because of something a farmer did three calls ago),
    the stated preference is a script. This is that script.

Prerequisites: the API is running and `python -m scripts.init_db --seed` has
been run.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from datetime import datetime

import httpx

# Windows consoles default to cp1252, which cannot encode the box-drawing and
# arrow characters used below -- printing a warning would otherwise crash the
# run with UnicodeEncodeError. Force UTF-8 where the platform allows it.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

TOKEN_PETANI = "demo-petani-1"
TOKEN_PEMBELI = "demo-pembeli-1"

# The mock classifier hashes image bytes, so any bytes work -- it never
# decodes them. Varying the payload varies the result, which is the point.
def _foto_palsu(benih: int) -> bytes:
    return b"\xff\xd8\xff\xe0TERRA-DEMO-" + os.urandom(64) + str(benih).encode()


def judul(teks: str) -> None:
    print(f"\n{'=' * 72}\n  {teks}\n{'=' * 72}")


def baris(label: str, nilai: object) -> None:
    print(f"  {label:<34} {nilai}")


async def jalankan(url_dasar: str) -> int:
    async with httpx.AsyncClient(base_url=url_dasar, timeout=30.0) as klien:
        petani = {"X-Terra-Token": TOKEN_PETANI}
        pembeli = {"X-Terra-Token": TOKEN_PEMBELI}

        # -- 0. service is up ------------------------------------------------
        judul("0. Kesehatan layanan")
        r = await klien.get("/health")
        baris("status", r.json())
        if r.status_code != 200:
            print("\nBasis data tidak terjangkau. Jalankan Postgres lalu ulangi.")
            return 1

        # Module info lives at /api/info. It is unreachable on Vercel -- the
        # path is hardcoded in main.py while api/index.py also sets
        # root_path="/api", so the platform would need /api/api/info -- and "/"
        # serves a static page there rather than JSON. Neither is fatal to a
        # flow check, so report what is available and carry on.
        try:
            r = await klien.get("/api/info")
            info = r.json()
            baris("modul terpasang", ", ".join(info["modul_terpasang"]))
            if info["modul_tidak_terpasang"]:
                baris("modul TIDAK terpasang", ", ".join(info["modul_tidak_terpasang"]))
            baris("placeholder aktif", info["placeholder_aktif"])
        except Exception:
            baris("info modul", "tidak tersedia di deployment ini (lihat context.md)")

        r = await klien.get("/basis-aturan")
        if r.status_code == 200:
            basis = r.json()
            baris(
                "basis aturan",
                f"versi {basis.get('versi')}, {len(basis.get('aturan', []))} aturan",
            )

        # -- 0b. onboarding writes (PRD A-01 … A-03) -------------------------
        # Registration is the only way a token is minted, so it cannot be
        # exercised with the seeded demo tokens the rest of this script uses.
        # The accounts created here are named so they are obvious in the
        # database; there is no delete endpoint, by design for the MVP.
        judul("0b. Pendaftaran: petani dan pembeli (A-01, A-02, A-03)")
        tanda = datetime.now().strftime("%H%M%S")

        r = await klien.post(
            "/onboarding/petani",
            json={
                "nama": f"Uji Smoke Petani {tanda}",
                "koordinat": {"latitude": -6.8118, "longitude": 107.6175},
                "komoditas_utama": ["tomat"],
                "alamat_umum": "Lembang, Bandung Barat",
            },
        )
        r.raise_for_status()
        petani_baru = r.json()
        baris("petani baru", petani_baru["id_pengguna"])
        kepala_baru = {"X-Terra-Token": petani_baru["token_akses"]}

        r = await klien.post(
            "/onboarding/pembeli",
            json={
                "nama": f"Uji Smoke Pembeli {tanda}",
                "jenis_usaha": "produsen_kompos",
                "nama_usaha": f"Kompos Uji {tanda}",
                "koordinat": {"latitude": -6.8722, "longitude": 107.5425},
            },
        )
        r.raise_for_status()
        pembeli_baru = r.json()
        baris("pembeli baru", pembeli_baru["id_pengguna"])
        kepala_pembeli_baru = {"X-Terra-Token": pembeli_baru["token_akses"]}

        # A-02: location is editable after signup.
        r = await klien.patch(
            "/onboarding/saya/lokasi",
            headers=kepala_baru,
            json={"koordinat": {"latitude": -6.79, "longitude": 107.58}},
        )
        r.raise_for_status()
        baris("lokasi diperbarui", r.json()["koordinat"])

        r = await klien.get("/onboarding/pembeli", headers=petani)
        r.raise_for_status()
        baris("pembeli terdaftar", len(r.json()))

        r = await klien.get(f"/onboarding/pengguna/{petani_baru['id_pengguna']}", headers=pembeli)
        r.raise_for_status()
        baris("profil publik", r.json()["nama"])

        # ------------------------------------------------------------------
        # From here on, every WRITE runs as the throwaway pair just created.
        #
        # This script files a mismatch report and CONFIRMS it. Aimed at
        # `demo-petani-1` that would permanently drop a seeded farmer from 100%
        # accuracy and destroy the PRD F-06 contrast the demo depends on --
        # clean farmer vs. one carrying a confirmed report. Rerunning a smoke
        # test must never degrade the data it runs against.
        #
        # The seeded accounts are still read below, just never written to.
        # ------------------------------------------------------------------
        petani = kepala_baru
        pembeli = kepala_pembeli_baru
        baris("akun tulis", "memakai akun uji, data demo tidak tersentuh")

        # -- 1. buyer posts standing demand (reverse flow, PRD E-01) ---------
        judul("1. Pembeli memasang permintaan (E-01)")
        r = await klien.post(
            "/permintaan",
            headers=pembeli,
            json={
                "komoditas_dicari": ["tomat"],
                # Deliberately permissive. A narrow demand means the classifier
                # can hand back a condition this buyer does not accept, no match
                # is recorded, and step 6 cannot test E-03 at all.
                "kondisi_diterima": ["K0", "K1", "K2", "K3", "K4", "K5", "K6"],
                "keparahan_maksimal": "berat",
                "volume_minimum": 40,
                "volume_dibutuhkan": 600,
                "radius_maksimal": 30,
                "rentang_harga": {"min": 2200, "max": 3600},
            },
        )
        r.raise_for_status()
        permintaan = r.json()
        baris("id_permintaan", permintaan["id_permintaan"])
        baris("radius", f"{permintaan['radius_maksimal']} km")

        r = await klien.get("/notifikasi/saya", headers=pembeli)
        notifikasi_sebelum = len(r.json())
        baris("notifikasi pembeli sebelum", notifikasi_sebelum)

        # -- 2. classify (PRD B) ---------------------------------------------
        judul("2. Petani mengunggah foto untuk diklasifikasi (B-01 … B-06)")
        klasifikasi = None
        for percobaan in range(1, 6):
            r = await klien.post(
                "/klasifikasi",
                headers=petani,
                data={
                    "komoditas": "tomat",
                    "pemicu": "cacat_mutu",
                    "waktu_ambil": "2026-08-06T07:15:00+07:00",
                    "latitude": -6.8118,
                    "longitude": 107.6175,
                },
                files=[("foto", ("panen.jpg", _foto_palsu(percobaan), "image/jpeg"))],
            )
            r.raise_for_status()
            hasil = r.json()
            baris(
                f"percobaan {percobaan}",
                f"{hasil['label_bahasa']} · keyakinan "
                f"{hasil['skor_keyakinan']:.0%} · butuh manual="
                f"{hasil['butuh_konfirmasi_manual']}",
            )
            if not hasil["butuh_konfirmasi_manual"]:
                klasifikasi = hasil
                break
            print("      → keyakinan rendah, sistem menolak lanjut diam-diam (B-06)")

        if klasifikasi is None:
            # Every attempt came back uncertain -- take the manual path, which
            # is exactly what a farmer would do here (B-07).
            print("      → beralih ke klasifikasi manual (B-07)")
            r = await klien.post(
                "/klasifikasi/manual",
                headers=petani,
                json={
                    "komoditas": "tomat",
                    "pemicu": "cacat_mutu",
                    "jenis_kondisi": ["K2"],
                    "tingkat_keparahan": "ringan",
                },
            )
            r.raise_for_status()
            klasifikasi = r.json()

        baris("id_klasifikasi", klasifikasi["id_klasifikasi"])
        baris("metode", klasifikasi["metode_klasifikasi"])
        baris("kondisi", klasifikasi["jenis_kondisi"])
        baris("verifikasi foto", klasifikasi["verifikasi"]["catatan"])
        baris("sumber placeholder?", klasifikasi["sumber_placeholder"])

        # -- 3. publish the offer (triggers E-02/E-03) -----------------------
        judul("3. Petani memublikasikan penawaran (memicu pencocokan balik)")
        r = await klien.post(
            "/penawaran",
            headers=petani,
            json={
                "id_klasifikasi": klasifikasi["id_klasifikasi"],
                "volume": 120,
                "lama_sejak_panen": 1,
                "kondisi_penyimpanan": "tertutup",
            },
        )
        r.raise_for_status()
        penawaran = r.json()
        baris("id_penawaran", penawaran["id_penawaran"])
        baris("dilaporkan sendiri?", penawaran["dilaporkan_sendiri"])
        baris("sisa jendela", penawaran["keterangan_jendela"])
        baris("permintaan tercocokkan", penawaran["jumlah_permintaan_cocok"])

        # -- 4. recommendations (PRD C) --------------------------------------
        judul("4. Rekomendasi penyaluran (C-01 … C-05)")
        r = await klien.get(
            f"/penawaran/{penawaran['id_penawaran']}/rekomendasi", headers=petani
        )
        r.raise_for_status()
        rekomendasi = r.json()
        if not rekomendasi["opsi"]:
            baris("catatan", rekomendasi["catatan"])
        for opsi in rekomendasi["opsi"]:
            print(f"\n  • {opsi['nama']}")
            baris("  aturan", opsi["id_aturan"])
            baris(
                "  nilai",
                f"Rp{opsi['nilai_estimasi']['min']:,.0f}–"
                f"{opsi['nilai_estimasi']['max']:,.0f} /kg",
            )
            baris("  upaya", opsi["tingkat_upaya"])
            baris("  pembeli", opsi["keterangan_pembeli"])
            if opsi.get("penyesuaian"):
                baris("  penyesuaian", opsi["penyesuaian"])

        # -- 5. forward matching (PRD D) -------------------------------------
        judul("5. Pencocokan maju: pembeli terdekat (D-01 … D-06)")
        r = await klien.get(
            f"/penawaran/{penawaran['id_penawaran']}/pembeli", headers=petani
        )
        r.raise_for_status()
        cocok = r.json()
        baris("pesan", cocok["pesan"])
        if cocok["ringkasan_penyaringan"]:
            baris("tersaring karena", cocok["ringkasan_penyaringan"])
        for b in cocok["pembeli"]:
            print(f"\n  • {b['nama_usaha'] or b['nama']} ({b['jenis_usaha']})")
            baris("  jarak", f"{b['jarak_km']} km")
            baris("  skor relevansi", b["skor_relevansi"])
            baris("  rincian skor", b["alasan"]["komponen"])
            if b.get("reputasi"):
                baris("  reputasi", b["reputasi"]["ringkasan_teks"])
            baris("  kontak", (b.get("tautan_whatsapp") or "—")[:72])

        # -- 5b. open-data venues, the fallback when nobody is registered ----
        judul("5b. Tempat penyaluran dari data terbuka (pasar, peternak)")
        r = await klien.get(
            f"/penawaran/{penawaran['id_penawaran']}/tempat-penyaluran",
            headers=petani,
        )
        r.raise_for_status()
        tempat = r.json()
        baris("pesan", tempat["pesan"])
        baris("sumber", f"{tempat['atribusi']} ({tempat['lisensi']})")
        for t in tempat["tempat"][:5]:
            print(f"\n  • {t['nama']} — {t['jarak_km']} km")
            baris("  jenis", t["jenis_usaha"])
            baris("  status", t["status_verifikasi"])
        if not tempat["tempat"]:
            print("  (kosong — jalankan `python -m scripts.ingest_osm` untuk wilayah ini)")

        # -- 6. reverse flow landed (PRD E-03, H-01) -------------------------
        judul("6. Sisi pembeli: notifikasi pencocokan balik (E-03, H-01)")
        r = await klien.get("/notifikasi/saya", headers=pembeli)
        r.raise_for_status()
        notifikasi = r.json()
        baris("notifikasi sesudah", len(notifikasi))
        if len(notifikasi) <= notifikasi_sebelum:
            print("  ⚠ tidak ada notifikasi baru -- periksa filter pencocokan")
        for n in notifikasi[: len(notifikasi) - notifikasi_sebelum]:
            print(f"\n  • {n['judul']}")
            baris("  isi", n["isi"])
            baris("  status kirim", f"{n['status_kirim']}  (placeholder: tidak dikirim ke perangkat)")

        r = await klien.get("/kecocokan/saya", headers=pembeli)
        baris("kecocokan tercatat", len(r.json()))

        # -- 7. share card (PRD G) -------------------------------------------
        judul("7. Kartu berbagi (G-01, G-02)")
        r = await klien.get(
            f"/penawaran/{penawaran['id_penawaran']}/kartu", headers=petani
        )
        r.raise_for_status()
        kartu = r.json()
        baris("judul", kartu["judul"])
        baris("lokasi umum", kartu["lokasi_umum"])
        baris("label verifikasi", kartu["label_verifikasi"])
        baris("deep link", kartu["tautan_dalam_aplikasi"])
        print("\n  teks siap bagikan:")
        for teks in kartu["teks_siap_bagikan"].splitlines():
            print(f"      {teks}")

        # -- 8. transaction + trust (PRD F) ----------------------------------
        judul("8. Transaksi, laporan ketidaksesuaian, reputasi (F-04 … F-06)")
        id_pembeli_cocok = (
            cocok["pembeli"][0]["id_pembeli"] if cocok["pembeli"] else "usr_pembeli_1"
        )
        r = await klien.post(
            "/transaksi",
            headers=petani,
            json={
                "id_penawaran": penawaran["id_penawaran"],
                "id_pembeli": id_pembeli_cocok,
                "volume": 120,
                "nilai_total": 300_000,
            },
        )
        r.raise_for_status()
        transaksi = r.json()
        baris("id_transaksi", transaksi["id_transaksi"])

        r = await klien.post(
            f"/transaksi/{transaksi['id_transaksi']}/selesai",
            headers=petani,
            json={"rating_untuk_pembeli": 5},
        )
        r.raise_for_status()
        baris("status transaksi", r.json()["status"])

        r = await klien.post(
            "/laporan",
            headers=pembeli,
            json={
                "id_transaksi": transaksi["id_transaksi"],
                "kondisi_ditemukan": ["K2", "K4"],
                "catatan": "Sebagian lebih matang dari deskripsi.",
            },
        )
        if r.status_code == 201:
            laporan = r.json()
            baris("laporan diajukan", laporan["id_laporan"])
            baris("dampak", laporan["keterangan_dampak"])

            r = await klien.post(
                f"/laporan/{laporan['id_laporan']}/tinjau",
                headers=pembeli,
                json={"status": "terkonfirmasi"},
            )
            r.raise_for_status()
            baris("setelah ditinjau", r.json()["keterangan_dampak"])
        else:
            baris("laporan", f"HTTP {r.status_code}: {r.text[:120]}")

        r = await klien.get("/reputasi/usr_petani_1", headers=pembeli)
        r.raise_for_status()
        rep = r.json()
        baris("reputasi petani", rep["ringkasan_teks"])
        baris("akurasi deskripsi", rep["tingkat_akurasi_deskripsi"])

        r = await klien.get("/reputasi/usr_pembeli_6", headers=petani)
        if r.status_code == 200:
            baris("pembeli dgn pembatalan", r.json()["ringkasan_teks"])

        # -- 9. impact dashboard (PRD I) -------------------------------------
        judul("9. Dasbor dampak (I-01, I-02)")
        r = await klien.get("/dampak/saya", headers=petani)
        r.raise_for_status()
        dampak = r.json()
        baris("nilai terpulihkan", f"Rp{dampak['nilai_terpulihkan']:,.0f}")
        baris("volume dialihkan", f"{dampak['volume_dialihkan_kg']:g} kg")
        baris("koneksi berhasil", dampak["jumlah_koneksi_berhasil"])
        baris("tingkat penyaluran", dampak["tingkat_penyaluran"])
        baris("catatan", dampak["catatan"])

        # -- 9b. remaining write endpoints -----------------------------------
        # These act on the offer THIS script created, never on seeded data, so
        # re-running does not degrade the demo database.
        judul("9b. Sisa endpoint: tandai dibaca, catat berbagi, tandai tersalurkan")

        r = await klien.get("/notifikasi/saya", headers=pembeli)
        r.raise_for_status()
        daftar_notif = r.json()
        if daftar_notif:
            id_notif = daftar_notif[0]["id_notifikasi"]
            r = await klien.post(f"/notifikasi/{id_notif}/dibaca", headers=pembeli)
            r.raise_for_status()
            baris("notifikasi ditandai dibaca", id_notif)

        # PRD §12 `card_shared` -- the app fires this after the share sheet
        # closes, which no automated browser can complete.
        r = await klien.post(
            f"/penawaran/{penawaran['id_penawaran']}/kartu/dibagikan",
            headers=petani,
            params={"kanal": "uji_smoke"},
        )
        baris("berbagi kartu tercatat", r.status_code)

        r = await klien.get(
            f"/penawaran/{penawaran['id_penawaran']}/kecocokan", headers=petani
        )
        r.raise_for_status()
        baris("kecocokan tersimpan", len(r.json()))

        r = await klien.get("/laporan/terhadap/usr_petani_1", headers=pembeli)
        r.raise_for_status()
        baris("laporan terhadap petani", len(r.json()))

        # Closes the loop the impact dashboard measures: an offer only counts
        # toward `tingkat_penyaluran` once it is marked distributed.
        r = await klien.post(
            f"/penawaran/{penawaran['id_penawaran']}/tersalurkan", headers=petani
        )
        r.raise_for_status()
        baris("penawaran ditandai", r.json()["status"])

        # -- 10. community board (PRD G-03) ----------------------------------
        judul("10. Papan komunitas (G-03, G-04)")
        r = await klien.get(
            "/komunitas/papan", headers=petani, params={"wilayah": "Bandung Barat"}
        )
        r.raise_for_status()
        papan = r.json()
        baris("penawaran aktif di wilayah", len(papan["penawaran_aktif"]))
        baris("pos", len(papan["pos"]))
        baris("catatan", papan["catatan"])

        judul("SELESAI — alur ujung-ke-ujung berhasil")
        print("  Hasil klasifikasi berasal dari model TIRUAN (sumber_placeholder=true).")
        print("  Notifikasi TERCATAT, tidak dikirim ke perangkat.")
        print("  Selain itu, seluruh langkah di atas menjalankan logika sungguhan.\n")
        return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Uji alur ujung-ke-ujung TERRA.")
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    argumen = parser.parse_args()
    try:
        sys.exit(asyncio.run(jalankan(argumen.url)))
    except httpx.HTTPStatusError as exc:
        print(
            f"\nGAGAL pada {exc.request.method} {exc.request.url}\n"
            f"  HTTP {exc.response.status_code}: {exc.response.text[:400]}",
            file=sys.stderr,
        )
        sys.exit(1)
    except httpx.ConnectError:
        print(
            f"\nTidak dapat terhubung ke {argumen.url}. "
            "Jalankan: uvicorn terra.main:app --reload",
            file=sys.stderr,
        )
        sys.exit(1)
