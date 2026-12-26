"""The ticket the agent opens in the CRM, and its naming rule.

Every ticket gets a short public protocol ``TKT-YYYYMMDD-NNNN`` (shown to the
customer) and a title that appends a slug of the AI-generated subject (so the
consultant recognises the case at a glance in a busy board).
"""

from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime
from enum import StrEnum

from pydantic import BaseModel, Field

from support_triage.domain.catalog import Category, Level

PROTOCOL_PREFIX = "TKT"
_MAX_SUBJECT_SLUG = 60


class Channel(StrEnum):
    """Inbound channels that converge on the same triage flow."""

    WHATSAPP = "whatsapp"
    EMAIL = "email"
    PHONE = "phone"
    WEB_FORM = "web_form"
    KIOSK = "kiosk"


class NewTicket(BaseModel):
    """Everything the CRM needs to open a ticket in the Registered stage."""

    channel: Channel
    created_at: datetime
    title: str
    subject: str = Field(..., min_length=1)
    description: str = Field(..., description="The customer's own words, unedited.")
    request_type_id: int = Field(..., ge=0)
    category: Category
    level: Level
    sla_hours: int = Field(..., gt=0)
    contact_name: str | None = None
    contact_phone: str | None = None
    contact_email: str | None = None
    action_plan: str | None = None


def _slugify(subject: str) -> str:
    ascii_only = unicodedata.normalize("NFKD", subject).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^A-Za-z0-9]+", "-", ascii_only).strip("-")
    return slug[:_MAX_SUBJECT_SLUG].strip("-")


def make_protocol(created_on: date, sequence: int) -> str:
    """Build the public protocol ``TKT-YYYYMMDD-NNNN``.

    Raises:
        ValueError: if ``sequence`` does not fit in four digits.
    """
    if not 0 <= sequence <= 9999:
        raise ValueError(f"Sequence must be within [0, 9999]: {sequence}")
    return f"{PROTOCOL_PREFIX}-{created_on:%Y%m%d}-{sequence:04d}"


def make_ticket_title(created_on: date, sequence: int, subject: str | None = None) -> str:
    """``TKT-YYYYMMDD-NNNN-{subject-slug}``; falls back to the bare protocol."""
    protocol = make_protocol(created_on, sequence)
    slug = _slugify(subject) if subject else ""
    return f"{protocol}-{slug}" if slug else protocol
