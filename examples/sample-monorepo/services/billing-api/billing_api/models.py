"""Invoice records."""

from dataclasses import dataclass


@dataclass
class Invoice:
    id: int
    total_cents: int
