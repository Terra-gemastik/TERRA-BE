"""Community & sharing -- PRD Epic G.

Real. Two things:

* **Share cards (G-01, G-02).** The API returns the card as structured data --
  photo URL, verified condition, volume, general location, deep link. The
  React Native app renders it natively and hands it to the OS share sheet.
  No web page is generated, and none should be: context.md rules out any web
  frontend, including throwaway versions.

  Consequence, stated plainly: the §6.7 acceptance criterion about the card
  rendering as a WhatsApp *link preview* is NOT met. A link preview requires
  a public HTML page serving OG meta tags, which this product does not have.
  Sharing an image plus text through the native sheet does work.

* **Regional board (G-03).** A passive list of what is active nearby, plus
  free-text posts.

>>> PRD G-04 IS A CONSTRAINT, NOT A FEATURE <<<
No shipment-pooling logic is built on top of the board. Not "not yet" -- the
consolidation feature was cut on purpose (PRD §3.2), and a board that groups
farmers by shared destination is that feature wearing a hat.

PUBLISHES: nothing.
CONSUMES (see ports.py): listings, onboarding.
OWNS TABLES: pos_komunitas
"""
