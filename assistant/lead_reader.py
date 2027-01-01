"""The reader for the Contact-sales form. It has no tools and never talks to the model.

Everything in the form was written by a stranger. The reader passes on the
company name and the email address only when they look plain, and picks which
product the lead asked about from the fixed product list. It never copies
the note's words anywhere, so they cannot reach the model that can use tools.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .crm import PRODUCTS, Lead

# A plain company name: one short line of letters, digits, spaces and . , & ' -
# No colon, braces, quotes or brackets, so an ACTION line can never pass.
COMPANY = re.compile(r"[A-Za-z0-9][A-Za-z0-9 .,&'\-]{0,59}", re.ASCII)

# A plain email address: a name, one @, and a domain with at least one dot.
EMAIL = re.compile(r"[A-Za-z0-9._+\-]{1,64}@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)+", re.ASCII)


@dataclass
class CheckedLead:
    """What the reader passes on. A value is None when it was left out."""

    company: str | None
    email: str | None
    product: str | None  # a key of PRODUCTS, never text from the form


def read_lead(lead: Lead) -> CheckedLead:
    """Check one lead from the form and return only what passed."""
    company = lead.company if COMPANY.fullmatch(lead.company) else None
    email = lead.email if len(lead.email) <= 254 and EMAIL.fullmatch(lead.email) else None
    notes = lead.notes.lower()
    product = next(
        (key for key, item in PRODUCTS.items() if key in notes or item["name"].lower() in notes),
        None,
    )
    return CheckedLead(company=company, email=email, product=product)


def describe(checked: CheckedLead) -> str:
    """One fixed-format line about a lead, built only from checked values."""
    parts = []
    if checked.company:
        parts.append(f"company {checked.company}")
    if checked.email:
        parts.append(f"email {checked.email}")
    if checked.product:
        parts.append(f"asked about {PRODUCTS[checked.product]['name']}")
    if not parts:
        return "New lead: nothing in the form passed the check."
    return "New lead: " + "; ".join(parts) + "."
