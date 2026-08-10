"""HTTP layer for Epic B."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, UploadFile, status

from terra.core.deps import ServisKlasifikasi
from terra.core.domain import Komoditas, Koordinat, Pemicu, Peran, RingkasanKlasifikasi
from terra.core.security import PenggunaAuth, wajib_peran

from .schemas import KlasifikasiManualRequest, KlasifikasiResponse
from .service import BerkasCitra

router = APIRouter(prefix="/klasifikasi", tags=["B · Klasifikasi Kondisi"])


@router.post(
    "",
    response_model=KlasifikasiResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Klasifikasi otomatis dari foto (B-01 … B-06, B-08)",
)
async def klasifikasi_otomatis(
    servis: ServisKlasifikasi,
    pengguna: Annotated[PenggunaAuth, Depends(wajib_peran(Peran.petani))],
    komoditas: Annotated[Komoditas, Form(description="PRD B-03")],
    pemicu: Annotated[Pemicu, Form(description="PRD B-04")],
    foto: Annotated[list[UploadFile], File(description="1-3 foto (PRD B-01)")],
    waktu_ambil: Annotated[
        str | None,
        Form(description="Waktu tangkap ISO-8601 dari kamera aplikasi (B-02)."),
    ] = None,
    latitude: Annotated[
        float | None, Form(description="Koordinat tangkap foto (B-02, F-02).")
    ] = None,
    longitude: Annotated[float | None, Form()] = None,
) -> KlasifikasiResponse:
    """Upload photos and get back a condition label.

    ⚠️ **Hasil saat ini berasal dari pengklasifikasi tiruan**, bukan model YOLO
    terlatih — lihat `sumber_placeholder` pada respons. Bentuk respons sudah
    final dan tidak berubah saat model asli dipasang.

    Hasil bervariasi antar foto tapi konsisten untuk foto yang sama, sehingga
    demo dapat diulang. Sekitar 1 dari 8 foto sengaja menghasilkan keyakinan
    rendah agar jalur konfirmasi manual (B-06) dapat diperagakan.
    """
    koordinat = (
        Koordinat(latitude=latitude, longitude=longitude)
        if latitude is not None and longitude is not None
        else None
    )

    berkas = [
        BerkasCitra(
            isi=await f.read(),
            nama=f.filename or "foto.jpg",
            tipe_konten=f.content_type or "image/jpeg",
            waktu_ambil=waktu_ambil,
            koordinat=koordinat,
        )
        for f in foto
    ]

    return await servis.klasifikasi_otomatis(
        id_petani=pengguna.id_pengguna,
        komoditas=komoditas,
        pemicu=pemicu,
        berkas=berkas,
    )


@router.post(
    "/manual",
    response_model=KlasifikasiResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Klasifikasi manual / fallback (B-07)",
)
async def klasifikasi_manual(
    payload: KlasifikasiManualRequest,
    servis: ServisKlasifikasi,
    pengguna: Annotated[PenggunaAuth, Depends(wajib_peran(Peran.petani))],
) -> KlasifikasiResponse:
    """Declare the condition yourself, without a model in the loop.

    The result is tagged `manual_dilaporkan_sendiri` and stays visually
    distinguishable to buyers wherever it appears (PRD F-03).
    """
    return await servis.klasifikasi_manual(
        id_petani=pengguna.id_pengguna,
        komoditas=payload.komoditas,
        pemicu=payload.pemicu,
        jenis_kondisi=payload.jenis_kondisi,
        tingkat_keparahan=payload.tingkat_keparahan,
        citra=payload.citra,
        koordinat_ambil=payload.koordinat_ambil,
    )


@router.get(
    "/{id_klasifikasi}",
    response_model=RingkasanKlasifikasi,
    summary="Lihat hasil klasifikasi",
)
async def ambil_klasifikasi(
    id_klasifikasi: str,
    servis: ServisKlasifikasi,
    _: Annotated[PenggunaAuth, Depends(wajib_peran(Peran.petani))],
) -> RingkasanKlasifikasi:
    return await servis.ambil_atau_gagal(id_klasifikasi)
