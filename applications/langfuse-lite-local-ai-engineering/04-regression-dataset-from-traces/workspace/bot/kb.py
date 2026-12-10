"""Help-center articles and a small keyword search."""
from __future__ import annotations

import re

ARTICLES = [
    ("Refund policy", "Refunds go back to the original payment method within 5 business days of approval. "
     "Orders can be refunded within 30 days of delivery; after that we offer store credit. Digital items "
     "are refundable within 14 days if they were not downloaded. Shipping fees are refunded only when the "
     "item arrived damaged or was not what you ordered."),
    ("Returning an item", "Start a return from the Orders page and print the prepaid label. Pack the item in "
     "its original packaging if you still have it. Drop it at any carrier location within 14 days. You will "
     "get an email when the warehouse receives it, and the refund starts the same day."),
    ("Shipping times", "Standard shipping takes 3 to 5 business days and express shipping takes 1 to 2. "
     "Orders placed before 2 pm ship the same day. International deliveries take 7 to 14 days and may be held "
     "at customs. Tracking links are emailed as soon as the parcel leaves the warehouse."),
    ("Tracking a package", "Every shipped order has a tracking link in the confirmation email and on the "
     "Orders page. Tracking can take up to 24 hours to show the first scan. If the package shows as delivered "
     "but you cannot find it, check with neighbors and wait one day before contacting us."),
    ("Damaged or missing items", "If an item arrived damaged, send us a photo within 7 days and we will ship a "
     "replacement or refund it, including shipping. If something is missing from the box, tell us which item "
     "and we will send it at no cost. Keep the packaging until the case is closed."),
    ("Billing and invoices", "Invoices are emailed after each payment and can be downloaded from Settings, "
     "Billing. We accept all major cards and PayPal. Charges appear as ACME STORE on your statement. Company "
     "details and VAT numbers can be added to future invoices from the same page."),
    ("Double charges", "A double charge is usually a pending authorization that disappears within 3 business "
     "days. If both charges are still there after that, send us the last four digits of the card and we will "
     "refund the duplicate. Never share the full card number with support."),
    ("Subscriptions", "Acme Plus renews monthly on the day you subscribed. You can cancel any time from "
     "Settings, Subscription, and keep the benefits until the end of the paid period. Partial months are not "
     "refunded, but an annual plan cancelled within 14 days is refunded in full."),
    ("Resetting your password", "Use Forgot password on the sign-in page and follow the link we email you; it "
     "expires after one hour. If the email does not arrive, check spam and make sure you use the address on "
     "the account. Passwords need at least 12 characters."),
    ("Two-factor authentication", "Turn on two-factor authentication from Settings, Security, using an "
     "authenticator app. Save the backup codes somewhere safe. If you lost your phone and your codes, support "
     "can reset 2FA after verifying your identity, which takes up to two business days."),
    ("Changing your email address", "Change the email address on your account from Settings, Profile. We send "
     "a confirmation link to the new address and a notice to the old one. Order history and subscriptions "
     "move with the account; nothing needs to be re-entered."),
    ("Closing your account", "You can close your account from Settings, Privacy. Open orders must be delivered "
     "or cancelled first, and remaining store credit is lost. We delete personal data within 30 days, except "
     "invoices, which we keep for tax reasons."),
]

WORD = re.compile(r"[a-z0-9]+")
STOP = {"the", "a", "an", "my", "i", "is", "it", "to", "of", "and", "for", "in", "on", "me", "you", "can", "how",
        "do", "what", "was", "with", "be", "have", "has", "not", "but", "are", "this", "that", "your", "our", "we"}


def _words(text: str) -> set[str]:
    return {w for w in WORD.findall(text.lower()) if w not in STOP}


def search(query: str, top_k: int = 3) -> list[tuple[str, str]]:
    """Up to top_k articles that share words with the query, best first."""
    q = _words(query)
    overlap = {a[0]: len(q & _words(a[0] + " " + a[1])) for a in ARTICLES}
    scored = sorted((a for a in ARTICLES if overlap[a[0]]), key=lambda a: (-overlap[a[0]], ARTICLES.index(a)))
    return scored[:top_k]
