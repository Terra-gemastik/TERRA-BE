"""FastAPI application factory.

Two jobs: map domain exceptions to HTTP status codes, and mount whichever
module routers are present. A module that has been deleted is skipped with a
warning rather than taking the process down -- see `terra/core/deps.py` for
the other half of that behaviour.

Static pages are served for documentation purposes only (/, /flows.html).
`/docs` (Swagger UI) remains the primary API contract for the React Native app.
"""

from __future__ import annotations

import importlib
import logging
import os
import pathlib

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, HTMLResponse

from terra.core.config import get_settings
from terra.core.db import cek_kesehatan
from terra.core.deps import MODUL_TERSEDIA
from terra.core.errors import TerraError

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-8s %(name)s: %(message)s",
)
logger = logging.getLogger("terra")

# Mount order is presentation order in /docs: the forward flow reads
# top-to-bottom the way PRD §10.1 describes it.
MODUL_ROUTER = [
    "onboarding",
    "classification",
    "listings",
    "recommendation",
    "matching",
    "trust",
    "notifications",
    "community",
    "dashboard",
]

DESKRIPSI = """
Backend TERRA — platform dua sisi untuk menyalurkan hasil panen yang tidak
terserap pasar. Dibangun untuk **GEMASTIK 2026**.

API-only. Klien produksinya adalah aplikasi React Native yang dikerjakan
terpisah; halaman ini (`/docs`) adalah kontrak API sekaligus antarmuka
pengujian manual.

### Alur utama

**Maju (petani):** `POST /klasifikasi` → `POST /penawaran` →
`GET /penawaran/{id}/rekomendasi` → `GET /penawaran/{id}/pembeli` →
`GET /penawaran/{id}/kartu`

**Balik (pembeli):** `POST /permintaan` → *petani memublikasikan penawaran
yang cocok* → `GET /notifikasi/saya` → `GET /kecocokan/saya`

### Cara memakai halaman ini

Tekan **Authorize** di kanan atas dan isi salah satu token demo:
`demo-petani-1`, `demo-petani-2`, `demo-pembeli-1` … `demo-pembeli-6`.

### Yang masih placeholder

| Bagian | Status |
|---|---|
| Klasifikasi YOLO | **Tiruan.** Bentuk respons final; hasil dibuat-buat tapi bervariasi dan konsisten per foto. Cek `sumber_placeholder`. |
| Pengiriman push | **Dicatat, tidak dikirim.** Notifikasi tersimpan dan dapat dibaca lewat `GET /notifikasi/saya`. |
| Penyimpanan foto | **Tiruan.** URL foto tidak menunjuk ke berkas nyata. |

Selain tiga hal di atas, seluruh logika bersifat nyata.

### Yang sengaja tidak dibangun

Perhitungan biaya angkut, penyaringan berdasarkan nilai bersih setelah ongkir,
konsolidasi pengiriman antar petani, dan pemrosesan pembayaran — semuanya di
luar lingkup (PRD §3.2). Jarak dipakai untuk menyaring dan mengurutkan saja.
"""

# Embedded HTML content for Vercel serverless compatibility
INDEX_HTML = """<!DOCTYPE html>
<html lang="id">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>TERRA - Platform Penyaluran Hasil Panen</title>
    <script src="https://cdn.tailwindcss.com"></script>
</head>
<body class="bg-gray-50">
    <nav class="bg-white border-b border-gray-200">
        <div class="max-w-5xl mx-auto px-6 py-4">
            <div class="flex items-center justify-between">
                <div class="flex items-center gap-2">
                    <span class="text-2xl">🌱</span>
                    <span class="text-xl font-bold text-gray-900">TERRA</span>
                </div>
                <div class="flex gap-6">
                    <a href="/" class="text-gray-900 font-medium">Tentang</a>
                    <a href="/flows.html" class="text-gray-600 hover:text-gray-900">Alur Sistem</a>
                    <a href="/docs" class="text-blue-600 hover:text-blue-700">API Docs</a>
                </div>
            </div>
        </div>
    </nav>

    <main class="max-w-5xl mx-auto px-6 py-12">
        <div class="mb-12">
            <h1 class="text-4xl font-bold text-gray-900 mb-4">Platform Dua Sisi untuk Penyaluran Hasil Panen Tidak Terserap Pasar</h1>
            <p class="text-xl text-gray-600">Menghubungkan petani dengan pembeli B2B yang tidak memerlukan kualitas kosmetik</p>
        </div>

        <div class="bg-white rounded-lg border border-gray-200 p-8 mb-8">
            <h2 class="text-2xl font-bold text-gray-900 mb-4">Apa itu TERRA?</h2>
            <p class="text-gray-700 mb-4">
                TERRA adalah platform marketplace yang menghubungkan petani dengan hasil panen yang tidak terserap pasar kepada pembeli B2B (pengolah makanan, peternak, produsen kompos) yang tidak memerlukan kualitas kosmetik sempurna.
            </p>
            <p class="text-gray-700">
                Platform ini menggunakan computer vision untuk mengklasifikasi kondisi hasil panen dari foto, lalu memberikan rekomendasi dan mencocokkan dengan pembeli terdekat yang membutuhkan.
            </p>
        </div>

        <div class="grid md:grid-cols-2 gap-6 mb-8">
            <div class="bg-white rounded-lg border border-gray-200 p-6">
                <div class="text-3xl mb-3">📸</div>
                <h3 class="text-lg font-bold text-gray-900 mb-2">Klasifikasi Otomatis</h3>
                <p class="text-gray-600">Upload foto hasil panen, sistem akan mengklasifikasi kondisi (cacat bentuk, memar, busuk parsial, dll) menggunakan YOLO.</p>
            </div>

            <div class="bg-white rounded-lg border border-gray-200 p-6">
                <div class="text-3xl mb-3">🎯</div>
                <h3 class="text-lg font-bold text-gray-900 mb-2">Rekomendasi Berbasis Aturan</h3>
                <p class="text-gray-600">Sistem memberikan rekomendasi penyaluran berdasarkan komoditas dan kondisi (pakan ternak, kompos, pengolahan, dll).</p>
            </div>

            <div class="bg-white rounded-lg border border-gray-200 p-6">
                <div class="text-3xl mb-3">📍</div>
                <h3 class="text-lg font-bold text-gray-900 mb-2">Matching Berbasis Radius</h3>
                <p class="text-gray-600">Mencocokkan penawaran petani dengan permintaan pembeli dalam radius tertentu menggunakan jarak Haversine.</p>
            </div>

            <div class="bg-white rounded-lg border border-gray-200 p-6">
                <div class="text-3xl mb-3">⭐</div>
                <h3 class="text-lg font-bold text-gray-900 mb-2">Sistem Kepercayaan</h3>
                <p class="text-gray-600">Verifikasi metadata foto, laporan ketidaksesuaian, dan reputasi dua arah untuk membangun kepercayaan.</p>
            </div>
        </div>

        <div class="bg-blue-50 rounded-lg border border-blue-200 p-8 mb-8">
            <h2 class="text-2xl font-bold text-gray-900 mb-4">Masalah yang Diselesaikan</h2>
            <div class="space-y-4">
                <div>
                    <h3 class="font-bold text-gray-900 mb-1">Untuk Petani:</h3>
                    <ul class="list-disc list-inside text-gray-700 space-y-1">
                        <li>Hasil panen ditolak karena cacat kosmetik meski masih layak konsumsi</li>
                        <li>Pembatalan pesanan mendadak saat oversupply</li>
                        <li>Tidak ada pembeli alternatif yang bisa dihubungi cepat</li>
                    </ul>
                </div>
                <div>
                    <h3 class="font-bold text-gray-900 mb-1">Untuk Pembeli B2B:</h3>
                    <ul class="list-disc list-inside text-gray-700 space-y-1">
                        <li>Sulit mendapat pasokan bahan baku yang kontinyu</li>
                        <li>Tidak peduli kualitas kosmetik, tapi sulit menemukan supplier</li>
                        <li>Butuh sistem yang transparan untuk verifikasi kondisi barang</li>
                    </ul>
                </div>
            </div>
        </div>

        <div class="bg-white rounded-lg border border-gray-200 p-8 mb-8">
            <h2 class="text-2xl font-bold text-gray-900 mb-4">Dua Alur Utama</h2>
            <div class="space-y-6">
                <div>
                    <div class="flex items-center gap-2 mb-2">
                        <span class="text-2xl">🌾</span>
                        <h3 class="text-lg font-bold text-gray-900">Forward Flow (Petani → Pembeli)</h3>
                    </div>
                    <p class="text-gray-700 ml-9">
                        Petani upload foto hasil panen yang tidak laku. Sistem klasifikasi kondisi, berikan rekomendasi, dan cocokkan dengan pembeli terdekat yang butuh.
                    </p>
                </div>
                <div>
                    <div class="flex items-center gap-2 mb-2">
                        <span class="text-2xl">🏭</span>
                        <h3 class="text-lg font-bold text-gray-900">Reverse Flow (Pembeli → Petani)</h3>
                    </div>
                    <p class="text-gray-700 ml-9">
                        Pembeli posting kebutuhan bahan baku. Sistem notifikasi petani yang punya penawaran sesuai dalam radius yang ditentukan.
                    </p>
                </div>
            </div>
        </div>

        <div class="bg-white rounded-lg border border-gray-200 p-8">
            <h2 class="text-2xl font-bold text-gray-900 mb-4">Teknologi</h2>
            <div class="grid md:grid-cols-3 gap-4">
                <div>
                    <h3 class="font-bold text-gray-900 mb-2">Backend</h3>
                    <ul class="text-gray-700 space-y-1">
                        <li>Python + FastAPI</li>
                        <li>PostgreSQL (Supabase)</li>
                        <li>Vercel Serverless</li>
                    </ul>
                </div>
                <div>
                    <h3 class="font-bold text-gray-900 mb-2">Mobile App</h3>
                    <ul class="text-gray-700 space-y-1">
                        <li>React Native</li>
                        <li>Expo</li>
                        <li>TypeScript</li>
                    </ul>
                </div>
                <div>
                    <h3 class="font-bold text-gray-900 mb-2">AI/ML</h3>
                    <ul class="text-gray-700 space-y-1">
                        <li>Ultralytics YOLO</li>
                        <li>Computer Vision</li>
                        <li>Image Classification</li>
                    </ul>
                </div>
            </div>
        </div>
    </main>

    <footer class="bg-white border-t border-gray-200 mt-16">
        <div class="max-w-5xl mx-auto px-6 py-8">
            <div class="flex items-center justify-between">
                <div class="flex items-center gap-2">
                    <span class="text-xl">🌱</span>
                    <span class="font-bold text-gray-900">TERRA</span>
                </div>
                <p class="text-gray-600">GEMASTIK 2026 - Pengembangan Perangkat Lunak</p>
            </div>
        </div>
    </footer>
</body>
</html>"""

FLOWS_HTML = """<!DOCTYPE html>
<html lang="id">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Alur Sistem - TERRA</title>
    <script src="https://cdn.tailwindcss.com"></script>
</head>
<body class="bg-gray-50">
    <nav class="bg-white border-b border-gray-200">
        <div class="max-w-5xl mx-auto px-6 py-4">
            <div class="flex items-center justify-between">
                <div class="flex items-center gap-2">
                    <span class="text-2xl">🌱</span>
                    <span class="text-xl font-bold text-gray-900">TERRA</span>
                </div>
                <div class="flex gap-6">
                    <a href="/" class="text-gray-600 hover:text-gray-900">Tentang</a>
                    <a href="/flows.html" class="text-gray-900 font-medium">Alur Sistem</a>
                    <a href="/docs" class="text-blue-600 hover:text-blue-700">API Docs</a>
                </div>
            </div>
        </div>
    </nav>

    <main class="max-w-5xl mx-auto px-6 py-12">
        <div class="mb-12">
            <h1 class="text-4xl font-bold text-gray-900 mb-4">Alur Sistem TERRA</h1>
            <p class="text-xl text-gray-600">Dua alur utama: Forward Flow (petani ke pembeli) dan Reverse Flow (pembeli ke petani)</p>
        </div>

        <div class="bg-blue-50 border-l-4 border-blue-500 p-6 mb-8">
            <h2 class="text-2xl font-bold text-gray-900 mb-4">🌾 Forward Flow: Petani → Pembeli</h2>
            <p class="text-gray-700 mb-6">Petani memiliki hasil panen yang tidak laku, sistem membantu menemukan pembeli yang sesuai.</p>
            
            <div class="space-y-4">
                <div class="bg-white rounded-lg p-5 border border-gray-200">
                    <div class="flex items-start gap-4">
                        <div class="flex-shrink-0 w-8 h-8 bg-blue-500 text-white rounded-full flex items-center justify-center font-bold">1</div>
                        <div class="flex-1">
                            <h3 class="font-bold text-gray-900 mb-2">Registrasi Petani</h3>
                            <p class="text-gray-700 mb-2">Petani mendaftar dengan nama, nomor WhatsApp, dan lokasi (koordinat GPS).</p>
                            <div class="bg-gray-100 rounded px-3 py-2 text-sm font-mono text-gray-800">
                                POST /onboarding/daftar
                            </div>
                        </div>
                    </div>
                </div>

                <div class="bg-white rounded-lg p-5 border border-gray-200">
                    <div class="flex items-start gap-4">
                        <div class="flex-shrink-0 w-8 h-8 bg-blue-500 text-white rounded-full flex items-center justify-center font-bold">2</div>
                        <div class="flex-1">
                            <h3 class="font-bold text-gray-900 mb-2">Upload Foto & Klasifikasi</h3>
                            <p class="text-gray-700 mb-2">Petani upload foto hasil panen. Sistem klasifikasi kondisi menggunakan YOLO (K0-K6).</p>
                            <div class="bg-gray-100 rounded px-3 py-2 text-sm font-mono text-gray-800 mb-2">
                                POST /classification/klasifikasi
                            </div>
                            <div class="text-sm text-gray-600">
                                <span class="font-semibold">Kondisi:</span> K0 (tidak cacat), K1 (bentuk), K2 (memar), K3 (busuk parsial), K4 (terlalu matang), K5 (hama), K6 (layu)
                            </div>
                        </div>
                    </div>
                </div>

                <div class="bg-white rounded-lg p-5 border border-gray-200">
                    <div class="flex items-start gap-4">
                        <div class="flex-shrink-0 w-8 h-8 bg-blue-500 text-white rounded-full flex items-center justify-center font-bold">3</div>
                        <div class="flex-1">
                            <h3 class="font-bold text-gray-900 mb-2">Rekomendasi Penyaluran</h3>
                            <p class="text-gray-700 mb-2">Sistem memberikan rekomendasi berdasarkan komoditas dan kondisi (pakan ternak, kompos, pengolahan).</p>
                            <div class="bg-gray-100 rounded px-3 py-2 text-sm font-mono text-gray-800">
                                POST /recommendation/rekomendasi
                            </div>
                        </div>
                    </div>
                </div>

                <div class="bg-white rounded-lg p-5 border border-gray-200">
                    <div class="flex items-start gap-4">
                        <div class="flex-shrink-0 w-8 h-8 bg-blue-500 text-white rounded-full flex items-center justify-center font-bold">4</div>
                        <div class="flex-1">
                            <h3 class="font-bold text-gray-900 mb-2">Buat Penawaran</h3>
                            <p class="text-gray-700 mb-2">Petani posting penawaran dengan detail komoditas, jumlah, harga, dan masa simpan.</p>
                            <div class="bg-gray-100 rounded px-3 py-2 text-sm font-mono text-gray-800">
                                POST /listings/penawaran
                            </div>
                        </div>
                    </div>
                </div>

                <div class="bg-white rounded-lg p-5 border border-gray-200">
                    <div class="flex items-start gap-4">
                        <div class="flex-shrink-0 w-8 h-8 bg-blue-500 text-white rounded-full flex items-center justify-center font-bold">5</div>
                        <div class="flex-1">
                            <h3 class="font-bold text-gray-900 mb-2">Matching dengan Pembeli</h3>
                            <p class="text-gray-700 mb-2">Sistem cocokkan penawaran dengan permintaan pembeli dalam radius tertentu (default 50km).</p>
                            <div class="bg-gray-100 rounded px-3 py-2 text-sm font-mono text-gray-800">
                                GET /matching/cocok-untuk-penawaran/{id}
                            </div>
                        </div>
                    </div>
                </div>

                <div class="bg-white rounded-lg p-5 border border-gray-200">
                    <div class="flex items-start gap-4">
                        <div class="flex-shrink-0 w-8 h-8 bg-blue-500 text-white rounded-full flex items-center justify-center font-bold">6</div>
                        <div class="flex-1">
                            <h3 class="font-bold text-gray-900 mb-2">Share & Transaksi</h3>
                            <p class="text-gray-700 mb-2">Petani bisa share kartu penawaran ke WhatsApp/Facebook. Setelah deal, catat transaksi untuk reputasi.</p>
                            <div class="bg-gray-100 rounded px-3 py-2 text-sm font-mono text-gray-800 mb-2">
                                GET /listings/penawaran/{id}/kartu-berbagi
                            </div>
                            <div class="bg-gray-100 rounded px-3 py-2 text-sm font-mono text-gray-800">
                                POST /trust/transaksi
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </div>

        <div class="bg-red-50 border-l-4 border-red-500 p-6 mb-8">
            <h2 class="text-2xl font-bold text-gray-900 mb-4">🏭 Reverse Flow: Pembeli → Petani</h2>
            <p class="text-gray-700 mb-6">Pembeli posting kebutuhan, sistem notifikasi petani yang punya penawaran sesuai.</p>
            
            <div class="space-y-4">
                <div class="bg-white rounded-lg p-5 border border-gray-200">
                    <div class="flex items-start gap-4">
                        <div class="flex-shrink-0 w-8 h-8 bg-red-500 text-white rounded-full flex items-center justify-center font-bold">1</div>
                        <div class="flex-1">
                            <h3 class="font-bold text-gray-900 mb-2">Registrasi Pembeli</h3>
                            <p class="text-gray-700 mb-2">Pembeli B2B (pengolah, peternak, kompos) mendaftar dengan detail bisnis dan lokasi.</p>
                            <div class="bg-gray-100 rounded px-3 py-2 text-sm font-mono text-gray-800">
                                POST /onboarding/daftar
                            </div>
                        </div>
                    </div>
                </div>

                <div class="bg-white rounded-lg p-5 border border-gray-200">
                    <div class="flex items-start gap-4">
                        <div class="flex-shrink-0 w-8 h-8 bg-red-500 text-white rounded-full flex items-center justify-center font-bold">2</div>
                        <div class="flex-1">
                            <h3 class="font-bold text-gray-900 mb-2">Posting Permintaan</h3>
                            <p class="text-gray-700 mb-2">Pembeli posting kebutuhan bahan baku dengan spesifikasi komoditas, kondisi yang diterima, dan radius pencarian.</p>
                            <div class="bg-gray-100 rounded px-3 py-2 text-sm font-mono text-gray-800">
                                POST /listings/permintaan
                            </div>
                        </div>
                    </div>
                </div>

                <div class="bg-white rounded-lg p-5 border border-gray-200">
                    <div class="flex items-start gap-4">
                        <div class="flex-shrink-0 w-8 h-8 bg-red-500 text-white rounded-full flex items-center justify-center font-bold">3</div>
                        <div class="flex-1">
                            <h3 class="font-bold text-gray-900 mb-2">Matching dengan Penawaran</h3>
                            <p class="text-gray-700 mb-2">Sistem cocokkan permintaan dengan penawaran petani yang sesuai dalam radius.</p>
                            <div class="bg-gray-100 rounded px-3 py-2 text-sm font-mono text-gray-800">
                                GET /matching/cocok-untuk-permintaan/{id}
                            </div>
                        </div>
                    </div>
                </div>

                <div class="bg-white rounded-lg p-5 border border-gray-200">
                    <div class="flex items-start gap-4">
                        <div class="flex-shrink-0 w-8 h-8 bg-red-500 text-white rounded-full flex items-center justify-center font-bold">4</div>
                        <div class="flex-1">
                            <h3 class="font-bold text-gray-900 mb-2">Notifikasi Petani</h3>
                            <p class="text-gray-700 mb-2">Petani yang punya penawaran sesuai dapat notifikasi tentang permintaan baru.</p>
                            <div class="bg-gray-100 rounded px-3 py-2 text-sm font-mono text-gray-800">
                                GET /notifications/notifikasi-saya
                            </div>
                        </div>
                    </div>
                </div>

                <div class="bg-white rounded-lg p-5 border border-gray-200">
                    <div class="flex items-start gap-4">
                        <div class="flex-shrink-0 w-8 h-8 bg-red-500 text-white rounded-full flex items-center justify-center font-bold">5</div>
                        <div class="flex-1">
                            <h3 class="font-bold text-gray-900 mb-2">Kontak & Transaksi</h3>
                            <p class="text-gray-700 mb-2">Pembeli kontak petani via WhatsApp. Setelah deal, catat transaksi untuk reputasi.</p>
                            <div class="bg-gray-100 rounded px-3 py-2 text-sm font-mono text-gray-800">
                                POST /trust/transaksi
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </div>

        <div class="bg-white rounded-lg border border-gray-200 p-8 mb-8">
            <h2 class="text-2xl font-bold text-gray-900 mb-4">🔒 Sistem Kepercayaan</h2>
            <p class="text-gray-700 mb-6">Membangun kepercayaan antara petani dan pembeli melalui verifikasi dan reputasi.</p>
            
            <div class="grid md:grid-cols-2 gap-4">
                <div class="bg-gray-50 rounded-lg p-4">
                    <h3 class="font-bold text-gray-900 mb-2">Verifikasi Foto</h3>
                    <p class="text-gray-600 text-sm mb-2">Sistem cek metadata foto (geotag, timestamp) untuk deteksi manipulasi.</p>
                    <div class="bg-white rounded px-2 py-1 text-xs font-mono text-gray-700">
                        POST /trust/verifikasi-foto
                    </div>
                </div>

                <div class="bg-gray-50 rounded-lg p-4">
                    <h3 class="font-bold text-gray-900 mb-2">Laporan Ketidaksesuaian</h3>
                    <p class="text-gray-600 text-sm mb-2">Pembeli bisa laporkan jika kondisi barang tidak sesuai foto.</p>
                    <div class="bg-white rounded px-2 py-1 text-xs font-mono text-gray-700">
                        POST /trust/laporan-ketidaksesuaian
                    </div>
                </div>

                <div class="bg-gray-50 rounded-lg p-4">
                    <h3 class="font-bold text-gray-900 mb-2">Reputasi Dua Arah</h3>
                    <p class="text-gray-600 text-sm mb-2">Petani dan pembeli saling beri rating setelah transaksi.</p>
                    <div class="bg-white rounded px-2 py-1 text-xs font-mono text-gray-700">
                        GET /trust/reputasi/{id}
                    </div>
                </div>

                <div class="bg-gray-50 rounded-lg p-4">
                    <h3 class="font-bold text-gray-900 mb-2">Skor Kepercayaan</h3>
                    <p class="text-gray-600 text-sm mb-2">Sistem hitung skor kepercayaan berdasarkan riwayat transaksi.</p>
                    <div class="bg-white rounded px-2 py-1 text-xs font-mono text-gray-700">
                        GET /trust/skor-kepercayaan/{id}
                    </div>
                </div>
            </div>
        </div>

        <div class="bg-white rounded-lg border border-gray-200 p-8">
            <h2 class="text-2xl font-bold text-gray-900 mb-4">📊 Fitur Tambahan</h2>
            
            <div class="space-y-4">
                <div class="flex items-start gap-4">
                    <div class="text-2xl">💬</div>
                    <div>
                        <h3 class="font-bold text-gray-900 mb-1">Community Board</h3>
                        <p class="text-gray-600 mb-2">Forum diskusi untuk koordinasi antar petani dan pembeli.</p>
                        <div class="bg-gray-100 rounded px-3 py-1 text-sm font-mono text-gray-700">
                            GET /community/postingan
                        </div>
                    </div>
                </div>

                <div class="flex items-start gap-4">
                    <div class="text-2xl">📈</div>
                    <div>
                        <h3 class="font-bold text-gray-900 mb-1">Dashboard Dampak</h3>
                        <p class="text-gray-600 mb-2">Statistik total hasil panen tersalurkan, food waste berkurang, dan petani terbantu.</p>
                        <div class="bg-gray-100 rounded px-3 py-1 text-sm font-mono text-gray-700">
                            GET /dashboard/dampak
                        </div>
                    </div>
                </div>

                <div class="flex items-start gap-4">
                    <div class="text-2xl">🔔</div>
                    <div>
                        <h3 class="font-bold text-gray-900 mb-1">Notifikasi Real-time</h3>
                        <p class="text-gray-600 mb-2">Push notification untuk match baru, permintaan baru, dan update transaksi.</p>
                        <div class="bg-gray-100 rounded px-3 py-1 text-sm font-mono text-gray-700">
                            GET /notifications/notifikasi-saya
                        </div>
                    </div>
                </div>
            </div>
        </div>
    </main>

    <footer class="bg-white border-t border-gray-200 mt-16">
        <div class="max-w-5xl mx-auto px-6 py-8">
            <div class="flex items-center justify-between">
                <div class="flex items-center gap-2">
                    <span class="text-xl">🌱</span>
                    <span class="font-bold text-gray-900">TERRA</span>
                </div>
                <p class="text-gray-600">GEMASTIK 2026 - Pengembangan Perangkat Lunak</p>
            </div>
        </div>
    </footer>
</body>
</html>"""


def buat_app() -> FastAPI:
    pengaturan = get_settings()

    app = FastAPI(
        title="TERRA API",
        version="0.1.0",
        description=DESKRIPSI,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        contact={"name": "Tim TERRA — GEMASTIK 2026"},
    )

    _pasang_penangan_galat(app)
    _pasang_router(app)

    @app.get("/", include_in_schema=False, response_class=HTMLResponse)
    async def akar():
        """Serve the main landing page."""
        # Try to read from file first (works locally and on Vercel if path is correct)
        # Fall back to embedded HTML if file not found
        try:
            # In Vercel, files are relative to the repo root set up by api/index.py
            # Try multiple possible locations
            possible_paths = [
                pathlib.Path(__file__).parent.parent / "static" / "index.html",  # Local
                pathlib.Path(os.getcwd()) / "static" / "index.html",  # Vercel working dir
                pathlib.Path("/var/task/static/index.html"),  # Vercel absolute path
            ]
            
            for html_path in possible_paths:
                if html_path.exists():
                    return HTMLResponse(content=html_path.read_text(encoding="utf-8"))
        except Exception:
            pass
        
        # Fallback to embedded HTML
        return HTMLResponse(content=INDEX_HTML)

    @app.get("/flows.html", include_in_schema=False, response_class=HTMLResponse)
    async def flows():
        """Serve the flows documentation page."""
        # Try to read from file first (works locally and on Vercel if path is correct)
        # Fall back to embedded HTML if file not found
        try:
            # In Vercel, files are relative to the repo root set up by api/index.py
            # Try multiple possible locations
            possible_paths = [
                pathlib.Path(__file__).parent.parent / "static" / "flows.html",  # Local
                pathlib.Path(os.getcwd()) / "static" / "flows.html",  # Vercel working dir
                pathlib.Path("/var/task/static/flows.html"),  # Vercel absolute path
            ]
            
            for html_path in possible_paths:
                if html_path.exists():
                    return HTMLResponse(content=html_path.read_text(encoding="utf-8"))
        except Exception:
            pass
        
        # Fallback to embedded HTML
        return HTMLResponse(content=FLOWS_HTML)

    @app.get("/api/info", tags=["Status"], summary="Info layanan")
    async def info() -> dict:
        return {
            "layanan": "TERRA API",
            "versi": app.version,
            "dokumentasi": "/docs",
            "modul_terpasang": [n for n, ada in MODUL_TERSEDIA.items() if ada],
            "modul_tidak_terpasang": [
                n for n, ada in MODUL_TERSEDIA.items() if not ada
            ],
            "placeholder_aktif": {
                "klasifikasi_tiruan": pengaturan.use_mock_classifier,
                "penyimpanan_citra_tiruan": True,
                "pengiriman_push_tiruan": True,
            },
        }

    @app.get("/health", tags=["Status"], summary="Cek kesehatan")
    async def kesehatan() -> JSONResponse:
        basis_data_hidup = await cek_kesehatan()
        return JSONResponse(
            status_code=200 if basis_data_hidup else 503,
            content={
                "status": "sehat" if basis_data_hidup else "basis data tidak terjangkau",
                "basis_data": basis_data_hidup,
            },
        )

    return app


def _pasang_router(app: FastAPI) -> None:
    """Mount each module's router, skipping any that is not installed."""
    for nama in MODUL_ROUTER:
        try:
            modul = importlib.import_module(f"terra.modules.{nama}.router")
        except ImportError as exc:
            logger.warning(
                "Router modul '%s' tidak dipasang (%s). Aplikasi tetap berjalan.",
                nama,
                exc,
            )
            continue
        app.include_router(modul.router)


def _pasang_penangan_galat(app: FastAPI) -> None:
    """Domain exceptions -> HTTP. Services never import FastAPI."""

    @app.exception_handler(TerraError)
    async def _tangani_terra(request: Request, exc: TerraError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"pesan": exc.pesan, "detail": exc.detail},
        )

    @app.exception_handler(Exception)
    async def _tangani_lainnya(request: Request, exc: Exception) -> JSONResponse:
        # Unexpected failures are logged with a stack trace and returned as a
        # generic message -- internals should not leak to a mobile client.
        logger.exception("galat tak tertangani pada %s", request.url.path)
        return JSONResponse(
            status_code=500,
            content={
                "pesan": "Terjadi kesalahan internal.",
                "detail": {"jalur": request.url.path},
            },
        )


app = buat_app()
