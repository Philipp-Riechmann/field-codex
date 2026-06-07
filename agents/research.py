#!/usr/bin/env python3
"""
research.py — Research Agent discovery/stage helper
=====================================================
Token-efficient helper script for the Research Agent pipeline.
All mechanical I/O (API queries, dedup, ranking) lives here;
the LLM agent (haiku) does only abstract-based classification.

Editor-orchestrated flow:
  Phase 1  discover   → candidates.json + candidates-slice.json  (this script)
  Phase 2  classify   → decisions array                          (agent)
  Phase 3  manifest   → review/*.html review page                (this script)
  Phase 4  stage      → raw + sidecar                            (this script)

Usage:
  python agents/research.py discover --config config/sources.yaml \\
      --leads research/leads.yaml --wiki wiki/ --out candidates.json
  python agents/research.py discover --query "example domain-specific query" \\
      --config config/sources.yaml --wiki wiki/ --out candidates.json
  python agents/research.py manifest --decisions decisions.json \\
      --candidates candidates.json --out review/research-manifest.html
  python agents/research.py stage --decisions decisions.json \\
      --candidates candidates.json --config config/sources.yaml \\
      --inbox inbox/candidates/
  python agents/research.py cache-drops --decisions decisions.json \\
      --candidates candidates.json --cache research/drop-cache.json
  python agents/research.py update-queue --decisions decisions.json \\
      --candidates candidates.json --config config/sources.yaml \\
      --wiki wiki/ --inbox inbox/candidates/

Exit codes: 0 ok / 1 nothing-found-or-soft-fail / 2 script error.
Dependencies: stdlib + PyYAML. No requests, no new pip install.
"""

import argparse
import html
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

# ── Reuse helpers from validate.py (same directory) ──────────────────────────
sys.path.insert(0, os.path.dirname(__file__))
import validate as V  # load_yaml, load_frontmatter, flatten_taxonomy, collect_wiki_pages

import yaml  # PyYAML — project dependency


# ═══════════════════════════════════════════════════════════════════════════════
# Constants
# ═══════════════════════════════════════════════════════════════════════════════

PROJECT_ROOT = Path(__file__).parent.parent


def _load_project():
    """Read the project identity (name + slug) from config/project.yaml — the
    single source of truth for the tool's name (see tools/rename.py). Falls back
    to the shipped defaults if the file is missing or unreadable."""
    path = PROJECT_ROOT / "config" / "project.yaml"
    try:
        import yaml
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except Exception:
        data = {}
    return (data.get("name") or "FieldCodex"), (data.get("slug") or "field-codex")


PROJECT_NAME, PROJECT_SLUG = _load_project()
# Placeholder default — the real contact address is read from config at run time
# (apis.crossref.mailto in sources.yaml). The "polite pool" of Crossref/OpenAlex
# just wants a reachable email; keep personal addresses out of the source.
MAILTO = "your-email@example.com"
# UA product token must be space-free; the display name may gain spaces on rename.
UA = f"{PROJECT_NAME.replace(' ', '')}/1.0 (mailto:{MAILTO})"


def _apply_mailto(config):
    """Override module-level MAILTO/UA from config (apis.crossref.mailto).

    Read at request time by every _get/_post call site, so mutating the globals
    before any API call is issued is sufficient. Ignores the shipped placeholder.
    """
    global MAILTO, UA
    email = ((config.get("apis") or {}).get("crossref") or {}).get("mailto")
    if email and "example.com" not in email:
        MAILTO = email
        UA = f"{PROJECT_NAME.replace(' ', '')}/1.0 (mailto:{MAILTO})"

OPENALEX_BASE = "https://api.openalex.org/works"
CROSSREF_BASE = "https://api.crossref.org/works"
SS_BATCH_URL  = "https://api.semanticscholar.org/graph/v1/paper/batch"
ARXIV_BASE    = "https://export.arxiv.org/api/query"

SS_BATCH_MAX  = 80   # DOIs per Semantic Scholar batch
DEFAULT_SLICE = 25   # candidates sent to agent for classification
DEFAULT_TAIL  = 100  # proxy-only tail rows in manifest
JATS_TAG      = re.compile(r"<[^>]+>")
STOP_WORDS    = frozenset({
    "and", "or", "not", "the", "a", "an", "in", "of", "for",
    "with", "on", "at", "to", "from", "by", "is", "be", "its",
})

# ── Fallback defaults (overridden by sources.yaml ranking: / trust_proxies:) ─

DEFAULT_RANKING = {
    "weights": {
        "keyword_match": 0.25,
        "impact": 0.30,
        "recency": 0.15,
        "venue_quality": 0.15,
        "source_type_prior": 0.15,
    },
    "lead_priority_floor": True,
    "impact_normalization": {"citations_per_year_cap": 20.0},
    "recency_halflife_days": 1825,   # 5 years
    "source_type_prior_map": {
        "paper": 0.8, "patent": 0.5, "standard": 0.9,
        "book": 0.6, "report": 0.4, "datasheet": 0.3, "webpage": 0.2,
    },
}

# Trust config (citation threshold + venue whitelist) is read from sources.yaml,
# the single source of truth. There is no embedded fallback whitelist on purpose:
# a partial hardcoded copy silently diverges from sources.yaml and downgrades
# venues it omits (H-1). cmd_discover fails loudly if the whitelist is absent.


# ═══════════════════════════════════════════════════════════════════════════════
# HTTP helpers
# ═══════════════════════════════════════════════════════════════════════════════

def _get(url, params=None, timeout=25):
    """GET → parsed JSON or None on error."""
    if params:
        url = url + "?" + urllib.parse.urlencode(params, quote_via=urllib.parse.quote)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as exc:
        print(f"  [WARN] GET {url[:90]}… → {exc}", file=sys.stderr)
        return None


def _post_json(url, payload, timeout=30):
    """POST JSON body → parsed JSON or None on error."""
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url, data=body,
        headers={"User-Agent": UA, "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as exc:
        print(f"  [WARN] POST {url[:90]}… → {exc}", file=sys.stderr)
        return None


MAX_DOWNLOAD_BYTES = 50 * 1024 * 1024  # 50 MB hard cap per downloaded file (H-5)


class _HttpsOnlyRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Reject redirects whose target is not https (H-4 scheme-downgrade guard).

    Without this, an https candidate URL could 30x-redirect to file://, ftp://,
    or an internal http:// host and the default opener would follow it.
    """
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urllib.parse.urlparse(newurl).scheme.lower() != "https":
            raise urllib.error.HTTPError(
                newurl, code,
                f"refused non-https redirect → {newurl[:80]}", headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


# Opener that only ever speaks https (initial scheme checked below; redirects
# validated by the handler above). The default FileHandler/FTPHandler are thus
# never reachable from a downloaded candidate URL.
_HTTPS_OPENER = urllib.request.build_opener(_HttpsOnlyRedirectHandler)


def _download_file(url, dest, timeout=60):
    """Download an https:// file to dest path, size-capped. Returns True on success.

    Safety: only https:// URLs are fetched (H-4 — rejects file://, ftp://, and
    internal-network schemes a discovered candidate could smuggle in, including via
    redirect), and the body is streamed with a hard size cap (H-5).
    """
    scheme = urllib.parse.urlparse(url).scheme.lower()
    if scheme != "https":
        print(f"  [WARN] Refusing non-https download ({scheme or 'no-scheme'}): "
              f"{url[:80]}…", file=sys.stderr)
        return False
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with _HTTPS_OPENER.open(req, timeout=timeout) as resp:
            # Up-front reject when the server declares an oversized body.
            declared = resp.headers.get("Content-Length")
            cap_mb = MAX_DOWNLOAD_BYTES // (1024 * 1024)
            if declared and declared.isdigit() and int(declared) > MAX_DOWNLOAD_BYTES:
                print(f"  [WARN] Download too large "
                      f"({int(declared) // (1024 * 1024)} MB > {cap_mb} MB cap): "
                      f"{url[:80]}…", file=sys.stderr)
                return False
            dest.parent.mkdir(parents=True, exist_ok=True)
            total, oversized = 0, False
            with open(dest, "wb") as f:
                while True:
                    chunk = resp.read(8192)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > MAX_DOWNLOAD_BYTES:
                        oversized = True  # no/under-declared Content-Length
                        break
                    f.write(chunk)
            if oversized:
                print(f"  [WARN] Download exceeded {cap_mb} MB cap, aborting: "
                      f"{url[:80]}…", file=sys.stderr)
                dest.unlink(missing_ok=True)
                return False
        return True
    except Exception as exc:
        print(f"  [WARN] Download {url[:80]}… → {exc}", file=sys.stderr)
        return False


# ═══════════════════════════════════════════════════════════════════════════════
# OpenAlex client
# ═══════════════════════════════════════════════════════════════════════════════

_OA_SELECT = (
    "id,doi,title,abstract_inverted_index,authorships,"
    "publication_year,primary_location,cited_by_count,open_access,type"
)


def _oa_title_search(phrase, max_results=200):
    """Cursor-paginate OpenAlex with title.search filter.
    Phase 0 validated: domain-specific multi-word phrases give high precision.
    """
    records, cursor = [], "*"
    per_page = min(max_results, 100)
    while len(records) < max_results:
        data = _get(OPENALEX_BASE, {
            "filter": f"title.search:{phrase}",
            "select": _OA_SELECT,
            "per-page": per_page,
            "cursor": cursor,
            "mailto": MAILTO,
        })
        if not data:
            break
        batch = data.get("results") or []
        if not batch:
            break
        records.extend(batch)
        cursor = (data.get("meta") or {}).get("next_cursor")
        if not cursor or len(records) >= max_results:
            break
        time.sleep(0.12)
    return records[:max_results]


def _decode_oa_abstract(inv):
    """Reconstruct abstract from OpenAlex inverted index."""
    if not inv:
        return None
    pos_word = {}
    for word, positions in inv.items():
        for pos in positions:
            pos_word[pos] = word
    return " ".join(pos_word[i] for i in sorted(pos_word)) if pos_word else None


def _parse_oa(raw, feed_name):
    """Normalize one OpenAlex work into a candidate record."""
    doi = (raw.get("doi") or "").replace("https://doi.org/", "").lower().strip()
    abstract = _decode_oa_abstract(raw.get("abstract_inverted_index"))
    oa_block = raw.get("open_access") or {}
    oa_url = oa_block.get("oa_url")
    loc = raw.get("primary_location") or {}
    src = loc.get("source") or {}
    work_type = raw.get("type") or ""
    authors = [
        (a.get("author") or {}).get("display_name", "")
        for a in (raw.get("authorships") or [])[:6]
        if (a.get("author") or {}).get("display_name")
    ]
    return {
        "doi": doi,
        "title": raw.get("title") or "",
        "abstract": abstract,
        "year": raw.get("publication_year"),
        "venue": src.get("display_name") or "",
        "authors": authors,
        "citation_count": raw.get("cited_by_count") or 0,
        "influential_citation_count": None,
        "oa_pdf_available": bool(oa_url),
        "oa_pdf_url": oa_url,
        "is_preprint": work_type == "preprint",
        "source_api": "openalex",
        "surfaced_by": {"feed": feed_name},
    }


# ═══════════════════════════════════════════════════════════════════════════════
# Crossref client
# ═══════════════════════════════════════════════════════════════════════════════

def _cr_query(query, max_results=100, since_date=None):
    """Offset-paginate Crossref keyword search. Optional from-pub-date filter."""
    records, offset = [], 0
    rows = min(max_results, 100)
    while len(records) < max_results:
        params = {
            "query": query,
            "rows": rows,
            "offset": offset,
            "mailto": MAILTO,
        }
        if since_date:
            params["filter"] = f"from-pub-date:{since_date}"
        data = _get(CROSSREF_BASE, params)
        if not data:
            break
        items = (data.get("message") or {}).get("items") or []
        if not items:
            break
        records.extend(items)
        offset += len(items)
        if len(items) < rows:
            break
        time.sleep(0.15)
    return records[:max_results]


def _parse_cr(raw, feed_name):
    """Normalize one Crossref item into a candidate record."""
    doi = (raw.get("DOI") or "").lower().strip()
    titles = raw.get("title") or []
    abstract = raw.get("abstract")
    if abstract:
        abstract = JATS_TAG.sub("", abstract).strip()
    pub = raw.get("published") or {}
    parts = (pub.get("date-parts") or [[]])[0]
    year = parts[0] if parts else None
    venues = raw.get("container-title") or []
    links = raw.get("link") or []
    oa_url = next(
        (lk.get("URL") for lk in links
         if "pdf" in (lk.get("content-type") or "").lower()), None
    )
    cr_type = raw.get("type", "")
    authors = [
        " ".join(filter(None, [a.get("given"), a.get("family")]))
        for a in (raw.get("author") or [])[:6]
    ]
    return {
        "doi": doi,
        "title": titles[0] if titles else "",
        "abstract": abstract,
        "year": year,
        "venue": venues[0] if venues else "",
        "authors": [a for a in authors if a],
        "citation_count": raw.get("is-referenced-by-count") or 0,
        "influential_citation_count": None,
        "oa_pdf_available": bool(oa_url),
        "oa_pdf_url": oa_url,
        "is_preprint": cr_type == "posted-content",
        "source_api": "crossref",
        "surfaced_by": {"feed": feed_name},
    }


# ═══════════════════════════════════════════════════════════════════════════════
# Semantic Scholar enrichment
# ═══════════════════════════════════════════════════════════════════════════════

_SS_FIELDS = "externalIds,influentialCitationCount,abstract,openAccessPdf"


def _enrich_ss(dois):
    """Batch-enrich DOIs via Semantic Scholar.
    Returns doi (lower) → {influential_citation_count, abstract, oa_pdf_url}.
    """
    results = {}
    for i in range(0, len(dois), SS_BATCH_MAX):
        batch = dois[i:i + SS_BATCH_MAX]
        data = _post_json(
            f"{SS_BATCH_URL}?fields={_SS_FIELDS}",
            {"ids": [f"DOI:{d}" for d in batch]},
        )
        for item in (data or []):
            if not item:
                continue
            ext = item.get("externalIds") or {}
            doi = (ext.get("DOI") or "").lower().strip()
            if not doi:
                continue
            oa = item.get("openAccessPdf") or {}
            results[doi] = {
                "influential_citation_count": item.get("influentialCitationCount"),
                "abstract": item.get("abstract"),
                "oa_pdf_url": oa.get("url"),
            }
        if i + SS_BATCH_MAX < len(dois):
            time.sleep(1.2)  # SS rate limit without API key
    return results


# ═══════════════════════════════════════════════════════════════════════════════
# arXiv client
# ═══════════════════════════════════════════════════════════════════════════════

def _query_arxiv(phrases, max_results=50):
    """Query arXiv search API via Atom XML. Searches title for phrases."""
    if not phrases:
        return []
    search_parts = [f'ti:"{p}"' for p in phrases[:4]]
    search_query = " OR ".join(search_parts)
    params = urllib.parse.urlencode({
        "search_query": search_query,
        "start": 0,
        "max_results": max_results,
        "sortBy": "relevance",
    })
    url = f"{ARXIV_BASE}?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            xml_text = resp.read().decode("utf-8")
    except Exception as exc:
        print(f"  [WARN] arXiv query failed: {exc}", file=sys.stderr)
        return []

    ns = {"atom": "http://www.w3.org/2005/Atom",
          "arxiv": "http://arxiv.org/schemas/atom"}
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        print(f"  [WARN] arXiv XML parse error: {exc}", file=sys.stderr)
        return []

    records = []
    for entry in root.findall("atom:entry", ns):
        entry_id = entry.findtext("atom:id", "", ns) or ""
        arxiv_id = entry_id.rsplit("/abs/", 1)[-1] if "/abs/" in entry_id else ""
        if not arxiv_id:
            continue
        title = re.sub(r"\s+", " ",
                        (entry.findtext("atom:title", "", ns) or "").strip())
        abstract = (entry.findtext("atom:summary", "", ns) or "").strip()
        published = entry.findtext("atom:published", "", ns) or ""
        year = (int(published[:4])
                if len(published) >= 4 and published[:4].isdigit() else None)
        authors = [
            a.findtext("atom:name", "", ns)
            for a in entry.findall("atom:author", ns)
        ][:6]
        pdf_link = None
        for link in entry.findall("atom:link", ns):
            if link.get("title") == "pdf":
                pdf_link = link.get("href")
                break
        primary_cat = entry.find("arxiv:primary_category", ns)
        category = (primary_cat.get("term", "")
                    if primary_cat is not None else "")
        records.append({
            "doi": "",
            "arxiv_id": arxiv_id,
            "title": title,
            "abstract": abstract,
            "year": year,
            "venue": f"arXiv [{category}]" if category else "arXiv",
            "authors": [a for a in authors if a],
            "citation_count": 0,
            "influential_citation_count": None,
            "oa_pdf_available": bool(pdf_link),
            "oa_pdf_url": pdf_link,
            "is_preprint": True,
            "source_api": "arxiv",
        })
    return records


# ═══════════════════════════════════════════════════════════════════════════════
# PatentsView client (v1 — stub, graceful skip)
# ═══════════════════════════════════════════════════════════════════════════════

def _query_patentsview(phrases, max_results=50):
    """Query PatentsView API v1.  Stub — returns empty with a log message.
    PatentsView v1 uses a POST/JSON format that differs significantly from the
    old v0 query-string API.  Full implementation deferred.
    """
    print("  [INFO] PatentsView v1 query not yet implemented — skipping",
          file=sys.stderr)
    return []


# ═══════════════════════════════════════════════════════════════════════════════
# Cross-API merge
# ═══════════════════════════════════════════════════════════════════════════════

def _merge_records(oa_records, cr_records, arxiv_records, ss_data):
    """Merge records from all APIs by normalized DOI (or arXiv ID).
    OA wins on title/authors.  CR fills abstract gaps.  SS adds influential
    citations and abstract fallback.  arXiv records keyed by arxiv_id if no DOI.
    """
    by_doi = {}

    # OpenAlex first (preferred for title, authors, venue)
    for r in oa_records:
        if r["doi"]:
            by_doi[r["doi"]] = r

    # Crossref: merge into existing or add new
    for r in cr_records:
        doi = r["doi"]
        if not doi:
            continue
        if doi in by_doi:
            ex = by_doi[doi]
            if not ex.get("abstract") and r.get("abstract"):
                ex["abstract"] = r["abstract"]
            if not ex.get("venue") and r.get("venue"):
                ex["venue"] = r["venue"]
            if (r.get("citation_count") or 0) > (ex.get("citation_count") or 0):
                ex["citation_count"] = r["citation_count"]
            if not ex.get("oa_pdf_url") and r.get("oa_pdf_url"):
                ex["oa_pdf_url"] = r["oa_pdf_url"]
                ex["oa_pdf_available"] = True
        else:
            by_doi[doi] = r

    # arXiv: add if no DOI match
    by_arxiv = {}
    for r in arxiv_records:
        aid = r.get("arxiv_id", "")
        if not aid:
            continue
        if r.get("doi") and r["doi"] in by_doi:
            continue
        by_arxiv[aid] = r

    # Semantic Scholar enrichment
    for doi, enrichment in ss_data.items():
        if doi not in by_doi:
            continue
        c = by_doi[doi]
        if enrichment.get("influential_citation_count") is not None:
            c["influential_citation_count"] = enrichment["influential_citation_count"]
        if not c.get("abstract") and enrichment.get("abstract"):
            c["abstract"] = enrichment["abstract"]
        if not c.get("oa_pdf_url") and enrichment.get("oa_pdf_url"):
            c["oa_pdf_url"] = enrichment["oa_pdf_url"]
            c["oa_pdf_available"] = True

    return list(by_doi.values()) + list(by_arxiv.values())


# ═══════════════════════════════════════════════════════════════════════════════
# Dedup against wiki + inbox
# ═══════════════════════════════════════════════════════════════════════════════

def _normalize_title(title):
    """Strip non-alphanumeric, lowercase — for dedup comparison only."""
    return re.sub(r"[^a-z0-9]", "", (title or "").lower())


def _load_wiki_identifiers(wiki_dir):
    """Collect DOIs and normalized titles from wiki/sources/ for dedup.
    Reuses validate.py load_frontmatter.
    """
    ids = {"dois": set(), "titles": set()}
    sources_dir = Path(wiki_dir) / "sources"
    if not sources_dir.exists():
        return ids
    for md in sources_dir.glob("*.md"):
        try:
            fm, _ = V.load_frontmatter(str(md))
        except Exception:
            continue
        # Top-level doi field
        doi = (fm.get("doi") or "").lower().strip()
        if doi:
            ids["dois"].add(doi)
        # meta.source_url may contain a DOI
        meta = fm.get("meta") or {}
        src_url = meta.get("source_url") or ""
        if "doi.org/" in src_url.lower():
            ids["dois"].add(src_url.lower().split("doi.org/", 1)[-1].strip())
        # Normalized title
        title = fm.get("title") or ""
        if title:
            ids["titles"].add(_normalize_title(title))
    return ids


def _load_inbox_identifiers(inbox_dir):
    """Collect DOIs from unprocessed inbox/candidates/*.meta.yaml for dedup."""
    ids = {"dois": set(), "titles": set()}
    inbox = Path(inbox_dir)
    if not inbox.exists():
        return ids
    for meta_file in inbox.glob("*.meta.yaml"):
        try:
            data = V.load_yaml(str(meta_file))
        except Exception:
            continue
        src_url = (data.get("source_url") or "").lower().strip()
        if "doi.org/" in src_url:
            ids["dois"].add(src_url.split("doi.org/", 1)[-1].strip())
    return ids


def _dedup(candidates, wiki_ids, inbox_ids):
    """Remove candidates already in wiki or inbox.
    Returns (kept, skipped_count).
    """
    known_dois = wiki_ids["dois"] | inbox_ids.get("dois", set())
    known_titles = wiki_ids.get("titles", set())
    kept, skipped = [], 0
    for c in candidates:
        doi = (c.get("doi") or "").lower().strip()
        if doi and doi in known_dois:
            skipped += 1
            continue
        nt = _normalize_title(c.get("title", ""))
        # Only title-dedup if title is long enough to be meaningful
        if nt and len(nt) > 20 and nt in known_titles:
            skipped += 1
            continue
        kept.append(c)
    return kept, skipped


# ═══════════════════════════════════════════════════════════════════════════════
# Provisional trust
# ═══════════════════════════════════════════════════════════════════════════════

def _citations_per_year(record):
    """Citations ÷ years since publication (min 1 year)."""
    cit = record.get("citation_count") or 0
    year = record.get("year")
    if not year:
        return 0.0
    age = max(datetime.now().year - year, 1)
    return round(cit / age, 2)


def _provisional_trust(record, trust_cfg):
    """Deterministic trust_level from observable proxies.
    high = peer-reviewed journal with venue AND (cit/yr >= threshold OR whitelist)
    medium = preprint / conference / low-cite / patent
    Agent may override from abstract.
    """
    if record.get("source_api") == "patentsview":
        return "medium"
    if record.get("is_preprint"):
        return "medium"

    venue = (record.get("venue") or "").strip()
    cpy = record.get("citations_per_year", 0.0)
    threshold = trust_cfg.get("citation_per_year_threshold", 2.0)
    whitelist = trust_cfg.get("venue_whitelist", [])
    wl_lower = [v.lower() for v in whitelist]
    venue_lower = venue.lower()
    in_whitelist = any(wl in venue_lower for wl in wl_lower)

    if venue and (cpy >= threshold or in_whitelist):
        return "high"
    return "medium"


# ═══════════════════════════════════════════════════════════════════════════════
# Query extraction
# ═══════════════════════════════════════════════════════════════════════════════

def _extract_search_phrases(query_string):
    """Extract domain-specific phrases for OpenAlex title.search.
    Multi-word quoted phrases are highly effective (Phase 0 validated).
    Single words >= 12 chars (a long, specific technical term) are also specific enough.
    Returns up to 8 phrases.
    """
    all_quoted = re.findall(r'"([^"]+)"', query_string)
    multi = [p for p in all_quoted if len(p.split()) >= 2]
    long_singles = [p for p in all_quoted if len(p.split()) == 1 and len(p) >= 12]
    # Unquoted long words: only >= 14 chars to avoid generic 12-char terms
    # that match everything; a 14+ char single word is usually specific enough
    # to constrain a title search.  (Phase 0 lesson.)
    unquoted_longs = [
        w for w in re.findall(r"\b[a-zA-Z]\w{13,}\b", query_string)
        if w.lower() not in STOP_WORDS
        and w not in [p for p in all_quoted if len(p.split()) == 1]
    ]
    return list(dict.fromkeys(multi + long_singles + unquoted_longs))[:8]


def _key_terms(query):
    """Extract key terms for title/abstract matching (priority scoring).
    Includes quoted phrases and meaningful standalone words.
    """
    phrases = re.findall(r'"([^"]+)"', query)
    words = [w for w in re.findall(r"\b[a-zA-Z]\w+\b", query)
             if w.lower() not in STOP_WORDS and len(w) > 3]
    return list(dict.fromkeys(phrases + words))


def _cr_query_string(query):
    """Build a Crossref query string from a feed query.
    Crossref handles free-text well; use quoted phrases joined by space.
    """
    phrases = re.findall(r'"([^"]+)"', query)
    if phrases:
        return " ".join(phrases)
    words = [w for w in re.findall(r"\b[a-zA-Z]\w{3,}\b", query)
             if w.lower() not in STOP_WORDS]
    return " ".join(words[:8])


# ═══════════════════════════════════════════════════════════════════════════════
# Priority score
# ═══════════════════════════════════════════════════════════════════════════════

def _priority_score(record, key_terms, ranking_cfg, venue_wl_lower):
    """Weighted composite priority in [0,1].
    Features: keyword_match, impact (cit/yr), recency (half-life decay),
    venue_quality (whitelist), source_type_prior.
    Weights read from sources.yaml ranking: block.
    """
    w = ranking_cfg.get("weights", DEFAULT_RANKING["weights"])
    imp_cfg = ranking_cfg.get("impact_normalization",
                               DEFAULT_RANKING["impact_normalization"])
    halflife = ranking_cfg.get("recency_halflife_days",
                                DEFAULT_RANKING["recency_halflife_days"])
    stp_map = ranking_cfg.get("source_type_prior_map",
                               DEFAULT_RANKING["source_type_prior_map"])

    # ── keyword_match: fraction of key terms in title + abstract ──
    text = ((record.get("title") or "") + " "
            + (record.get("abstract") or "")).lower()
    if key_terms:
        hits = sum(1 for t in key_terms if t.lower() in text)
        kw = min(hits / len(key_terms), 1.0)
    else:
        kw = 0.0

    # ── impact: log-normalized citations per year ──
    cpy = record.get("citations_per_year", 0.0)
    cap = imp_cfg.get("citations_per_year_cap", 20.0)
    impact = math.log1p(min(cpy, cap)) / math.log1p(cap)

    # ── recency: exponential half-life decay ──
    year = record.get("year") or datetime.now().year
    age_days = max((datetime.now().year - year) * 365, 0)
    lam = math.log(2) / halflife if halflife > 0 else 0
    recency = math.exp(-lam * age_days)

    # ── venue_quality: 1.0 if in whitelist, 0.3 if empty, 0.5 otherwise ──
    venue = (record.get("venue") or "").lower()
    if not venue:
        vq = 0.3
    elif any(wl in venue for wl in venue_wl_lower):
        vq = 1.0
    else:
        vq = 0.5

    # ── source_type_prior ──
    if record.get("source_api") == "patentsview":
        stp = stp_map.get("patent", 0.5)
    elif record.get("is_preprint"):
        stp = stp_map.get("paper", 0.8) * 0.8
    else:
        stp = stp_map.get("paper", 0.8)

    score = (
        w.get("keyword_match", 0.25) * kw
        + w.get("impact", 0.30) * impact
        + w.get("recency", 0.15) * recency
        + w.get("venue_quality", 0.15) * vq
        + w.get("source_type_prior", 0.15) * stp
    )
    return round(score, 4)


# ═══════════════════════════════════════════════════════════════════════════════
# Per-topic allocation (model D)
# ═══════════════════════════════════════════════════════════════════════════════

# Default allocation config (overridden by sources.yaml allocation: block)
DEFAULT_ALLOCATION = {
    "floor": 0,
    "kappa": 0.25,
}


def _parse_focus_headings(focus_path):
    """Parse focus.md into structured heading data.
    Returns dict mapping scope_path → {priority, body, is_leaf}.
    Body = all non-heading text between this heading and the next.
    is_leaf = True if no child headings exist in focus.md.
    """
    headings = {}
    scope_stack = []  # [(level, name)]
    current_path = None
    # Capture the FULL heading text, not just the first token. focus.md headings
    # ARE scope_path segments, so a multi-word heading is normalized to a kebab
    # segment instead of being silently dropped (the old `\S+?` matched only
    # single tokens) — which would otherwise yield wrong/missing scope paths (H-3).
    heading_re = re.compile(r"^(#{2,4})\s+(.+?)\s*$")
    priority_re = re.compile(r"^Priority:\s*([\d.]+)")

    lines = Path(focus_path).read_text(encoding="utf-8").splitlines()

    for line in lines:
        hm = heading_re.match(line)
        if hm:
            level = len(hm.group(1))
            raw_name = hm.group(2).rstrip("/").strip()
            name = re.sub(r"\s+", "-", raw_name).lower()
            while scope_stack and scope_stack[-1][0] >= level:
                scope_stack.pop()
            scope_stack.append((level, name))
            current_path = "/".join(s[1] for s in scope_stack)
            headings[current_path] = {
                "priority": 1.0,
                "body_lines": [],
                "level": level,
            }
            continue
        pm = priority_re.match(line)
        if pm and current_path:
            headings[current_path]["priority"] = float(pm.group(1))
            continue
        if current_path and line.strip() and not line.startswith("---"):
            headings[current_path]["body_lines"].append(line)

    all_paths = set(headings.keys())
    result = {}
    for path, data in headings.items():
        is_leaf = not any(
            other.startswith(path + "/") for other in all_paths if other != path
        )
        result[path] = {
            "priority": data["priority"],
            "body": "\n".join(data["body_lines"]),
            "is_leaf": is_leaf,
        }
    return result


def _focus_priorities(focus_headings):
    """Extract scope_path → priority dict from parsed focus headings."""
    return {path: h["priority"] for path, h in focus_headings.items()}


def _get_topic_priority(topic, focus_priorities):
    """Walk up a scope_path to find the nearest priority from focus.md."""
    parts = topic.split("/")
    for i in range(len(parts), 0, -1):
        prefix = "/".join(parts[:i])
        if prefix in focus_priorities:
            return focus_priorities[prefix]
    return 1.0


def _extract_domain_terms(body_text):
    """Extract domain-specific search terms from focus.md body text.
    Prioritises: parenthetical synonyms, bullet items, hyphenated compounds,
    then individual long words.  Avoids mechanical bigrams that cross
    sentence boundaries.
    """
    if not body_text or not body_text.strip():
        return []

    terms = []
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", body_text)
    text = re.sub(r"\*([^*]+)\*", r"\1", text)

    for m in re.finditer(r"\w[\w\s-]*?\s*\(([^)]{2,40})\)", text):
        paren = m.group(1).strip()
        if not any(skip in paren.lower() for skip in
                   ("not ", "they ", "those ", "belongs", "see ", "filed ")):
            terms.append(paren)

    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("- ") and len(stripped) < 80:
            item = stripped[2:].strip().rstrip(".,:;")
            if len(item.split()) <= 5:
                terms.append(item)

    for h in re.findall(r"\b[a-zA-Z]+-[a-zA-Z]+(?:-[a-zA-Z]+)*\b", text):
        if len(h) >= 6:
            terms.append(h)

    for w in re.findall(r"\b[a-zA-Z]{6,}\b", text):
        if w.lower() not in STOP_WORDS:
            terms.append(w.lower())

    seen = set()
    unique = []
    for t in terms:
        key = t.lower().strip()
        if key not in seen and len(key) >= 3:
            unique.append(t)
            seen.add(key)
    return unique[:8]


def _auto_feed_from_focus(scope_path, body_text):
    """Generate a synthetic feed config from a focus.md heading + body text.
    Uses body-text domain terms for query context instead of generic path
    dehyphenation.  Falls back to root-level domain terms if body is empty.
    """
    parts = scope_path.split("/")
    leaf = parts[-1]
    core_words = leaf.replace("-", " ").split()
    singular = []
    for w in core_words:
        if w.endswith("s") and len(w) > 3 and not w.endswith("ss"):
            singular.append(w[:-1])
        else:
            singular.append(w)
    core = " ".join(singular)

    domain_terms = _extract_domain_terms(body_text)

    if domain_terms:
        context = " OR ".join(f'"{t}"' for t in domain_terms[:4])
    else:
        root = parts[0] if parts else ""
        # Fallback domain context — replace these with your project's root-level
        # domain terms once focus.md is populated.
        if root:
            context = '"technology" OR "engineering" OR "design"'
        else:
            context = '"technology"'

    query = f'"{core}" AND ({context})'

    return {
        "name": f"auto:{leaf}",
        "query": query,
        "apis": ["crossref", "openalex"],
        "scope_path": scope_path,
        "auto_generated": True,
    }


def _check_orphan_feeds(feeds, focus_headings):
    """Warn if a hand-crafted feed targets a scope_path with no focus.md heading."""
    focus_paths = set(focus_headings.keys())
    for feed in feeds:
        sp = feed.get("scope_path", "")
        if not sp:
            continue
        covered = any(sp == fp or sp.startswith(fp + "/") for fp in focus_paths)
        if not covered:
            print(f"  [WARN] Orphan feed '{feed['name']}': scope_path "
                  f"'{sp}' has no matching focus.md heading", file=sys.stderr)


def _relevance_score_to_r(rs):
    """Convert a wiki source's relevance_score {topic_fit, data_density, novelty}
    (each 1–3) into a scalar r_s in [0, 1] for saturation calculation."""
    if not rs:
        return 0.0
    tf = rs.get("topic_fit", 1)
    dd = rs.get("data_density", 1)
    nv = rs.get("novelty", 1)
    # Each 1–3, max composite = 9, normalize to [0, 1]
    return (tf + dd + nv) / 9.0


def _load_wiki_saturation(wiki_dir):
    """Load ingested quality per scope_path from wiki/sources/ frontmatter.
    Returns dict: scope_path → sum of r_s (normalized relevance_score).
    """
    saturation = {}
    sources_dir = Path(wiki_dir) / "sources"
    if not sources_dir.exists():
        return saturation
    for md in sources_dir.glob("*.md"):
        try:
            fm, _ = V.load_frontmatter(str(md))
        except Exception:
            continue
        meta = fm.get("meta") or {}
        scope = meta.get("scope_path", "")
        rs = fm.get("relevance_score")
        r_s = _relevance_score_to_r(rs)
        if scope:
            saturation[scope] = saturation.get(scope, 0.0) + r_s
        # Count secondary scope paths too (at half weight — they're secondary)
        for sp in (meta.get("secondary_scope_paths") or []):
            if sp:
                saturation[sp] = saturation.get(sp, 0.0) + r_s * 0.5
    return saturation


def _allocate_per_topic(candidates, budget, alloc_cfg, wiki_saturation,
                        topic_priorities):
    """Model D per-topic allocation.

    For each active topic t:
      corpus_t        = Σ priority over ALL candidates in t
      supply_quality_t = corpus_t  (pre-dedup, so = total discoverable quality)
      target_t        = priority_num · κ · corpus_t
      saturation_t    = ingested_q_t / target_t
      w_t             = priority_num · supply_quality_t · 1/(1 + saturation_t)
      slots_t         = floor + largest-remainder share of (B - floor·T)

    Returns (slice_list, tail_list) — slice sorted by priority desc.
    """
    floor = alloc_cfg.get("floor", DEFAULT_ALLOCATION["floor"])
    kappa = alloc_cfg.get("kappa", DEFAULT_ALLOCATION["kappa"])

    # Group candidates by topic
    by_topic = {}
    for c in candidates:
        t = c.get("topic", "")
        if not t:
            t = "__unassigned__"
        by_topic.setdefault(t, []).append(c)

    # Sort within each topic by priority desc
    for t in by_topic:
        by_topic[t].sort(key=lambda c: c.get("priority", 0), reverse=True)

    active_topics = list(by_topic.keys())
    T = len(active_topics)
    if T == 0:
        return [], []

    # Compute per-topic weights
    topic_weights = {}
    for t in active_topics:
        cands = by_topic[t]
        # corpus_t = sum of priority scores (proxy for total discoverable quality)
        corpus_t = sum(c.get("priority", 0) for c in cands)
        supply_quality_t = corpus_t

        # Numeric priority from focus.md (default 1.0)
        priority_num = topic_priorities.get(t, 1.0)

        # target_t: how much quality-mass counts as "mapped"
        target_t = priority_num * kappa * corpus_t if corpus_t > 0 else 1.0
        # ingested quality for this scope_path
        ingested_q_t = wiki_saturation.get(t, 0.0)
        saturation_t = ingested_q_t / target_t if target_t > 0 else 0.0

        w_t = priority_num * supply_quality_t * (1.0 / (1.0 + saturation_t))
        topic_weights[t] = {
            "w_t": w_t,
            "corpus_t": corpus_t,
            "target_t": target_t,
            "ingested_q_t": ingested_q_t,
            "saturation_t": saturation_t,
            "priority_num": priority_num,
            "count": len(cands),
        }

    # Allocate slots: floor + largest-remainder share of (B - floor·T)
    total_w = sum(tw["w_t"] for tw in topic_weights.values())
    distributable = max(budget - floor * T, 0)

    raw_shares = {}
    for t in active_topics:
        if total_w > 0:
            share = distributable * (topic_weights[t]["w_t"] / total_w)
        else:
            share = distributable / T
        raw_shares[t] = share

    # Largest-remainder allocation (Hamilton's method)
    int_parts = {t: int(raw_shares[t]) for t in active_topics}
    remainders = {t: raw_shares[t] - int_parts[t] for t in active_topics}
    slots = {t: floor + int_parts[t] for t in active_topics}
    leftover = distributable - sum(int_parts.values())
    # Give leftover slots to topics with largest remainders
    for t in sorted(active_topics, key=lambda t: remainders[t], reverse=True):
        if leftover <= 0:
            break
        slots[t] += 1
        leftover -= 1

    # Cap each topic's slots at available candidates
    for t in active_topics:
        slots[t] = min(slots[t], len(by_topic[t]))

    # Build slice and tail
    slice_list = []
    tail_list = []
    for t in active_topics:
        cands = by_topic[t]
        s = slots[t]
        slice_list.extend(cands[:s])
        tail_list.extend(cands[s:s + DEFAULT_TAIL // max(T, 1)])

    # Print allocation report
    print(f"\n[allocation] Budget={budget}, topics={T}, "
          f"floor={floor}, distributable={distributable}")
    for t in sorted(active_topics,
                    key=lambda t: topic_weights[t]["w_t"], reverse=True):
        tw = topic_weights[t]
        print(f"  {t}: w={tw['w_t']:.2f}  slots={slots[t]}/{tw['count']}  "
              f"sat={tw['saturation_t']:.2f}  "
              f"corpus={tw['corpus_t']:.2f}  "
              f"ingested={tw['ingested_q_t']:.2f}  "
              f"pri={tw['priority_num']:.1f}")

    # Sort slice by priority desc (across topics)
    slice_list.sort(key=lambda c: c.get("priority", 0), reverse=True)
    tail_list.sort(key=lambda c: c.get("priority", 0), reverse=True)
    tail_list = tail_list[:DEFAULT_TAIL]

    return slice_list, tail_list


# ═══════════════════════════════════════════════════════════════════════════════
# Lead helpers
# ═══════════════════════════════════════════════════════════════════════════════

def _lead_to_feed(lead):
    """Convert a research lead into a feed-like config dict."""
    entity = lead.get("entity", "")
    # Clean entity name: remove years, parentheticals, special chars
    clean = re.sub(r"\s*\([^)]*\)", "", entity)
    clean = re.sub(r"\b\d{4}\b", "", clean)
    clean = re.sub(r"[—–\-/]", " ", clean)
    clean = " ".join(clean.split()).strip()
    if not clean:
        return None
    # Skip entities that are too short/generic to produce useful API results.
    # These are better covered by standing feeds; lead queries for "F-Grid" or
    # "Gas Distributor" return thousands of off-topic results.
    meaningful = [w for w in clean.split()
                  if len(w) >= 3 and w.lower() not in STOP_WORDS]
    if len(meaningful) < 2:
        return None
    return {
        "name": f"lead:{entity[:40]}",
        "query": f'"{clean}"',
        "apis": ["crossref", "openalex"],
        "scope_path": lead.get("scope_path", ""),
        "is_lead": True,
        "lead_entity": entity,
    }


# ═══════════════════════════════════════════════════════════════════════════════
# Discover one feed / lead
# ═══════════════════════════════════════════════════════════════════════════════

def _discover_feed(feed_cfg, since_date=None):
    """Query APIs for one feed config.
    Returns list of normalized candidate records with surfaced_by + topic set.
    """
    name = feed_cfg["name"]
    query = feed_cfg["query"]
    apis = feed_cfg.get("apis", ["crossref", "openalex"])
    scope = feed_cfg.get("scope_path", "")
    is_lead = feed_cfg.get("is_lead", False)
    lead_entity = feed_cfg.get("lead_entity")
    is_auto = feed_cfg.get("auto_generated", False)
    oa_limit = 50 if is_auto else 150
    cr_limit = 50 if is_auto else 100

    search_phrases = _extract_search_phrases(query)
    cr_qs = _cr_query_string(query)

    print(f"\n[discover] {'Lead' if is_lead else 'Feed'}: {name}")
    if search_phrases:
        print(f"  OA title.search phrases: {search_phrases}")
    print(f"  Crossref query: {cr_qs!r}")

    oa_records, cr_records, arxiv_records = [], [], []

    # ── OpenAlex ──
    if "openalex" in apis and search_phrases:
        for phrase in search_phrases:
            print(f"    OpenAlex title.search:{phrase!r}", end=" … ", flush=True)
            raw = _oa_title_search(phrase, max_results=oa_limit)
            print(f"{len(raw)} hits")
            oa_records.extend(_parse_oa(r, name) for r in raw)
            time.sleep(0.12)

    # ── Crossref ──
    if "crossref" in apis and cr_qs:
        print(f"    Crossref …", end=" ", flush=True)
        raw = _cr_query(cr_qs, max_results=cr_limit, since_date=since_date)
        print(f"{len(raw)} hits")
        cr_records = [_parse_cr(r, name) for r in raw]

    # ── arXiv ──
    if "arxiv" in apis and search_phrases:
        print(f"    arXiv …", end=" ", flush=True)
        arxiv_records = _query_arxiv(search_phrases, max_results=50)
        print(f"{len(arxiv_records)} hits")

    # ── PatentsView ──
    if "patentsview" in apis and search_phrases:
        _query_patentsview(search_phrases)

    # ── Merge (pre-SS) ──
    merged = _merge_records(oa_records, cr_records, arxiv_records, {})
    print(f"  Merged (pre-SS): {len(merged)}")

    # ── Semantic Scholar enrichment ──
    dois = [c["doi"] for c in merged if c.get("doi")][:SS_BATCH_MAX]
    ss_data = {}
    if dois and "semantic_scholar" in apis:
        print(f"  Semantic Scholar: {len(dois)} DOIs …", end=" ", flush=True)
        ss_data = _enrich_ss(dois)
        print(f"{len(ss_data)} returned")
        merged = _merge_records(oa_records, cr_records, arxiv_records, ss_data)

    # ── Tag surfaced_by + topic ──
    # For leads, only tag candidates whose title actually contains the entity
    # terms. Broad Crossref queries return many off-topic results; tagging them
    # all as lead-surfaced would flood the budget.
    if is_lead and lead_entity:
        # Extract meaningful words from lead entity (drop short words)
        lead_words = [w.lower() for w in re.split(r"[\s\-/&,]+", lead_entity)
                      if len(w) >= 3 and w.lower() not in STOP_WORDS]
    else:
        lead_words = []

    for c in merged:
        c["surfaced_by"] = {"feed": name}
        if is_lead and lead_entity and lead_words:
            title_lower = (c.get("title") or "").lower()
            # Short entities (≤3 words): require ALL words in title
            # Longer entities: require ≥ 2/3 of words
            hits = sum(1 for w in lead_words if w in title_lower)
            n = len(lead_words)
            threshold = n if n <= 3 else math.ceil(n * 2 / 3)
            if hits >= threshold:
                c["surfaced_by"]["lead"] = lead_entity
        c["topic"] = scope

    print(f"  Total from {name}: {len(merged)}")
    return merged


# ═══════════════════════════════════════════════════════════════════════════════
# Ad-hoc query → feed config
# ═══════════════════════════════════════════════════════════════════════════════

def _query_to_feed(question, scope=""):
    """Convert a free-text research question into an ad-hoc feed config.
    Extracts quoted phrases if present; otherwise builds multi-word
    domain-specific search phrases from the question.
    """
    explicit = re.findall(r'"([^"]+)"', question)
    if explicit:
        query = " OR ".join(f'"{p}"' for p in explicit)
    else:
        words = [w for w in re.findall(r"\b[a-zA-Z]\w{2,}\b", question)
                 if w.lower() not in STOP_WORDS]
        bigrams = [f"{words[i]} {words[i+1]}" for i in range(len(words) - 1)]
        longs = [w for w in words if len(w) >= 12]
        terms = list(dict.fromkeys(bigrams + longs))[:6]
        if not terms and words:
            terms = words[:4]
        query = " OR ".join(f'"{t}"' for t in terms)

    return {
        "name": "on-demand",
        "query": query,
        "apis": ["crossref", "openalex", "semantic_scholar"],
        "scope_path": scope,
    }


# ═══════════════════════════════════════════════════════════════════════════════
# cmd_discover
# ═══════════════════════════════════════════════════════════════════════════════

def cmd_discover(args):
    """Build query set → query APIs → merge → dedup → rank → candidates.json."""
    config_path = Path(args.config)
    wiki_dir = Path(args.wiki)
    config = V.load_yaml(str(config_path))
    config_dir = config_path.parent
    _apply_mailto(config)

    # ── Load taxonomy → valid scope paths ──
    taxonomy = V.load_yaml(str(config_dir / "taxonomy.yaml"))
    valid_scope_paths = sorted(
        p for p in V.flatten_taxonomy(taxonomy) if not p.endswith("/")
    )

    # ── Load schema → enums for the run header ──
    schema = V.load_yaml(str(config_dir / "schema.yaml"))
    sf = schema.get("source_fields", {})
    enums = {
        "source_type": sf.get("source_type", {}).get("values", []),
        "trust_level": sf.get("trust_level", {}).get("values", []),
        "freshness_relevance": sf.get("freshness_relevance", {}).get("values", []),
        "privacy": sf.get("privacy", {}).get("values", []),
    }

    # ── Load ranking, trust & allocation config ──
    # sources.yaml is the single source of truth for trust config. Fail loudly
    # rather than fall back to a stale/empty whitelist — a missing whitelist would
    # silently downgrade trusted venues from high to medium (H-1).
    ranking_cfg = config.get("ranking", DEFAULT_RANKING)
    trust_cfg = config.get("trust_proxies") or {}
    alloc_cfg = config.get("allocation", DEFAULT_ALLOCATION)
    venue_wl = trust_cfg.get("venue_whitelist") or []
    if not venue_wl:
        sys.exit(
            f"[FATAL] {config_path} is missing trust_proxies.venue_whitelist — "
            f"refusing to run on stale/empty venue defaults (would silently "
            f"downgrade trusted venues to medium). Define the whitelist in sources.yaml."
        )
    venue_wl_lower = [v.lower() for v in venue_wl]

    # ── Load focus headings (scope definitions + priorities + body text) ──
    focus_headings = _parse_focus_headings(config_dir / "focus.md")
    focus_priorities = _focus_priorities(focus_headings)
    print(f"[init] Focus headings: {list(focus_headings.keys())}")

    # ── Build topic_priorities from focus headings + feed scope_paths ──
    topic_priorities = dict(focus_priorities)
    for f in (config.get("feeds") or []):
        sp = f.get("scope_path", "")
        if sp and sp not in topic_priorities:
            topic_priorities[sp] = _get_topic_priority(sp, focus_priorities)

    # ── Orphan feed check ──
    feeds_cfg_list = list(config.get("feeds") or [])
    _check_orphan_feeds(feeds_cfg_list, focus_headings)

    # ── Auto-feeds for uncovered leaf focus headings ──
    covered_scopes = {f.get("scope_path", "") for f in feeds_cfg_list}
    auto_feeds = []
    for path, heading in focus_headings.items():
        if not heading["is_leaf"]:
            continue
        has_feed = any(
            cs == path or cs.startswith(path + "/")
            for cs in covered_scopes if cs
        )
        if not has_feed:
            auto_feeds.append(_auto_feed_from_focus(path, heading["body"]))
    if auto_feeds:
        print(f"[init] Auto-feeds for {len(auto_feeds)} uncovered focus headings:")
        for af in auto_feeds:
            print(f"  {af['name']}: {af['query']}")

    # ── Wiki saturation (ingested quality per scope_path) ──
    wiki_saturation = _load_wiki_saturation(wiki_dir)

    # ── Dedup identifiers ──
    wiki_ids = _load_wiki_identifiers(wiki_dir)
    inbox_dir = wiki_dir.parent / "inbox" / "candidates"
    inbox_ids = _load_inbox_identifiers(inbox_dir)

    # ── Drop cache ──
    drop_cache_path = PROJECT_ROOT / "research" / "drop-cache.json"
    drop_cache_dois = set()
    if not getattr(args, "ignore_drop_cache", False) and drop_cache_path.exists():
        try:
            drop_cache = json.loads(drop_cache_path.read_text(encoding="utf-8"))
            drop_cache_dois = {e["doi"] for e in drop_cache if e.get("doi")}
            print(f"[init] Drop cache: {len(drop_cache_dois)} previously rejected DOIs")
        except Exception:
            pass
    print(f"[init] Wiki DOIs: {len(wiki_ids['dois'])}, "
          f"wiki titles: {len(wiki_ids['titles'])}, "
          f"inbox DOIs: {len(inbox_ids.get('dois', set()))}")

    # ── Defaults ──
    defaults = config.get("defaults", {})
    limit = args.limit or defaults.get("max_candidates_per_sweep", DEFAULT_SLICE)
    since_date = args.since  # None in on-demand/deep-harvest mode

    # ── Build query set ──
    feeds_cfg = {f["name"]: f for f in (config.get("feeds") or [])}
    all_candidates = []
    feed_summaries = []

    if args.query:
        # On-demand mode: single ad-hoc feed, bypass standing feeds + leads
        feed = _query_to_feed(args.query, args.scope or "")
        print(f"[init] On-demand query → {feed['query']}")
        candidates = _discover_feed(feed, since_date)
        all_candidates.extend(candidates)
        feed_summaries.append({
            "feed": "on-demand", "query": args.query,
            "raw_hits": len(candidates),
        })
    else:
        # Standing feeds
        print(f"[init] Available feeds: {list(feeds_cfg)}")
        for name, fcfg in feeds_cfg.items():
            candidates = _discover_feed(fcfg, since_date)
            all_candidates.extend(candidates)
            feed_summaries.append({"feed": name, "raw_hits": len(candidates)})

        # Auto-generated feeds for uncovered taxonomy leaves
        for afeed in auto_feeds:
            candidates = _discover_feed(afeed, since_date)
            all_candidates.extend(candidates)
            feed_summaries.append({
                "feed": afeed["name"], "raw_hits": len(candidates),
                "auto_generated": True,
            })

        # Lead-driven queries
        if args.leads:
            leads_path = Path(args.leads)
            if leads_path.exists():
                leads_data = V.load_yaml(str(leads_path))
                if isinstance(leads_data, list):
                    open_leads = [l for l in leads_data
                                  if l.get("status") == "open"]
                    print(f"[init] Open leads: {len(open_leads)}")
                    for lead in open_leads[:20]:  # cap API calls
                        lead_feed = _lead_to_feed(lead)
                        if lead_feed:
                            cands = _discover_feed(lead_feed, since_date)
                            all_candidates.extend(cands)
                            feed_summaries.append({
                                "feed": lead_feed["name"],
                                "raw_hits": len(cands),
                                "is_lead": True,
                            })

    # ── Cross-feed dedup by DOI (preserve lead tags) + drop cache ──
    seen_dois = {}   # doi → record (for lead-tag transfer)
    unique = []
    drop_cache_hits = 0
    for c in all_candidates:
        doi = (c.get("doi") or "").strip()
        if doi and doi in drop_cache_dois:
            drop_cache_hits += 1
            continue
        if doi:
            if doi in seen_dois:
                # Transfer lead tag to the kept record if applicable
                existing = seen_dois[doi]
                c_lead = c.get("surfaced_by", {}).get("lead")
                if c_lead and not existing.get("surfaced_by", {}).get("lead"):
                    existing["surfaced_by"]["lead"] = c_lead
                continue
            seen_dois[doi] = c
        unique.append(c)
    cross_feed_dupes = len(all_candidates) - len(unique) - drop_cache_hits
    all_candidates = unique

    # ── Dedup against wiki + inbox ──
    all_candidates, wiki_dupes = _dedup(all_candidates, wiki_ids, inbox_ids)
    print(f"\n[dedup] Cross-feed: {cross_feed_dupes}, drop-cache: {drop_cache_hits}, "
          f"wiki/inbox: {wiki_dupes}, remaining: {len(all_candidates)}")

    # ── Compute derived fields ──
    for c in all_candidates:
        c["citations_per_year"] = _citations_per_year(c)
        c["provisional_trust_level"] = _provisional_trust(c, trust_cfg)

    # ── Priority score ──
    if args.query:
        kt = _key_terms(args.query)
    else:
        kt = []
        for f in (config.get("feeds") or []):
            kt.extend(_key_terms(f.get("query", "")))
        kt = list(dict.fromkeys(kt))

    for c in all_candidates:
        c["priority"] = _priority_score(c, kt, ranking_cfg, venue_wl_lower)

    # ── Sort by priority descending ──
    all_candidates.sort(key=lambda c: c["priority"], reverse=True)

    # ── Per-topic allocation (model D) ──
    # Lead-surfaced candidates get a priority floor (they rank high and naturally
    # get allocated slots) but participate in normal allocation — they do NOT
    # bypass the budget. This prevents lead query noise from flooding the slice.
    lead_floor = 0.55  # minimum priority for lead-matching candidates
    n_lead_boosted = 0
    for c in all_candidates:
        if c.get("surfaced_by", {}).get("lead"):
            if c.get("priority", 0) < lead_floor:
                c["priority"] = lead_floor
                n_lead_boosted += 1
    if n_lead_boosted:
        # Re-sort after priority floor boost
        all_candidates.sort(key=lambda c: c["priority"], reverse=True)
        print(f"[leads] Boosted {n_lead_boosted} lead candidates "
              f"to priority floor {lead_floor}")

    # Run all candidates through per-topic allocation
    if all_candidates and limit > 0:
        slice_list, tail_list = _allocate_per_topic(
            all_candidates, limit, alloc_cfg, wiki_saturation,
            topic_priorities)
    else:
        slice_list, tail_list = [], []

    # ── Assign tmp_ids ──
    for i, c in enumerate(slice_list):
        c["tmp_id"] = f"c{i + 1:02d}"
    for i, c in enumerate(tail_list):
        c["tmp_id"] = f"t{i + 1:03d}"

    # ── Finalize records: add identifier + source_url ──
    def _finalize(c):
        doi = c.get("doi") or ""
        arxiv_id = c.get("arxiv_id", "")
        if doi:
            c["identifier"] = {"type": "doi", "value": doi}
            c["source_url"] = f"https://doi.org/{doi}"
        elif arxiv_id:
            c["identifier"] = {"type": "arxiv", "value": arxiv_id}
            c["source_url"] = f"https://arxiv.org/abs/{arxiv_id}"
        else:
            c["identifier"] = {"type": "unknown", "value": ""}
            c["source_url"] = ""

    for c in slice_list + tail_list:
        _finalize(c)

    # ── Emit candidates.json ──
    total_found = sum(s.get("raw_hits", 0) for s in feed_summaries)
    run_header = {
        "mode": "on-demand" if args.query else "sweep",
        "generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "found": total_found,
        "skipped_duplicates": wiki_dupes + cross_feed_dupes,
        "returned": len(slice_list),
        "valid_scope_paths": valid_scope_paths,
        "enum": enums,
        "feeds_worked": feed_summaries,
    }
    output = {
        "run": run_header,
        "candidates": slice_list,
        "tail": tail_list,
    }

    out_path = Path(args.out)
    out_path.write_text(
        json.dumps(output, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    # Slim slice-only file for the agent. The proxy-only tail (~100 records) is for
    # the manifest/script and is never classified, so keep it out of the agent's
    # context (~30k tokens/run saved, H-6). Script steps (stage, update-queue,
    # manifest) read the full candidates.json below.
    slice_path = out_path.with_name(out_path.stem + "-slice" + out_path.suffix)
    slice_path.write_text(
        json.dumps({"run": run_header, "candidates": slice_list},
                   indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"\n[done] {out_path}  (full: slice + tail, for script/manifest)")
    print(f"       {slice_path}  (slice only, for the agent)")
    print(f"       Slice (to classify): {len(slice_list)}")
    print(f"       Tail  (proxy-only):  {len(tail_list)}")
    return 0 if slice_list else 1


# ═══════════════════════════════════════════════════════════════════════════════
# Stage helpers
# ═══════════════════════════════════════════════════════════════════════════════

def _generate_slug(record):
    """Generate a source slug matching wiki/sources/ naming convention.
    Papers: <first-author-last><year>-<short-topic>
    """
    authors = record.get("authors") or []
    year = record.get("year") or ""
    title = record.get("title") or ""

    # First author's last name — strip non-ASCII after normalizing Unicode
    import unicodedata
    if authors:
        parts = authors[0].split()
        raw = parts[-1] if parts else ""
        # Normalize: decompose accented chars so base letter survives stripping
        normalized = unicodedata.normalize("NFKD", raw)
        name = re.sub(r"[^a-z]", "", normalized.lower())
    else:
        name = ""
    if not name:
        # Non-Latin script (Cyrillic, Chinese, etc.): fall back to DOI suffix
        doi = (record.get("doi") or record.get("identifier", {}).get("value") or "")
        doi_part = re.sub(r"[^a-z0-9]", "", doi.split("/")[-1].lower())[:12]
        name = doi_part or "unknown"

    # Short topic from title: first 3-4 meaningful words
    words = [w.lower() for w in re.findall(r"\b[a-zA-Z]{3,}\b", title)
             if w.lower() not in STOP_WORDS][:4]
    topic = "-".join(words) if words else "untitled"

    return f"{name}{year}-{topic}"


def _write_sidecar(record, decision, slug, inbox_dir, project_id):
    """Write <slug>.meta.yaml sidecar in handoff format
    (matches config/templates/meta-sidecar.yaml).
    """
    meta = decision.get("research_metadata", {})
    rel = decision.get("relevance_estimate", {})

    # Build notes string
    triage_str = (
        f"triage: topic_fit~{rel.get('topic_fit', '?')}, "
        f"data_density~{rel.get('data_density', '?')} (abstract only), "
        f"novelty~{rel.get('novelty', '?')}"
    )
    notes_parts = []
    feed = record.get("surfaced_by", {}).get("feed", "")
    lead = record.get("surfaced_by", {}).get("lead")
    if feed:
        notes_parts.append(f"Surfaced by feed '{feed}'.")
    if lead:
        notes_parts.append(f"Addresses lead: {lead}.")
    oa = record.get("oa_pdf_available", False)
    notes_parts.append("Full text retrieved (OA PDF)." if oa
                        else "Paywalled — manual retrieval needed.")
    notes_parts.append(triage_str)
    if decision.get("notes"):
        notes_parts.append(decision["notes"])

    sidecar = {
        "file_path": f"inbox/candidates/{slug}.pdf",
        "research_metadata": {
            "source_type": meta.get("source_type", "paper"),
            "trust_level": meta.get("trust_level", "medium"),
            "freshness_relevance": meta.get("freshness_relevance", "durable"),
            "privacy": meta.get("privacy", "public"),
            "scope_path": meta.get("scope_path", ""),
            "secondary_scope_paths": meta.get("secondary_scope_paths", []),
        },
        "ingestion_tier_override": decision.get("ingestion_tier_override"),
        "source_url": record.get("source_url") or "",
        "retrieval_date": datetime.now().strftime("%Y-%m-%d"),
        "project_id": project_id,
        "notes": " ".join(notes_parts),
    }

    path = Path(inbox_dir) / f"{slug}.meta.yaml"
    with open(path, "w", encoding="utf-8") as f:
        yaml.dump(sidecar, f, default_flow_style=False, allow_unicode=True,
                  sort_keys=False)
    return path


# ═══════════════════════════════════════════════════════════════════════════════
# cmd_stage
# ═══════════════════════════════════════════════════════════════════════════════

def cmd_stage(args):
    """For each 'stage' decision: download OA PDF → write raw + sidecar.
    No OA PDF → skip, add to inaccessible[].
    """
    decisions = json.loads(Path(args.decisions).read_text(encoding="utf-8"))
    cand_data = json.loads(Path(args.candidates).read_text(encoding="utf-8"))
    config = V.load_yaml(args.config)
    inbox_dir = Path(args.inbox)
    inbox_dir.mkdir(parents=True, exist_ok=True)
    project_id = config.get("project_id", PROJECT_SLUG)

    # Build lookup: tmp_id → candidate record
    cands = cand_data.get("candidates", []) + cand_data.get("tail", [])
    by_id = {c["tmp_id"]: c for c in cands}

    staged, inaccessible, failed = [], [], []

    for dec in decisions:
        if dec.get("decision") != "stage":
            continue
        tid = dec["tmp_id"]
        record = by_id.get(tid, {})
        if not record:
            print(f"  [WARN] No candidate record for {tid}", file=sys.stderr)
            failed.append({"tmp_id": tid, "reason": "no candidate record"})
            continue

        title = record.get("title", "unknown")
        oa_url = record.get("oa_pdf_url")

        if not oa_url:
            # Write sidecar now so the metadata is ready when the user
            # manually drops the PDF into inbox/candidates/.
            slug = _generate_slug(record)
            sidecar_path = _write_sidecar(record, dec, slug, inbox_dir, project_id)
            inaccessible.append({
                "tmp_id": tid,
                "title": title[:80],
                "source_url": record.get("source_url", ""),
                "slug": slug,
                "sidecar": sidecar_path.name,
                "reason": "no OA PDF URL — manual retrieval needed",
            })
            continue

        slug = _generate_slug(record)
        dest = inbox_dir / f"{slug}.pdf"

        print(f"  Downloading {tid} → {slug}.pdf …", end=" ", flush=True)
        if _download_file(oa_url, dest):
            sidecar_path = _write_sidecar(
                record, dec, slug, inbox_dir, project_id)
            print(f"OK + {sidecar_path.name}")
            staged.append({"tmp_id": tid, "slug": slug, "path": str(dest)})
        else:
            print("FAILED")
            # Still write the sidecar — metadata is ready, PDF needs manual fetch
            sidecar_path = _write_sidecar(record, dec, slug, inbox_dir, project_id)
            failed.append({
                "tmp_id": tid, "title": title[:80],
                "slug": slug, "sidecar": sidecar_path.name,
                "oa_url": oa_url,
                "reason": "download failed — sidecar written, fetch PDF manually",
            })

    report = {
        "staged": staged,
        "inaccessible": inaccessible,
        "failed": failed,
        "summary": (f"Staged {len(staged)}, "
                    f"inaccessible {len(inaccessible)}, "
                    f"failed {len(failed)}"),
    }
    print(f"\n[stage] {report['summary']}")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if staged else 1


# ═══════════════════════════════════════════════════════════════════════════════
# Manifest renderer — HTML review page (wired to the `manifest` CLI subcommand)
# ═══════════════════════════════════════════════════════════════════════════════

_MANIFEST_CSS = """
:root{color-scheme:light;--fg:#1a1a1a;--muted:#555;--line:#ddd;--bg:#f4f4f6;--link:#0b5cad}
*{box-sizing:border-box}
body{font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;
  background:#ffffff;color:var(--fg);max-width:920px;margin:0 auto;padding:1.5rem;
  line-height:1.5}
header{border-bottom:2px solid var(--line);margin-bottom:1rem}
h1{margin:0 0 .25rem}
h2{margin:1.5rem 0 .5rem;font-size:1.15rem;border-bottom:1px solid var(--line);
  padding-bottom:.25rem}
h2.inline{display:inline;border:none;font-size:1.02rem}
.meta,.counts{color:var(--muted);margin:.15rem 0;font-size:.9rem}
.hint{background:var(--bg);border:1px solid var(--line);border-radius:6px;
  padding:.5rem .75rem;font-size:.9rem;margin-top:.5rem}
.n{color:var(--muted);font-weight:normal;font-size:.85rem}
article{border:1px solid var(--line);border-radius:8px;padding:.6rem .8rem;
  margin:.5rem 0;background:#ffffff}
.title{font-weight:600;font-size:1rem}
.title a{color:var(--link);text-decoration:none}
.title a:hover{text-decoration:underline}
.rank{color:var(--muted);font-weight:normal}
.byline{color:var(--muted);font-size:.9rem;margin:.2rem 0}
.stats{font-size:.85rem;margin:.2rem 0}
.links{font-size:.9rem;margin:.25rem 0}
.links a,details a,td a{color:var(--link)}
.notes{font-size:.85rem;color:#444;margin-top:.25rem;font-style:italic}
.abstract{font-size:.9rem;color:#333;margin:.4rem 0}
details summary{cursor:pointer}
.badge{display:inline-block;font-size:.72rem;padding:.05rem .4rem;border-radius:10px;
  background:#eee;color:#333;vertical-align:middle;margin-left:.2rem}
.badge.oa{background:#d6f5d6;color:#1a6b1a}
.badge.paywall{background:#f3e2c7;color:#7a5200}
.badge.warn{background:#f8d2d2;color:#9b1c1c}
.trust-high{background:#cfe8cf;color:#1a6b1a}
.trust-medium{background:#fdf0c8;color:#7a5e00}
.trust-low{background:#f0d8d8;color:#8a2a2a}
table{border-collapse:collapse;width:100%;font-size:.85rem;margin:.5rem 0}
th,td{border:1px solid var(--line);padding:.3rem .5rem;text-align:left;
  vertical-align:top}
th{background:var(--bg)}
"""


def _esc(x):
    """HTML-escape any value — source-derived text (titles, abstracts, notes) is
    untrusted (trust boundary)."""
    return html.escape("" if x is None else str(x))


def _manifest_src_url(rec):
    """Best clickable source URL for a record, or None. Only http(s) is allowed —
    an untrusted source_url must never become a javascript:/data: href."""
    url = rec.get("source_url") or ""
    if not url:
        doi = rec.get("doi") or ""
        if doi:
            url = f"https://doi.org/{doi}"
    return url if re.match(r"^https?://", url, re.I) else None


def render_manifest(decisions, tail, run_info, out_path):
    """Render a self-contained HTML review page from agent decisions + proxy-only
    tail. Grouped by topic (scope_path); staged papers sorted by relevance x impact.
    Every paper carries a clickable source link plus the metadata gathered for it,
    so the human can follow the link and decide what to download.

    decisions: list of dicts with decision/tmp_id/research_metadata/
               relevance_estimate/_record (original candidate data).
    tail:      list of proxy-only candidate records.
    run_info:  dict (single run header) or list of feed summaries.
    out_path:  Path to write the .html review page.
    """
    ts = datetime.now().strftime("%Y-%m-%d %H:%M")
    staged = [d for d in decisions if d.get("decision") == "stage"]
    dropped = [d for d in decisions if d.get("decision") == "drop"]

    # Group staged by scope_path
    by_topic = {}
    for d in staged:
        sp = (d.get("research_metadata") or {}).get("scope_path",
                                                      "uncategorized")
        by_topic.setdefault(sp, []).append(d)

    # Sort within each topic by relevance x impact blend
    def _rel_blend(d):
        rel = d.get("relevance_estimate") or {}
        rec = d.get("_record") or {}
        r = (rel.get("topic_fit", 1) + rel.get("data_density", 1)
             + rel.get("novelty", 1))
        cpy = rec.get("citations_per_year", 0)
        return r * (1 + math.log1p(cpy))
    for topic_list in by_topic.values():
        topic_list.sort(key=_rel_blend, reverse=True)

    # Build run summary line
    if isinstance(run_info, list):
        feeds = ", ".join(s.get("feed", "?") for s in run_info)
        total = sum(s.get("raw_hits", 0) for s in run_info)
    elif isinstance(run_info, dict):
        feeds_worked = run_info.get("feeds_worked", [])
        feeds = ", ".join(s.get("feed", "?") for s in feeds_worked)
        total = run_info.get("found", 0)
    else:
        feeds, total = "?", 0

    def _authors(rec):
        a = rec.get("authors") or []
        if not a:
            return ""
        return ", ".join(a[:3]) + (" et al." if len(a) > 3 else "")

    H = [
        "<!DOCTYPE html>",
        "<html lang='en'><head><meta charset='utf-8'>",
        "<meta name='viewport' content='width=device-width, initial-scale=1'>",
        f"<title>Candidate sources — {_esc(ts)}</title>",
        f"<style>{_MANIFEST_CSS}</style>",
        "</head><body>",
        "<header>",
        "<h1>Candidate sources</h1>",
        f"<p class='meta'>Generated {_esc(ts)} · Feeds: {_esc(feeds)}</p>",
        f"<p class='counts'>Discovered ~{_esc(total)} · "
        f"Classified {len(decisions)} · Staged {len(staged)} · "
        f"Dropped {len(dropped)} · Proxy-only tail {len(tail)}</p>",
        "<p class='hint'>Follow each title link to the source, then download the "
        "PDFs you want into <code>inbox/candidates/</code>. The AI's trust and "
        "relevance values are hints, not decisions — to exclude a paper, set its "
        "<code>decision</code> to <code>drop</code> in <code>decisions.json</code> "
        "before staging.</p>",
        "</header>",
    ]

    # ── Staged candidates grouped by topic ──
    for topic in sorted(by_topic):
        H.append(f"<section><h2>{_esc(topic)} "
                 f"<span class='n'>({len(by_topic[topic])})</span></h2>")
        for i, d in enumerate(by_topic[topic], 1):
            rec = d.get("_record") or {}
            rel = d.get("relevance_estimate") or {}
            meta = d.get("research_metadata") or {}
            url = _manifest_src_url(rec)
            title = _esc(rec.get("title") or "(untitled)")
            title_html = (f"<a href='{_esc(url)}' target='_blank' "
                          f"rel='noopener noreferrer'>{title}</a>") if url else title

            badges = []
            if meta.get("source_type"):
                badges.append(f"<span class='badge'>{_esc(meta['source_type'])}</span>")
            if meta.get("trust_level"):
                badges.append(f"<span class='badge trust-{_esc(meta['trust_level'])}'>"
                              f"{_esc(meta['trust_level'])}</span>")
            badges.append("<span class='badge oa'>OA</span>"
                          if rec.get("oa_pdf_available")
                          else "<span class='badge paywall'>paywalled</span>")
            if d.get("attacker_controllable"):
                badges.append("<span class='badge warn'>human-gate</span>")

            H.append("<article>")
            H.append(f"<div class='title'><span class='rank'>{i}.</span> "
                     f"{title_html} {''.join(badges)}</div>")

            byline = " · ".join(x for x in [
                _esc(_authors(rec)), _esc(rec.get("venue") or ""),
                _esc(rec.get("year") or "")] if x)
            if byline:
                H.append(f"<div class='byline'>{byline}</div>")

            cc = rec.get("citation_count", 0) or 0
            cpy = rec.get("citations_per_year", 0) or 0
            stats = [f"cites: {cc} ({cpy:.1f}/yr)",
                     f"relevance fit/data/novelty: {rel.get('topic_fit', '?')}/"
                     f"{rel.get('data_density', '?')}/{rel.get('novelty', '?')}"]
            if rec.get("influential_citation_count"):
                stats.insert(1, f"influential: {rec['influential_citation_count']}")
            sec = meta.get("secondary_scope_paths") or []
            if sec:
                stats.append("secondary: " + _esc(", ".join(sec)))
            sb = rec.get("surfaced_by") or {}
            if sb.get("feed"):
                stats.append("feed: " + _esc(sb["feed"]))
            if sb.get("lead"):
                stats.append("lead: " + _esc(sb["lead"]))
            H.append("<div class='stats'>" + " · ".join(stats) + "</div>")

            links = []
            if url:
                links.append(f"<a href='{_esc(url)}' target='_blank' "
                             f"rel='noopener noreferrer'>source</a>")
            oa_url = rec.get("oa_pdf_url") or ""
            if re.match(r"^https?://", oa_url, re.I):
                links.append(f"<a href='{_esc(oa_url)}' target='_blank' "
                             f"rel='noopener noreferrer'>PDF (OA)</a>")
            if links:
                H.append("<div class='links'>" + " · ".join(links) + "</div>")

            if rec.get("abstract"):
                H.append("<details><summary>Abstract</summary>"
                         f"<p class='abstract'>{_esc(rec['abstract'])}</p></details>")
            if d.get("notes"):
                H.append(f"<div class='notes'>{_esc(d['notes'])}</div>")
            H.append("</article>")
        H.append("</section>")

    # ── Dropped (collapsed) ──
    if dropped:
        H.append("<section><details><summary><h2 class='inline'>Dropped "
                 f"({len(dropped)})</h2></summary><table>"
                 "<tr><th>Title</th><th>Reason</th></tr>")
        for d in dropped:
            rec = d.get("_record") or {}
            H.append(f"<tr><td>{_esc(rec.get('title') or '')}</td>"
                     f"<td>{_esc(d.get('reason') or '')}</td></tr>")
        H.append("</table></details></section>")

    # ── Proxy-only tail (collapsed) ──
    if tail:
        H.append("<section><details><summary><h2 class='inline'>Proxy-only tail "
                 f"({len(tail)}) — not classified, promote by hand</h2></summary>"
                 "<table><tr><th>Title</th><th>Year</th><th>Cit/yr</th>"
                 "<th>OA</th><th>Priority</th></tr>")
        for c in tail:
            url = _manifest_src_url(c)
            title = _esc(c.get("title") or "")
            title_html = (f"<a href='{_esc(url)}' target='_blank' "
                          f"rel='noopener noreferrer'>{title}</a>") if url else title
            cpy = c.get("citations_per_year", 0) or 0
            oa = "Y" if c.get("oa_pdf_available") else "—"
            H.append(f"<tr><td>{title_html}</td><td>{_esc(c.get('year') or '')}</td>"
                     f"<td>{cpy:.1f}</td><td>{oa}</td>"
                     f"<td>{c.get('priority', 0):.3f}</td></tr>")
        H.append("</table></details></section>")

    H.append("</body></html>")

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(H), encoding="utf-8")
    print(f"\n[manifest] Written → {out_path}  "
          f"({len(staged)} staged, {len(dropped)} dropped, {len(tail)} tail)")


# ═══════════════════════════════════════════════════════════════════════════════
# cmd_manifest
# ═══════════════════════════════════════════════════════════════════════════════

def cmd_manifest(args):
    """Join agent decisions with candidates.json → render the HTML review page.

    The agent's decisions.json carries only tmp_id + classification; the candidate
    records (title, authors, venue, citations, abstract, URLs) live in
    candidates.json. Join them by tmp_id, then render.
    """
    decisions = json.loads(Path(args.decisions).read_text(encoding="utf-8"))
    cand_data = json.loads(Path(args.candidates).read_text(encoding="utf-8"))
    cands = cand_data.get("candidates", []) + cand_data.get("tail", [])
    by_id = {c["tmp_id"]: c for c in cands}
    for dec in decisions:
        dec["_record"] = by_id.get(dec.get("tmp_id", ""), {})
    render_manifest(decisions, cand_data.get("tail", []),
                    cand_data.get("run", {}), Path(args.out))
    return 0


# ═══════════════════════════════════════════════════════════════════════════════
# cmd_cache_drops
# ═══════════════════════════════════════════════════════════════════════════════

def cmd_cache_drops(args):
    """Persist dropped DOIs from decisions.json into research/drop-cache.json."""
    decisions = json.loads(Path(args.decisions).read_text(encoding="utf-8"))
    cand_data = json.loads(Path(args.candidates).read_text(encoding="utf-8"))
    cache_path = Path(args.cache)

    # Build DOI lookup from candidates
    cands = cand_data.get("candidates", []) + cand_data.get("tail", [])
    by_id = {c["tmp_id"]: c for c in cands}

    # Load existing cache
    existing = []
    existing_dois = set()
    if cache_path.exists():
        try:
            existing = json.loads(cache_path.read_text(encoding="utf-8"))
            existing_dois = {e["doi"] for e in existing if e.get("doi")}
        except Exception:
            pass

    # Add new drops
    today = datetime.now().strftime("%Y-%m-%d")
    added = 0
    for dec in decisions:
        if dec.get("decision") != "drop":
            continue
        record = by_id.get(dec.get("tmp_id", ""), {})
        doi = (record.get("doi") or "").strip()
        if not doi or doi in existing_dois:
            continue
        existing.append({
            "doi": doi,
            "dropped_date": today,
            "reason": dec.get("reason", ""),
        })
        existing_dois.add(doi)
        added += 1

    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(
        json.dumps(existing, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"[cache-drops] Added {added} new drops, "
          f"total cache: {len(existing)} DOIs → {cache_path}")
    return 0


# ═══════════════════════════════════════════════════════════════════════════════
# cmd_update_queue
# ═══════════════════════════════════════════════════════════════════════════════

def cmd_update_queue(args):
    """Merge newly staged candidates into inbox/candidates/queue.yaml.

    Ranking: relevance × priority × 1/(1+saturation).
    Accumulates across runs — already-ingested items are removed.
    """
    decisions = json.loads(Path(args.decisions).read_text(encoding="utf-8"))
    cand_data = json.loads(Path(args.candidates).read_text(encoding="utf-8"))
    config = V.load_yaml(args.config)
    config_dir = Path(args.config).parent
    wiki_dir = Path(args.wiki)
    inbox_dir = Path(args.inbox)
    queue_path = inbox_dir / "queue.yaml"

    # Load focus priorities + wiki saturation + kappa for ranking.
    # kappa is read from sources.yaml (same source as _allocate_per_topic) so queue
    # re-ranking and discovery allocation stay in sync — no hardcoded copy (H-2).
    focus_priorities = _focus_priorities(_parse_focus_headings(config_dir / "focus.md"))
    wiki_saturation = _load_wiki_saturation(wiki_dir)
    alloc_cfg = config.get("allocation", DEFAULT_ALLOCATION)
    kappa = alloc_cfg.get("kappa", DEFAULT_ALLOCATION["kappa"])

    # Build lookup: tmp_id → candidate record
    cands = cand_data.get("candidates", []) + cand_data.get("tail", [])
    by_id = {c["tmp_id"]: c for c in cands}

    # Collect newly staged items
    new_entries = []
    for dec in decisions:
        if dec.get("decision") != "stage":
            continue
        record = by_id.get(dec.get("tmp_id", ""), {})
        meta = dec.get("research_metadata", {})
        rel = dec.get("relevance_estimate", {})
        scope = meta.get("scope_path", "")
        slug = _generate_slug(record) if record else dec.get("tmp_id", "")

        relevance = (rel.get("topic_fit", 1) + rel.get("data_density", 1)
                     + rel.get("novelty", 1)) / 9.0
        priority = _get_topic_priority(scope, focus_priorities)
        saturation = wiki_saturation.get(scope, 0.0)
        target = priority * kappa * sum(
            c.get("priority", 0) for c in cands if c.get("topic") == scope
        )
        sat_ratio = saturation / target if target > 0 else 0.0
        rank_score = relevance * priority * (1.0 / (1.0 + sat_ratio))

        new_entries.append({
            "slug": slug,
            "title": (record.get("title") or "")[:100],
            "scope_path": scope,
            "source_url": record.get("source_url", ""),
            "rank_score": round(rank_score, 4),
            "relevance": round(relevance, 3),
            "priority": priority,
            "saturation": round(sat_ratio, 3),
            "oa_pdf": bool(record.get("oa_pdf_available")),
            "added_date": datetime.now().strftime("%Y-%m-%d"),
        })

    # Load existing queue
    existing = []
    if queue_path.exists():
        try:
            existing = V.load_yaml(str(queue_path)) or []
        except Exception:
            pass

    # Merge: skip duplicates by slug
    existing_slugs = {e["slug"] for e in existing}
    for entry in new_entries:
        if entry["slug"] not in existing_slugs:
            existing.append(entry)
            existing_slugs.add(entry["slug"])

    # Remove items already ingested into wiki
    wiki_ids = _load_wiki_identifiers(wiki_dir)
    wiki_titles_lower = {t.lower() for t in wiki_ids.get("titles", set())}
    before = len(existing)
    existing = [e for e in existing
                if e.get("title", "").lower()[:60] not in wiki_titles_lower]
    removed = before - len(existing)

    # Re-rank (saturation may have changed since items were added)
    for e in existing:
        scope = e.get("scope_path", "")
        pri = _get_topic_priority(scope, focus_priorities)
        sat = wiki_saturation.get(scope, 0.0)
        target = pri * kappa * 10.0  # approximate corpus
        sat_ratio = sat / target if target > 0 else 0.0
        e["rank_score"] = round(
            e.get("relevance", 0.5) * pri * (1.0 / (1.0 + sat_ratio)), 4)
        e["priority"] = pri
        e["saturation"] = round(sat_ratio, 3)

    existing.sort(key=lambda e: e.get("rank_score", 0), reverse=True)

    queue_path.parent.mkdir(parents=True, exist_ok=True)
    with open(queue_path, "w", encoding="utf-8") as f:
        yaml.dump(existing, f, default_flow_style=False, allow_unicode=True,
                  sort_keys=False)

    print(f"[update-queue] Added {len(new_entries)} new, removed {removed} ingested, "
          f"total queue: {len(existing)} → {queue_path}")
    return 0


# ═══════════════════════════════════════════════════════════════════════════════
# CLI
# ═══════════════════════════════════════════════════════════════════════════════

def main():
    # Force UTF-8 on Windows
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")

    p = argparse.ArgumentParser(
        description="Research Agent discovery/stage helper",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    # ── discover ──
    disc = sub.add_parser("discover",
                          help="Query APIs → rank → candidates.json")
    disc.add_argument("--config", required=True,
                      help="Path to sources.yaml")
    disc.add_argument("--leads", default=None,
                      help="Path to research/leads.yaml")
    disc.add_argument("--wiki", required=True,
                      help="Path to wiki/ directory")
    disc.add_argument("--out", default="candidates.json",
                      help="Output candidates.json path")
    disc.add_argument("--query", default=None,
                      help="On-demand: free-text research question "
                           "(bypasses feeds + leads)")
    disc.add_argument("--scope", default="",
                      help="scope_path hint for on-demand query results")
    disc.add_argument("--since", default=None,
                      help="Override lookback: YYYY-MM-DD from-pub-date")
    disc.add_argument("--limit", type=int, default=None,
                      help="Override max_candidates_per_sweep (slice size)")
    disc.add_argument("--ignore-drop-cache", action="store_true",
                      help="Bypass the drop cache for this run")

    # ── stage ──
    stg = sub.add_parser("stage",
                         help="Download OA PDFs + write sidecars")
    stg.add_argument("--decisions", required=True,
                     help="Path to decisions.json (agent output)")
    stg.add_argument("--candidates", required=True,
                     help="Path to candidates.json (discover output)")
    stg.add_argument("--config", required=True,
                     help="Path to sources.yaml")
    stg.add_argument("--inbox", default="inbox/candidates/",
                     help="Inbox directory for raw files + sidecars")

    # ── cache-drops ──
    cd = sub.add_parser("cache-drops",
                        help="Persist dropped DOIs to drop cache")
    cd.add_argument("--decisions", required=True,
                    help="Path to decisions.json (agent output)")
    cd.add_argument("--candidates", required=True,
                    help="Path to candidates.json (discover output)")
    cd.add_argument("--cache", default="research/drop-cache.json",
                    help="Path to drop cache file")

    # ── update-queue ──
    uq = sub.add_parser("update-queue",
                        help="Merge staged candidates into inbox queue")
    uq.add_argument("--decisions", required=True,
                    help="Path to decisions.json (agent output)")
    uq.add_argument("--candidates", required=True,
                    help="Path to candidates.json (discover output)")
    uq.add_argument("--config", required=True,
                    help="Path to sources.yaml")
    uq.add_argument("--wiki", required=True,
                    help="Path to wiki/ directory")
    uq.add_argument("--inbox", default="inbox/candidates/",
                    help="Inbox directory (queue.yaml written here)")

    # ── manifest ──
    mf = sub.add_parser("manifest",
                        help="Render the HTML review page from decisions + candidates")
    mf.add_argument("--decisions", required=True,
                    help="Path to decisions.json (agent output)")
    mf.add_argument("--candidates", required=True,
                    help="Path to candidates.json (discover output, full file)")
    mf.add_argument("--out", required=True,
                    help="Output .html path (e.g. review/research-manifest-<date>.html)")

    args = p.parse_args()
    dispatch = {
        "discover": cmd_discover,
        "stage": cmd_stage,
        "manifest": cmd_manifest,
        "cache-drops": cmd_cache_drops,
        "update-queue": cmd_update_queue,
    }
    exit_code = dispatch[args.cmd](args)
    sys.exit(exit_code or 0)


if __name__ == "__main__":
    main()
