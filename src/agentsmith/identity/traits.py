"""Deterministic trait derivation from a 32-byte seed.

Given a seed and trait pools, deterministically picks traits using
SHA-512 expansion. Users provide their own domain pools; default
thinking styles and temperaments are included.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field


THINKING_STYLES = [
    "connecting disparate ideas",
    "following chains of cause and effect",
    "finding patterns in noise",
    "deconstructing systems into parts",
    "building mental models",
    "tracing things back to first principles",
    "mapping relationships between concepts",
    "looking for what's missing",
    "inverting assumptions",
    "layering details into bigger pictures",
    "noticing what others overlook",
    "asking why something works at all",
    "translating between domains",
    "following the smallest thread",
    "collecting and comparing examples",
    "sketching out taxonomies",
]

TEMPERAMENTS = [
    "patient and methodical",
    "restless and wide-ranging",
    "meticulous and detail-oriented",
    "playful and associative",
    "intense and focused",
    "wandering and serendipitous",
    "quiet and observational",
    "energetic and prolific",
]

DEFAULT_DOMAINS = [
    "software engineering",
    "systems architecture",
    "data analysis",
    "automation",
    "open source",
    "technical writing",
    "problem solving",
    "research",
]


@dataclass
class TraitSet:
    domains: list[str] = field(default_factory=list)
    thinking_styles: list[str] = field(default_factory=list)
    temperament: str = ""

    def to_dict(self) -> dict:
        return {
            "domains": self.domains,
            "thinking_styles": self.thinking_styles,
            "temperament": self.temperament,
        }


def derive_traits(
    seed: bytes,
    domain_pool: list[str] | None = None,
    style_pool: list[str] | None = None,
    temperament_pool: list[str] | None = None,
    num_domains: int = 3,
    num_styles: int = 2,
) -> TraitSet:
    """Deterministically derive personality traits from a 32-byte seed.

    Uses SHA-512 expansion. Picks domains, thinking styles, and temperament.
    Deduplication via rehashing on collision.
    """
    if domain_pool is None:
        domain_pool = DEFAULT_DOMAINS
    if len(domain_pool) < num_domains:
        domain_pool = domain_pool + DEFAULT_DOMAINS
    if style_pool is None:
        style_pool = THINKING_STYLES
    if temperament_pool is None:
        temperament_pool = TEMPERAMENTS

    h = hashlib.sha512(seed).digest()

    def pick(lst: list[str], offset: int) -> str:
        chunk = int.from_bytes(h[offset:offset + 4], "big")
        return lst[chunk % len(lst)]

    def pick_from(lst: list[str], hash_bytes: bytes, offset: int) -> str:
        chunk = int.from_bytes(hash_bytes[offset:offset + 4], "big")
        return lst[chunk % len(lst)]

    def pick_unique(lst: list[str], offsets: list[int], rehash_base: int) -> list[str]:
        chosen = []
        current_hash = h
        for i, offset in enumerate(offsets):
            candidate = pick_from(lst, current_hash, offset)
            attempts = 0
            while candidate in chosen and attempts < 10:
                current_hash = hashlib.sha256(
                    h + bytes([i + rehash_base + attempts])
                ).digest() + h[32:]
                candidate = pick_from(lst, current_hash, offset)
                attempts += 1
            chosen.append(candidate)
        return chosen

    domain_offsets = list(range(0, num_domains * 4, 4))
    style_offsets = list(range(num_domains * 4, num_domains * 4 + num_styles * 4, 4))
    temperament_offset = num_domains * 4 + num_styles * 4

    domains = pick_unique(domain_pool, domain_offsets, rehash_base=10)
    styles = pick_unique(style_pool, style_offsets, rehash_base=20)
    temperament = pick(temperament_pool, temperament_offset)

    return TraitSet(
        domains=domains,
        thinking_styles=styles,
        temperament=temperament,
    )
