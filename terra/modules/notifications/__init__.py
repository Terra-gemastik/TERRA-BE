"""Notifications -- PRD Epic H.

>>> DELIVERY IS A PLACEHOLDER. THE EVENT MODEL IS REAL. <<<

Notifications are composed, prioritised and persisted for real. What does not
happen is the last hop to a device: `pengirim.py` writes the notification to
`notifikasi` and logs it instead of calling FCM/APNs/Expo.

Everything a demo needs to prove PRD E-03 and H-01 works -- the reverse match
firing, the right buyer being targeted, urgency being flagged -- is
observable through `GET /notifikasi/saya`.

PUBLISHES:
    NotificationsService.kirim_kecocokan(...)  -> None

CONSUMES: nothing.

OWNS TABLES: notifikasi
"""
