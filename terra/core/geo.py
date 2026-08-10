"""Great-circle distance.

PRD D-01 names the Haversine formula for matching, and PRD F-02 needs the
same computation to compare a photo's geotag against a farmer's registered
location. It lives in `core` because two modules use it and neither should
have to import the other -- not because distance is a shared *feature*.

Distance here is only ever used for FILTERING and RANKING (PRD D-02, D-03).
It is never converted into a cost, a tariff, or a net-value-after-shipping
figure -- that is the excluded logistics module (PRD §3.2, context.md
"Explicit Non-Goals"). If you are reading this file because you want to
multiply the result by a Rp/km rate: stop, that feature was cut on purpose.
"""

from __future__ import annotations

import math

RADIUS_BUMI_KM = 6371.0088


def jarak_haversine(
    lat1: float, lon1: float, lat2: float, lon2: float
) -> float:
    """Great-circle distance between two points, in kilometres.

    PRD NF-06 (explainability): a plain, inspectable formula rather than a
    geospatial extension, so any ranking that uses it can be re-derived by
    hand from the two coordinate pairs shown in the API response.
    """
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(d_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    )
    return 2 * RADIUS_BUMI_KM * math.asin(math.sqrt(a))


def kotak_pembatas(
    lat: float, lon: float, radius_km: float
) -> tuple[float, float, float, float]:
    """Bounding box (lat_min, lat_max, lon_min, lon_max) around a point.

    A cheap pre-filter so SQL can discard obviously-distant rows with a plain
    index scan before the exact Haversine runs in Python. Always returns at
    least as much area as the true circle, so it can never drop a candidate
    that the exact test would have kept.
    """
    delta_lat = radius_km / 111.32
    # Longitude degrees shrink toward the poles; guard the degenerate case.
    cos_lat = max(math.cos(math.radians(lat)), 1e-6)
    delta_lon = radius_km / (111.32 * cos_lat)
    return (lat - delta_lat, lat + delta_lat, lon - delta_lon, lon + delta_lon)
