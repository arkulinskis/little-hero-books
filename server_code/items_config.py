"""What THIS app sells one at a time (Items.py is the same in every app; this file is the app's own).

PRODUCTS = {code: {...}}:
    name         shown on the offer and on Stripe       price     USD, once
    description  one short line for the offer            per_ref   True: bought for one thing (a book, a job)
    days         lasts this many days (boosts)           kind      "unlock" (default) or "support" (unlocks nothing)
    capture      "manual" (held for review) / "automatic"; default manual from $10, automatic below
    guest        True: no account needed (supporter buttons in apps without sign-in)
Written by tools/payments_rollout.py; edit freely afterwards.
"""
APP_NAME = "Little Hero Books"
PRODUCTS = {
    "book_pdf": {"name": "Print-ready PDF of this book", "price": 12, "per_ref": True,
                 "description": "Download this book as a PDF (picture book or colour-me-in), for home or photo-book printing."},
    "painted": {"name": "Painted edition of this book", "price": 19, "per_ref": True,
                "description": "Every picture of this book repainted in a picture-book style you choose."},
}
# ref = the book id. Free: making heroes, reading on screen, read-aloud. Books painted before the gate keep painting.
# Checks: Books.pdf_ok (pages read it; the PDF is drawn in the browser), Painting.paint_allowed (paint_page, paint_saved).
