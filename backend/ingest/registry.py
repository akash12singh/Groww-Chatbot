from dataclasses import dataclass


@dataclass(frozen=True)
class SourcePage:
    slug: str
    title: str
    scheme: str
    scheme_type: str          # amc | large-cap | flexi-cap | elss | mid-cap
    url: str


ALLOWLIST: tuple[SourcePage, ...] = (
    SourcePage(
        slug="hdfc-amc",
        title="HDFC Mutual Fund — Groww",
        scheme="hdfc-amc",
        scheme_type="amc",
        url="https://groww.in/mutual-funds/amc/hdfc-mutual-funds",
    ),
    SourcePage(
        slug="hdfc-large-cap",
        title="HDFC Large Cap Fund Direct Growth — Groww",
        scheme="hdfc-large-cap",
        scheme_type="large-cap",
        url="https://groww.in/mutual-funds/hdfc-large-cap-fund-direct-growth",
    ),
    SourcePage(
        slug="hdfc-flexi-cap",
        title="HDFC Flexi Cap Direct Plan Growth — Groww",
        scheme="hdfc-flexi-cap",
        scheme_type="flexi-cap",
        url="https://groww.in/mutual-funds/hdfc-equity-fund-direct-growth",
    ),
    SourcePage(
        slug="hdfc-elss",
        title="HDFC ELSS Tax Saver Fund Direct Plan Growth — Groww",
        scheme="hdfc-elss",
        scheme_type="elss",
        url="https://groww.in/mutual-funds/hdfc-elss-tax-saver-fund-direct-plan-growth",
    ),
    SourcePage(
        slug="hdfc-mid-cap",
        title="HDFC Mid Cap Fund Direct Growth — Groww",
        scheme="hdfc-mid-cap",
        scheme_type="mid-cap",
        url="https://groww.in/mutual-funds/hdfc-mid-cap-fund-direct-growth",
    ),
)

BY_SLUG = {p.slug: p for p in ALLOWLIST}
BY_URL = {p.url: p for p in ALLOWLIST}

# Hard invariant (architecture §5.1): exactly the five approved pages.
assert len(ALLOWLIST) == 5 and len(BY_URL) == 5, "Corpus must be exactly 5 unique URLs"
