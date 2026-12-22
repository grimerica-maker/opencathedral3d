"""Rights engine. Default answer is "unknown": being publicly visible is never treated as a licence."""
from __future__ import annotations
import re
from dataclasses import dataclass, field

PUBLISHABLE = {"public_domain", "cc0", "cc_by", "cc_by_sa"}

# Geometry lifted from commercial map services. The uploader cannot license it, whatever the page says.
MAP_RIP = re.compile(
    r"google\s*-?earth|\bg-earth\b|imported from google|google maps with|ripped from|renderdoc|"
    r"google 3d tiles|photorealistic 3d tiles|apple maps|bing maps", re.I)
THIRD_PARTY = re.compile(r"youtu\.?be|images? (?:found|from) (?:on )?(?:the )?(?:web|internet)|flickr|crowd-?sourc", re.I)
AI_MADE = re.compile(r"\b(?:ai[- ]generated|made by ai|by ai\b|meshy|tripo ?ai|hunyuan3d|rodin gen)", re.I)


@dataclass
class Verdict:
    rights: str
    reason: str
    flags: list[str] = field(default_factory=list)

    @property
    def publishable(self) -> bool:
        return self.rights in PUBLISHABLE and not self.flags


def classify_licence(raw: str | None) -> tuple[str, str]:
    """Map a licence string or URL onto one class. Order matters: restrictions are tested first."""
    if not raw or not raw.strip():
        return "unknown", "No licence stated"
    s = re.sub(r"[\s_]+", "-", raw.strip().lower())
    if re.search(r"(?:^|[-/ (])n[cd](?:$|[-/ )0-9])|noncommercial|non-commercial|noderiv", s):
        return "restricted", f"Licence limits commercial use or adaptation: {raw}"
    if re.search(r"all-rights-reserved|in-copyright|free-standard|^standard$|editorial|store", s):
        return "restricted", f"Not an open licence: {raw}"
    if re.search(r"publicdomain/zero|cc-?0|cc-zero|creative-commons-zero", s):
        return "cc0", f"CC0 stated: {raw}"
    if re.search(r"publicdomain/mark|^public-domain|^pdm?$|^pd-", s):
        return "public_domain", f"Public domain stated: {raw}"
    if re.search(r"by-sa|attribution-?share-?alike", s):
        return "cc_by_sa", f"CC BY-SA stated: {raw}"
    if re.search(r"cc-by|licenses/by/|^by$|cc-attribution|creative-commons-attribution", s):
        return "cc_by", f"CC BY stated: {raw}"
    return "unknown", f"Licence not recognised: {raw}"


def assess(licences: dict[str, str | None], text: str = "", uploader_flagged: bool = False) -> Verdict:
    """licences maps where a licence was read to what it said. Disagreement between places blocks publication."""
    seen = {place: classify_licence(raw) for place, raw in licences.items()}
    classes = {c for c, _ in seen.values()}
    flags: list[str] = []
    if MAP_RIP.search(text):
        flags.append("map_service_geometry")
    elif uploader_flagged:
        flags.append("uploader_has_map_service_geometry")
    if THIRD_PARTY.search(text):
        flags.append("third_party_source_imagery")
    if AI_MADE.search(text):
        flags.append("ai_made")
    if "map_service_geometry" in flags:
        return Verdict("restricted", "Geometry comes from a commercial map service, so the stated licence can't cover it", flags)
    if not seen:
        return Verdict("unknown", "No licence stated", flags)
    if len(classes) > 1:
        detail = "; ".join(f"{p}: {licences[p] or 'none'}" for p in seen)
        return Verdict("unknown", f"Sources disagree about the licence ({detail})", flags + ["licence_conflict"])
    c = classes.pop()
    return Verdict(c, " / ".join(dict.fromkeys(r for _, r in seen.values())), flags)


def attribution(title: str, creator: str, licence_name: str, licence_url: str, source_url: str, changes: str | None = None) -> str:
    s = f'"{title}" by {creator}, licensed under {licence_name} ({licence_url}). Source: {source_url}.'
    return s + (f" Changes: {changes}." if changes else "")
