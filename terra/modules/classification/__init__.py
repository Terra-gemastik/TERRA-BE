"""Condition classification -- PRD Epic B.

>>> THE IMPLEMENTATION IS A PLACEHOLDER. THE INTERFACE IS FINAL. <<<

`pengklasifikasi.py` defines the contract; `pengklasifikasi_mock.py` fakes it
until the trained YOLO model exists. Everything else in this module -- the
router, the confidence-threshold handling, the manual fallback, the geotag
check, persistence -- is real and does not change when the model lands.

PUBLISHES:
    ClassificationService.ambil(id_klasifikasi) -> RingkasanKlasifikasi | None

CONSUMES (see ports.py):
    image storage, farmer location (for the F-02 geotag check)

OWNS TABLES: klasifikasi
"""
