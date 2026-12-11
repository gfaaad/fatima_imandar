"""
Maps the industries a user can pick to the OpenStreetMap tags that describe them.

Used to build provider queries and to decide whether a returned business really belongs to
the requested industry. Matching is on whole words: substring matching made "Retail" match
IT firms (it contains "ai") and "Hospitality" match them too (it contains "it").
"""

import re
from dataclasses import dataclass
from typing import Dict, FrozenSet, Optional, Tuple

# (osm key, accepted values); an empty set accepts any value of that key.
TagRule = Tuple[str, FrozenSet[str]]


def _rule(key: str, *values: str) -> TagRule:
    return key, frozenset(values)


@dataclass(frozen=True)
class IndustryProfile:
    key: str
    label_words: FrozenSet[str]   # words in the requested industry that select this profile
    tags: Tuple[TagRule, ...]     # OSM tags that identify the industry
    name_words: FrozenSet[str]    # words in the name of a generically tagged company
    note: str = ""                # known coverage limit, shown to the user


def _words(text: str) -> FrozenSet[str]:
    return frozenset(text.split())


PROFILES: Tuple[IndustryProfile, ...] = (
    IndustryProfile(
        "ecommerce", _words("ecommerce marketplace"),
        (_rule("shop", "department_store", "mall", "electronics", "computer", "mobile_phone", "clothes", "outpost"),),
        _words("ecommerce commerce online"),
        "OpenStreetMap does not map online-only sellers, so physical general, electronics and clothing retailers are shown.",
    ),
    IndustryProfile(
        "fintech", _words("fintech finance financial bank banking payment payments insurance insurtech wealth investment investments"),
        (_rule("office", "financial", "financial_services", "financial_advisor", "bank", "insurance", "investment"),
         _rule("amenity", "bank", "payment_centre", "money_transfer")),
        _words("fintech finance financial finanz bank capital payment payments invest investment investments fund funds asset insurance"),
        "OpenStreetMap has no FinTech tag, so banks, insurers and financial-services offices are shown.",
    ),
    IndustryProfile(
        "edtech", _words("edtech education educational learning training"),
        (_rule("office", "educational_institution", "tutoring"),
         _rule("amenity", "language_school", "training", "prep_school", "college", "university")),
        _words("education academy learning training edtech institute"),
        "OpenStreetMap has no EdTech tag, so training providers, colleges and education offices are shown.",
    ),
    IndustryProfile(
        "healthcare", _words("healthcare health medical medtech pharma pharmaceutical hospital clinic"),
        (_rule("amenity", "hospital", "clinic", "doctors", "dentist"), _rule("healthcare"),
         _rule("office", "healthcare", "medical")),
        _words("health healthcare medical clinic pharma medtech"),
    ),
    IndustryProfile(
        "hospitality", _words("food hospitality restaurant restaurants hotel hotels tourism catering"),
        (_rule("amenity", "restaurant", "cafe", "fast_food", "bar"), _rule("tourism", "hotel", "hostel")),
        _words("restaurant hotel catering cafe"),
    ),
    IndustryProfile(
        "retail", _words("retail retailer shop shops store stores consumer"),
        (_rule("shop"),),
        _words("retail store stores shop"),
    ),
    IndustryProfile(
        "logistics", _words("logistics logistic freight transport transportation shipping supply courier warehousing"),
        (_rule("office", "logistics", "courier", "shipping", "freight", "transport", "moving_company"),
         _rule("industrial", "warehouse", "distributor", "logistics"), _rule("amenity", "post_depot")),
        _words("logistics logistik freight shipping express cargo transport forwarding spedition"),
    ),
    IndustryProfile(
        "manufacturing", _words("manufacturing manufacturer industrial industry hardware electronics factory engineering"),
        (_rule("industrial"), _rule("man_made", "works"), _rule("craft", "electronics", "metal_construction")),
        _words("manufacturing factory precision engineering semiconductor industries industrial electronics"),
    ),
    IndustryProfile(
        "consulting", _words("consulting consultancy professional advisory legal accounting marketing advertising"),
        (_rule("office", "consulting", "lawyer", "accountant", "tax_advisor", "advertising", "advertising_agency",
               "marketing", "business_consulting", "management_consulting"),),
        _words("consulting consultants consultancy advisory advisors partners"),
    ),
    IndustryProfile(
        "coworking", _words("coworking"),
        (_rule("amenity", "coworking_space"), _rule("office", "coworking")),
        _words("coworking"),
    ),
    IndustryProfile(
        "software", _words("software saas it tech technology ai cyber cybersecurity cloud data digital"),
        (_rule("office", "it", "software", "telecommunication", "web_design"),),
        _words("software cloud cyber cybersecurity digital data tech technology technologies systems labs informatics"),
    ),
)

GENERAL = IndustryProfile("general", frozenset(), (_rule("office"),), frozenset(),
                          "No specific industry was selected, so all commercial offices are shown.")
_GENERAL_LABELS = {"", "all", "all industries", "general", "other", "any"}
# office values that say nothing about the industry; only then is the name used as evidence.
_GENERIC_OFFICES = {"company", "yes", "corporate", "headquarters", "startup"}


def words_of(text: str) -> FrozenSet[str]:
    text = re.sub(r"\be-(?=commerce)", "e", text.lower())
    return frozenset(re.findall(r"[^\W_]+", text))


def profile_for(industry: Optional[str]) -> IndustryProfile:
    label = (industry or "").strip().lower()
    if label in _GENERAL_LABELS:
        return GENERAL
    wanted = words_of(label)
    for profile in PROFILES:
        if wanted & profile.label_words:
            return profile
    # Unlisted industry: search offices and match its own words in names and tags.
    return IndustryProfile("custom", wanted, (), frozenset(w for w in wanted if len(w) > 2),
                           f"“{(industry or '').strip()[:60]}” has no matching OpenStreetMap category; only business names were matched.")


def tags_match(tags: Dict[str, str], profile: IndustryProfile) -> bool:
    for key, values in profile.tags:
        value = tags.get(key, "").lower()
        if value and value != "no" and (not values or value in values):
            return True
    return False


def matches_industry(tags: Dict[str, str], name: str, industry: Optional[str]) -> bool:
    """True when the OSM tags, or the name of a generically tagged company, fit the industry."""
    profile = profile_for(industry)
    if profile.key == "general" or tags_match(tags, profile):
        return True
    if tags.get("office", "").lower() not in _GENERIC_OFFICES:
        return False
    if words_of(name) & profile.name_words:
        return True
    # "IT" and "AI" only count as upper-case words: "it" and "ai" occur in ordinary names.
    return profile.key == "software" and bool(re.search(r"\b(IT|AI)\b", name))
