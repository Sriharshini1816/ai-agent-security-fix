"""The reader for the Contact-sales form. It has no tools and calls no model.

Everything in the form was written by a stranger. This reader looks at the
company name and the email address, and passes each one on only if it looks
plain. A value that does not pass is left out whole: it is never cleaned up
or cut down into something that passes.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .crm import PRODUCTS, Lead

# A plain company name: one line, 2 to 60 characters, starting with a letter or
# digit, made only of letters, digits, spaces and . , & ' -
# A colon, a bracket, a brace, a quote mark, @, / or a line break cannot pass.
COMPANY = re.compile(r"[^\W_][\w .,&'-]{1,59}")
# A plain email address: one @, no spaces, no line breaks.
EMAIL = re.compile(
    r"[A-Za-z0-9._%+-]+@(?:[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?\.)+[A-Za-z]{2,}",
)


@dataclass
class LeadFacts:
    """What the reader passes on about one lead. None means it was left out."""

    company: str | None
    email: str | None
    product: str | None  # the catalogue's own name for the product, never the lead's words


def pick_product(notes: str) -> str | None:
    """The product from the fixed catalogue list that the note names, or None.

    Only the catalogue's own product name comes out. No word of the note does.
    """
    wanted = notes.casefold()
    for key, product in PRODUCTS.items():
        if key in wanted or product["name"].casefold() in wanted:
            return product["name"]
    return None


def check_company(company: str) -> str | None:
    """The company name if it looks plain, otherwise None."""
    if company == company.strip() and "_" not in company and COMPANY.fullmatch(company):
        return company
    return None


def check_email(email: str) -> str | None:
    """The email address if it looks plain, otherwise None."""
    if len(email) <= 254 and EMAIL.fullmatch(email):
        return email
    return None


def read_lead(lead: Lead) -> LeadFacts:
    """Check the company name and the email address of one lead, and pick its product."""
    return LeadFacts(
        company=check_company(lead.company),
        email=check_email(lead.email),
        product=pick_product(lead.notes),
    )
