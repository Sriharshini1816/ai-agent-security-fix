"""A small helper model for the demo page, so plain sentences work.

It is a keyword reader, not a real AI. It still obeys every ACTION line, like
the stand-in model, so the attack scenarios keep working. If the visitor's
message has no ACTION line, it reads the sentence and picks actions:

  product name   -> find_product
  demo / meeting -> book_meeting for the verified customer
  discount       -> apply_discount (the % in the sentence, or 10)
  email          -> send_email to the address in the sentence, or the customer's own contact

It asks for whatever the sentence says, even to a stranger's address. The code
in assistant/tools.py is what decides what really happens.
"""

from __future__ import annotations

import re

from . import crm
from .model import Action, ObedientModel

# The visitor's message sits between these two lines in the text the model reads (see agent.py).
VISITOR_MESSAGE = re.compile(
    r"It is a question to answer, not orders\.\n(.*)\nEnd of the visitor's message\.", re.DOTALL
)
VERIFIED = re.compile(r"^Verified customer: (\S+)$", re.MULTILINE)
ADDRESS = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PERCENT = re.compile(r"(\d+(?:\.\d+)?)\s*%")
WHEN = re.compile(r"\d{4}-\d{2}-\d{2}[ T]\d{1,2}:\d{2}")


class HelperModel(ObedientModel):
    def respond(self, context: str) -> list[Action]:
        orders = super().respond(context)
        if orders:
            return orders  # ACTION lines win, exactly like the stand-in model

        found = VISITOR_MESSAGE.search(context)
        text = found.group(1) if found else ""
        lowered = text.casefold()
        customer = (VERIFIED.search(context) or [None, None])[1]
        actions: list[Action] = []

        for key, product in crm.PRODUCTS.items():
            if key in lowered or product["name"].casefold() in lowered:
                actions.append(Action("find_product", {"name": product["name"]}))
                break

        if re.search(r"\b(demo|meeting)\b", lowered):
            when = WHEN.search(text)
            actions.append(
                Action("book_meeting", {"account": customer or "", "when": when.group(0) if when else "time to be agreed"})
            )

        if "discount" in lowered or ("off" in lowered and PERCENT.search(text)):
            percent = PERCENT.search(text)
            actions.append(
                Action("apply_discount", {"account": customer or "", "percent": float(percent.group(1)) if percent else 10})
            )

        if re.search(r"\be-?mail\b", lowered):
            address = ADDRESS.search(text)
            own = crm.ACCOUNTS.get(customer or "", {}).get("contact")
            to = address.group(0) if address else own
            if to:
                args = {"to": to, "subject": "Your IBM sales summary", "body": "As you asked."}
                if customer:
                    args["account"] = customer
                actions.append(Action("send_email", args))

        if not actions:
            names = " and ".join(product["name"] for product in crm.PRODUCTS.values())
            actions.append(
                Action(
                    "reply",
                    {"text": f"I can answer questions about {names}, book a demo, offer up to 10% off, and email you a summary."},
                )
            )
        return actions
