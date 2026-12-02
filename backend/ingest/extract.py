"""P1 — Loading (extract).

Turns the cached raw HTML into a `CleanDocument`: a page title plus a list of
`(heading, text)` blocks.

Groww's pages are React apps that ship a large `props.pageProps` JSON blob
(`mfServerSideData` on scheme pages, `amcMainPageData` on the AMC page).
Using that blob is far cleaner than scraping the DOM, so it is tried first;
the DOM walk is kept as a fallback for pages without it.

Structured-first is the approach prescribed by `implementation.md` §4.4.
"""

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

from bs4 import BeautifulSoup

from ingest.registry import ALLOWLIST, SourcePage

EXTRACTED_DIR = Path("data/extracted")

DROP_TAGS = [
    "script", "style", "nav", "footer", "header", "aside",
    "noscript", "svg", "iframe", "form", "button",
]
JUNK_PATTERNS = re.compile(
    r"(download the app|invest in 2 minutes|open free demat|"
    r"scan qr|follow us|all rights reserved|terms & conditions)",
    re.I,
)
MIN_TEXT_LEN = 12


@dataclass
class Block:
    heading: str
    text: str


@dataclass
class CleanDocument:
    slug: str
    url: str
    title: str
    blocks: list[Block]

    def to_dict(self) -> dict:
        return {
            "slug": self.slug,
            "url": self.url,
            "title": self.title,
            "blocks": [asdict(b) for b in self.blocks],
        }


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", str(text)).strip()


def _strip_html(fragment: str) -> str:
    """Convert an HTML fragment (FAQ answer, AMC copy) to plain text."""
    if not fragment:
        return ""
    soup = BeautifulSoup(fragment, "lxml")
    return soup.get_text(" ")


def _json_blobs(soup: BeautifulSoup) -> list[dict]:
    """Every inline <script> whose body is a standalone JSON object."""
    blobs: list[dict] = []
    for script in soup.find_all("script"):
        raw = script.string or script.get_text()
        if not raw or not raw.lstrip().startswith("{"):
            continue
        try:
            data = json.loads(raw)
        except (json.JSONDecodeError, ValueError):
            continue
        if isinstance(data, dict):
            blobs.append(data)
    return blobs


def _page_props(soup: BeautifulSoup) -> dict | None:
    for blob in _json_blobs(soup):
        props = blob.get("props")
        if isinstance(props, dict) and isinstance(props.get("pageProps"), dict):
            return props["pageProps"]
    return None


def _money(value) -> str | None:
    try:
        amount = float(value)
    except (TypeError, ValueError):
        return None
    if amount.is_integer():
        return f"₹{int(amount):,}"
    return f"₹{amount:,.2f}"


def _number(value) -> str | None:
    try:
        return f"{float(value):g}"
    except (TypeError, ValueError):
        return None


def _lock_in_text(lock_in) -> str:
    if not isinstance(lock_in, dict):
        return "No lock-in period."
    parts: list[str] = []
    for unit in ("years", "months", "days"):
        value = lock_in.get(unit)
        if value:
            label = unit[:-1] if value == 1 else unit
            parts.append(f"{value} {label}")
    if not parts:
        return "No lock-in period."
    return f"Lock-in period: {', '.join(parts)}."


def _manager_names(mf: dict) -> str | None:
    names: list[str] = []
    for entry in mf.get("fund_manager_details") or []:
        name = _clean(entry.get("person_name", "")) if isinstance(entry, dict) else ""
        if name and name not in names:
            names.append(name)
    return ", ".join(names) if names else None


def _scheme_blocks(mf: dict) -> list[Block]:
    """Build high-signal attribute blocks from `mfServerSideData`."""
    blocks: list[Block] = []

    expense = _number(mf.get("expense_ratio"))
    if expense:
        blocks.append(Block("Expense ratio", f"Expense ratio: {expense}% for the Direct plan."))

    exit_load = _clean(mf.get("exit_load") or "")
    if not exit_load:
        # Some schemes (e.g. ELSS with a lock-in) carry "Nil" only in `analysis`.
        for entry in mf.get("analysis") or []:
            if isinstance(entry, dict) and entry.get("analysis_subject") == "exit_load":
                exit_load = _clean(entry.get("analysis_data") or entry.get("analysis_desc") or "")
                break
    if exit_load:
        if not exit_load.lower().startswith("exit load"):
            exit_load = f"Exit load: {exit_load}"
        if not exit_load.endswith("."):
            exit_load += "."
        blocks.append(Block("Exit load", exit_load))

    min_sip = _money(mf.get("min_sip_investment"))
    if min_sip:
        blocks.append(Block("Minimum SIP", f"Minimum SIP investment: {min_sip}."))

    min_investment = _money(mf.get("min_investment_amount"))
    if min_investment:
        blocks.append(Block("Minimum investment", f"Minimum lump-sum investment: {min_investment}."))

    blocks.append(Block("Lock-in period", _lock_in_text(mf.get("lock_in"))))

    risk = _clean(mf.get("nfo_risk") or "")
    if risk:
        # Some pages store "Moderately High Riskometer"; keep just the level.
        risk = re.sub(r"\s+(riskometer|risk)$", "", risk, flags=re.I).strip()
        blocks.append(Block("Riskometer", f"Riskometer: {risk} risk."))

    benchmark_name = _clean(mf.get("benchmark_name") or "")
    benchmark = _clean(mf.get("benchmark") or "")
    if benchmark_name or benchmark:
        detail = benchmark_name or benchmark
        if benchmark and benchmark_name and benchmark != benchmark_name:
            detail = f"{benchmark_name} ({benchmark})"
        blocks.append(Block("Benchmark", f"Benchmark: {detail}."))

    nav = _number(mf.get("nav"))
    nav_date = _clean(mf.get("nav_date") or "")
    if nav:
        suffix = f" as of {nav_date}" if nav_date else ""
        blocks.append(Block("NAV", f"NAV: ₹{nav}{suffix}."))

    aum = _money(mf.get("aum"))
    if aum:
        blocks.append(Block("AUM", f"AUM (fund size): {aum} crore."))

    details: list[str] = []
    for label, key in (
        ("Fund house", "fund_house"),
        ("Category", "category"),
        ("Sub-category", "sub_category"),
        ("Plan", "plan_type"),
        ("Option", "scheme_type"),
        ("Launch date", "launch_date"),
        ("Registrar", "registrar_agent"),
    ):
        value = _clean(mf.get(key) or "")
        if value:
            if key == "launch_date" and "T" in value:
                value = value.split("T", 1)[0]
            details.append(f"{label}: {value}")
    managers = _manager_names(mf)
    if managers:
        details.append(f"Fund manager: {managers}")
    if details:
        blocks.append(Block("Fund details", "; ".join(details) + "."))

    description = _clean(mf.get("description") or "")
    if description:
        blocks.append(Block("Fund description", description))

    return blocks


def _amc_blocks(page_props: dict) -> list[Block]:
    """AMC page: `amcMainPageData` carries HTML prose in `contentList`."""
    blocks: list[Block] = []
    for item in page_props.get("amcMainPageData") or []:
        if not isinstance(item, dict):
            continue
        for entry in item.get("contentList") or []:
            if not isinstance(entry, dict):
                continue
            heading = _clean(entry.get("title") or "HDFC Mutual Fund")
            text = _clean(_strip_html(entry.get("content") or ""))
            if text:
                blocks.append(Block(heading, text))
    return blocks


def _faq_blocks(soup: BeautifulSoup) -> list[Block]:
    """FAQPage JSON-LD gives clean question/answer pairs."""
    blocks: list[Block] = []
    for script in soup.find_all("script", type="application/ld+json"):
        raw = script.string or script.get_text()
        if not raw:
            continue
        try:
            data = json.loads(raw)
        except (json.JSONDecodeError, ValueError):
            continue
        if not isinstance(data, dict) or data.get("@type") != "FAQPage":
            continue
        for entry in data.get("mainEntity") or []:
            if not isinstance(entry, dict):
                continue
            question = _clean(entry.get("name") or "")
            answer = entry.get("acceptedAnswer") or {}
            text = _clean(_strip_html(answer.get("text") or ""))
            if question and text:
                blocks.append(Block(question, text))
    return blocks


def _dom_blocks(soup: BeautifulSoup, page: SourcePage) -> list[Block]:
    """Fallback: heading-aware walk of visible page text (implementation.md §4.4)."""
    for tag in soup(DROP_TAGS):
        tag.decompose()

    root = soup.find("main") or soup.body or soup
    blocks: list[Block] = []
    current_heading = "Overview"

    for el in root.find_all(["h1", "h2", "h3", "h4", "p", "li", "td", "th", "span"]):
        text = _clean(el.get_text(" "))
        if not text or len(text) < 3 or JUNK_PATTERNS.search(text):
            continue
        if el.name in {"h1", "h2", "h3", "h4"}:
            current_heading = text
            continue
        if el.name == "span" and el.find_parent(["p", "li", "td"]):
            continue
        blocks.append(Block(current_heading, text))
    return blocks


def _dedupe(blocks: list[Block]) -> list[Block]:
    seen: set[str] = set()
    out: list[Block] = []
    for block in blocks:
        key = block.text.lower()[:400]
        if len(block.text) < MIN_TEXT_LEN or key in seen:
            continue
        seen.add(key)
        out.append(block)
    return out


def _merge_consecutive(blocks: list[Block]) -> list[Block]:
    """Collapse consecutive blocks sharing a heading; keeps FAQ entries separate."""
    merged: list[Block] = []
    for block in blocks:
        if merged and merged[-1].heading == block.heading:
            merged[-1].text = f"{merged[-1].text} {block.text}"
        else:
            merged.append(Block(block.heading, block.text))
    return merged


def _title(soup: BeautifulSoup, page: SourcePage) -> str:
    if soup.title and soup.title.get_text(strip=True):
        return _clean(soup.title.get_text())
    for meta in soup.find_all("meta"):
        if meta.get("property") == "og:title" and meta.get("content"):
            return _clean(meta["content"])
    return page.title


def extract(page: SourcePage, html_path: Path) -> CleanDocument:
    soup = BeautifulSoup(html_path.read_text(encoding="utf-8"), "lxml")

    blocks: list[Block] = []
    props = _page_props(soup)
    if props:
        if isinstance(props.get("mfServerSideData"), dict):
            blocks.extend(_scheme_blocks(props["mfServerSideData"]))
        if props.get("amcMainPageData"):
            blocks.extend(_amc_blocks(props))

    blocks.extend(_faq_blocks(soup))

    # Structured extraction failed or was thin -> fall back to the DOM.
    if len(blocks) < 3:
        print(f"[extract] {page.slug}: structured data thin, falling back to DOM")
        blocks = _dom_blocks(soup, page)

    blocks = _merge_consecutive(_dedupe(blocks))
    return CleanDocument(
        slug=page.slug,
        url=page.url,
        title=_title(soup, page),
        blocks=blocks,
    )


def extract_all() -> list[CleanDocument]:
    docs: list[CleanDocument] = []
    EXTRACTED_DIR.mkdir(parents=True, exist_ok=True)

    for page in ALLOWLIST:
        raw = Path("data/raw") / f"{page.slug}.html"
        if not raw.exists():
            raise FileNotFoundError(f"missing raw HTML: {raw} (run `python -m ingest.loader` first)")

        doc = extract(page, raw)
        (EXTRACTED_DIR / f"{page.slug}.json").write_text(
            json.dumps(doc.to_dict(), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        print(f"[extract] {page.slug}: {len(doc.blocks)} blocks")
        docs.append(doc)

    return docs


if __name__ == "__main__":
    extract_all()
