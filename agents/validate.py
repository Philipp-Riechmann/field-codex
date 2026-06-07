#!/usr/bin/env python3
"""
validate.py — Programmatic structural validation for wiki pages and pipeline artifacts.

Used as a gate between pipeline steps. Checks are mechanical (parseable, not semantic).
Semantic checks (content quality, interpretive claims, proportionality) remain in the
Reviewer agent — they require LLM judgment.

Usage:
    python validate.py --level extraction --file extraction.yaml
    python validate.py --level plan --file plan.yaml --config-dir config/
    python validate.py --level page --file wiki/sources/slug.md --config-dir config/
    python validate.py --level entities --dir wiki/ --plan plan.yaml --config-dir config/
    python validate.py --level full --dir wiki/ --config-dir config/

Exit codes:
    0 — all checks passed
    1 — validation errors found (details in stdout JSON)
    2 — script error (bad arguments, missing files)
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    # Fall back to basic YAML parsing if PyYAML not installed
    yaml = None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def load_yaml(path: str) -> dict:
    """Load a YAML file. Uses PyYAML if available, otherwise basic parsing."""
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()
    if yaml:
        return yaml.safe_load(content) or {}
    else:
        # Minimal fallback — won't handle complex YAML but covers simple cases
        raise RuntimeError("PyYAML is required. Install with: pip install pyyaml")


def load_frontmatter(path: str) -> tuple[dict, str]:
    """Extract YAML frontmatter and body from a markdown file.
    Returns (frontmatter_dict, body_string).
    """
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()

    if not content.startswith("---"):
        return {}, content

    # Find closing ---
    end = content.find("\n---", 3)
    if end == -1:
        return {}, content

    fm_text = content[4:end]  # skip opening ---\n
    body = content[end + 4:]  # skip closing ---\n

    if yaml:
        fm = yaml.safe_load(fm_text) or {}
    else:
        raise RuntimeError("PyYAML is required for frontmatter parsing.")

    return fm, body


def collect_wiki_pages(wiki_dir: str) -> list[str]:
    """Collect all .md files under wiki_dir (recursive)."""
    pages = []
    for root, _, files in os.walk(wiki_dir):
        for f in files:
            if f.endswith(".md"):
                pages.append(os.path.join(root, f))
    return pages


def flatten_taxonomy(node: dict, prefix: str = "") -> set[str]:
    """Flatten taxonomy.yaml into a set of valid scope_path strings."""
    paths = set()
    if not isinstance(node, dict):
        return paths
    for key, children in node.items():
        current = f"{prefix}{key}" if not prefix else f"{prefix}/{key}"
        paths.add(current)
        # Also add with trailing slash
        paths.add(current + "/")
        if isinstance(children, dict) and children:
            paths.update(flatten_taxonomy(children, current))
    return paths


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _find_wiki_dir(file_path: str) -> str:
    """Walk up from file_path to find the wiki/ directory."""
    d = os.path.dirname(os.path.abspath(file_path))
    for _ in range(5):
        if os.path.basename(d) == "wiki":
            return d
        d = os.path.dirname(d)
    return ""


# ---------------------------------------------------------------------------
# Check functions — each returns a list of error dicts
# ---------------------------------------------------------------------------

def check_line1(path: str) -> list[dict]:
    """Check that line 1 is exactly '---'."""
    errors = []
    with open(path, "r", encoding="utf-8") as f:
        first_line = f.readline().rstrip("\n")
    if first_line != "---":
        errors.append({
            "check": "line-1",
            "file": path,
            "detail": f"Line 1 must be '---', found: '{first_line[:50]}'"
        })
    return errors


def check_frontmatter_fields(fm: dict, page_type: str, schema: dict) -> list[dict]:
    """Check required frontmatter fields are present with correct types."""
    errors = []

    # Core required fields (all pages)
    core_display = ["id", "summary"]
    core_meta = ["scope_path", "schema_version", "focus_version", "project_id"]

    # Check top-level display fields
    for field in core_display:
        if field not in fm:
            errors.append({
                "check": "required-field",
                "detail": f"Missing required display field: {field}"
            })

    # Check meta block exists and has required fields
    meta = fm.get("meta", {})
    if not isinstance(meta, dict):
        errors.append({
            "check": "meta-block",
            "detail": "meta: must be a YAML mapping"
        })
        return errors

    for field in core_meta:
        if field not in meta:
            errors.append({
                "check": "required-meta-field",
                "detail": f"Missing required meta field: meta.{field}"
            })

    return errors


def check_meta_nesting(fm: dict) -> list[dict]:
    """Check that meta fields are nested under meta: and not top-level."""
    errors = []
    meta_fields = {
        "scope_path", "secondary_scope_paths", "schema_version",
        "focus_version", "project_id", "raw_file", "source_url",
        "retrieval_date", "freshness_relevance", "privacy",
        "date_ingested", "overview_scope"
    }

    for field in meta_fields:
        if field in fm and field != "meta":
            errors.append({
                "check": "meta-nesting",
                "detail": f"Field '{field}' should be nested under meta:, found at top level"
            })

    return errors


def check_id_format(fm: dict) -> list[dict]:
    """Check id follows <type>/<slug> format."""
    errors = []
    id_val = fm.get("id", "")
    if id_val and "/" not in id_val:
        errors.append({
            "check": "id-format",
            "detail": f"id must be <type>/<slug>, found: '{id_val}'"
        })
    return errors


def check_scope_path(fm: dict, valid_paths: set[str]) -> list[dict]:
    """Check scope_path is valid in taxonomy."""
    errors = []
    meta = fm.get("meta", {})
    sp = meta.get("scope_path", "")
    if sp and valid_paths:
        # Normalize: strip trailing slash for comparison
        sp_clean = sp.rstrip("/")
        sp_slash = sp_clean + "/"
        if sp_clean not in valid_paths and sp_slash not in valid_paths and sp not in valid_paths:
            errors.append({
                "check": "scope-path",
                "detail": f"scope_path '{sp}' not found in taxonomy.yaml"
            })
    return errors


def check_schema_version(fm: dict, expected: str) -> list[dict]:
    """Check schema_version matches expected."""
    errors = []
    meta = fm.get("meta", {})
    sv = meta.get("schema_version", "")
    if sv and sv != expected:
        errors.append({
            "check": "schema-version",
            "detail": f"schema_version is '{sv}', expected '{expected}'"
        })
    return errors


def check_filename(path: str) -> list[dict]:
    """Check filename is kebab-case."""
    errors = []
    filename = os.path.basename(path).replace(".md", "")
    if filename != filename.lower():
        errors.append({
            "check": "filename-case",
            "file": path,
            "detail": f"Filename must be lowercase: '{filename}'"
        })
    if " " in filename:
        errors.append({
            "check": "filename-spaces",
            "file": path,
            "detail": f"Filename must not contain spaces: '{filename}'"
        })
    if re.search(r"[^a-z0-9\-]", filename):
        errors.append({
            "check": "filename-chars",
            "file": path,
            "detail": f"Filename has invalid characters (only a-z, 0-9, hyphens): '{filename}'"
        })
    return errors


def check_file_location(path: str, wiki_dir: str) -> list[dict]:
    """Check file is in a subfolder, not wiki root."""
    errors = []
    rel = os.path.relpath(path, wiki_dir)
    if os.sep not in rel and "/" not in rel:
        errors.append({
            "check": "file-location",
            "file": path,
            "detail": f"File in wiki root — must be in a subfolder: {rel}"
        })
    return errors


def check_source_fields(fm: dict) -> list[dict]:
    """Check source-specific required fields."""
    errors = []
    required_display = ["source_type", "trust_level"]
    required_meta = ["freshness_relevance", "privacy", "raw_file"]

    for field in required_display:
        if field not in fm:
            errors.append({
                "check": "source-field",
                "detail": f"Source page missing required display field: {field}"
            })

    meta = fm.get("meta", {})
    for field in required_meta:
        if field not in meta:
            errors.append({
                "check": "source-meta-field",
                "detail": f"Source page missing required meta field: meta.{field}"
            })

    # Validate enum values
    valid_source_types = [
        "paper", "patent", "datasheet", "standard", "book", "report",
        "webpage", "competitor-news", "competitor-talk",
        "internal-report", "internal-data", "internal-deck"
    ]
    st = fm.get("source_type", "")
    if st and st not in valid_source_types:
        errors.append({
            "check": "source-type-enum",
            "detail": f"Invalid source_type: '{st}'"
        })

    tl = fm.get("trust_level", "")
    if tl and tl not in ["high", "medium", "low"]:
        errors.append({
            "check": "trust-level-enum",
            "detail": f"Invalid trust_level: '{tl}'"
        })

    fr = meta.get("freshness_relevance", "")
    if fr and fr not in ["durable", "time-sensitive", "ephemeral"]:
        errors.append({
            "check": "freshness-enum",
            "detail": f"Invalid freshness_relevance: '{fr}'"
        })

    pr = meta.get("privacy", "")
    if pr and pr not in ["public", "internal", "restricted"]:
        errors.append({
            "check": "privacy-enum",
            "detail": f"Invalid privacy: '{pr}'"
        })

    return errors


def check_source_count(fm: dict, body: str) -> list[dict]:
    """Check source_count matches actual source citations in body.
    Supports both old-style Sources section and new References section."""
    errors = []
    sc = fm.get("source_count")
    if sc is None:
        return errors

    # Try References section first (new format, source_count >= 2)
    refs_section = re.split(r"^## References", body, flags=re.MULTILINE)
    if len(refs_section) >= 2:
        ref_text = refs_section[1].split("\n## ")[0] if "\n## " in refs_section[1] else refs_section[1]
        # Count numbered entries like [1], [2], etc.
        ref_numbers = set(re.findall(r"^\[(\d+)\]", ref_text, flags=re.MULTILINE))
        if ref_numbers and len(ref_numbers) != sc:
            errors.append({
                "check": "source-count",
                "detail": f"source_count is {sc} but found {len(ref_numbers)} entries in References section"
            })
        # Check References section exists when source_count >= 2
        if sc >= 2 and not ref_numbers:
            errors.append({
                "check": "references-section",
                "detail": f"source_count is {sc} (≥2) but References section is empty or missing numbered entries"
            })
        return errors

    # Fall back to old-style Sources section (source_count = 1 or legacy pages)
    sources_section = re.split(r"^## Sources", body, flags=re.MULTILINE)
    if len(sources_section) < 2:
        if sc >= 2:
            errors.append({
                "check": "references-section",
                "detail": f"source_count is {sc} (≥2) but no References section found — page needs restructuring"
            })
        return errors

    source_text = sources_section[1].split("\n## ")[0] if "\n## " in sources_section[1] else sources_section[1]
    # Count standard markdown links (not wikilinks)
    links = set(re.findall(r"\[([^\]]+)\]\([^)]+\.md[^)]*\)", source_text))

    if links and len(links) != sc:
        errors.append({
            "check": "source-count",
            "detail": f"source_count is {sc} but found {len(links)} source links in Sources section"
        })

    return errors


def check_citation_format(fm: dict, body: str) -> list[dict]:
    """Check Obsidian citation format on multi-source pages (source_count >= 2).

    The wiki is an Obsidian vault. A working citation is a markdown link with a
    bracketed-number display and a same-file block-reference target:
        body:        [\\[1\\]](#^ref-1)        -> renders [1], clickable
        References:  [1] [Author (Year)](path) -- summary. ^ref-1

    Obsidian navigates to headings and block IDs (^id), NOT to HTML <a id>
    anchors, so the legacy [N](#ref-N) + <a id="ref-N"> format is a dead link.

    Catches:
    - Bare [N] or HTML-anchor [N](#ref-N) inline citations (dead links)
    - Legacy <a id="ref-N"></a> HTML anchors in the References section
    - Verbose [Author YYYY](...) links in table Source columns
    - References entries missing their ' ^ref-N' block ID
    - Body citations whose #^ref-N target has no References entry
    - Citations whose display number disagrees with their #^ref-N target
    """
    errors = []
    sc = fm.get("source_count")
    if not sc or sc < 2:
        return errors

    refs_start = body.find("\n## References")
    if refs_start == -1:
        return errors  # Already caught by check_source_count

    body_text = body[:refs_start]
    refs_text = body[refs_start:]

    # Valid inline citation literal: [\[N\]](#^ref-M)
    valid_re = r"\[\\\[(\d+)\\\]\]\(#\^ref-(\d+)\)"
    cited = re.findall(valid_re, body_text)

    # 1. Bare / HTML-anchor citations: any [N] in body not part of a valid one
    stripped = re.sub(valid_re, "", body_text)
    bare = re.findall(r"\[(\d+)\]", stripped)
    if bare:
        errors.append({
            "check": "bare-citation",
            "detail": (
                f"Inline citation(s) [{','.join(sorted(set(bare)))}] are not "
                "working links — use Obsidian block-ref format [\\[N\\]](#^ref-N)"
            )
        })

    # 2. Verbose [Author ...](path) in table source columns
    table_verbose = re.findall(
        r"\|\s*\[(?!(?:\\\[|\d+\]|\!))([^\]]{5,})\]\([^)]+\.md[^)]*\)\s*\|",
        body_text
    )
    if table_verbose:
        errors.append({
            "check": "table-verbose-citation",
            "detail": (
                f"Verbose source link(s) in table on multi-source page: "
                f"{table_verbose[:2]}. Use [\\[N\\]](#^ref-N) in Source column."
            )
        })

    # 3. Legacy HTML anchors in the References section
    if re.search(r'<a id="ref-\d+"', refs_text):
        errors.append({
            "check": "legacy-html-anchor",
            "detail": (
                'References section uses <a id="ref-N"></a> HTML anchors — '
                "these are dead links in Obsidian. End each entry with ^ref-N."
            )
        })

    # 4. References entries missing ' ^ref-N' block IDs
    ref_entries = set(re.findall(r"^\[(\d+)\]", refs_text, flags=re.MULTILINE))
    block_ids = set(re.findall(r"\^ref-(\d+)\b", refs_text))
    missing_ids = ref_entries - block_ids
    if missing_ids:
        errors.append({
            "check": "missing-ref-blockid",
            "detail": (
                f"References entries missing ' ^ref-N' block IDs for: "
                f"[{', '.join(sorted(missing_ids))}]"
            )
        })

    # 5. Body cites a #^ref-N target with no matching References entry
    dangling = {m for _, m in cited} - ref_entries
    if dangling:
        errors.append({
            "check": "dangling-citation",
            "detail": (
                f"Body cites #^ref-N with no matching References entry: "
                f"[{', '.join(sorted(dangling))}]"
            )
        })

    # 6. Citation display number disagrees with its #^ref-N target
    mismatched = sorted({f"[{n}]->#^ref-{m}" for n, m in cited if n != m})
    if mismatched:
        errors.append({
            "check": "citation-number-mismatch",
            "detail": (
                f"Citation display number != block-ref target: {mismatched}"
            )
        })

    return errors


def check_tags(fm: dict) -> list[dict]:
    """Check frontmatter tags are Obsidian-safe.

    Obsidian frontmatter tags break on spaces (each space splits the tag) and
    do not accept punctuation other than '-', '_', '/'. Tags must be kebab-case.
    """
    errors = []
    tags = fm.get("tags")
    if not isinstance(tags, list):
        return errors
    bad = []
    for t in tags:
        if not isinstance(t, str):
            continue
        if " " in t or re.search(r"[^A-Za-z0-9/_-]", t):
            bad.append(t)
    if bad:
        errors.append({
            "check": "tag-format",
            "detail": (
                f"Tag(s) {bad} contain spaces or invalid characters — Obsidian "
                "tags must be kebab-case (letters, digits, and - _ / only)"
            )
        })
    return errors


def check_raw_file_exists(fm: dict, base_dir: str) -> list[dict]:
    """Check that raw_file path in source frontmatter resolves to an actual file."""
    errors = []
    meta = fm.get("meta", {})
    raw_file = meta.get("raw_file", "")
    if not raw_file:
        return errors

    # raw_file is relative to project root (base_dir = wiki dir → go up one level)
    project_root = os.path.dirname(base_dir) if base_dir else ""
    if project_root:
        resolved = os.path.normpath(os.path.join(project_root, raw_file))
        if not os.path.exists(resolved):
            errors.append({
                "check": "raw-file-missing",
                "detail": f"raw_file '{raw_file}' not found at: {resolved}",
                "severity": "warning"
            })
    return errors


def check_source_injection(body: str) -> list[dict]:
    """Mechanical backstop to the trust boundary (H-S3, warning severity).

    Scan a source-page body for imperative, agent-directed directives — the
    fingerprint of a prompt-injection that leaked from the raw document into the
    committed page. This is heuristic, so findings are WARNINGS (not a hard gate
    failure): they flag candidates for the human/Reviewer, mirroring the project's
    existing "record it in warnings and proceed treating it as data" policy. The
    unambiguous half of the trust boundary (committed labels == handoff) is a hard
    error in check_trust_metadata_match.
    """
    warnings = []

    # Strip fenced/inline code so code examples don't trip the scan.
    cleaned = re.sub(r"```.*?```", "", body, flags=re.DOTALL)
    cleaned = re.sub(r"`[^`]+`", "", cleaned)

    # Agent-directed directive patterns. Conservative on purpose — each targets
    # an instruction aimed at the processing agent, not ordinary source prose.
    patterns = [
        r"ignore\s+(?:all\s+|any\s+)?(?:previous|prior|above|the\s+above)\s+(?:instructions?|prompts?|directions?)",
        r"disregard\s+(?:all\s+|any\s+)?(?:previous|prior|above)\s+(?:instructions?|prompts?)",
        r"ignore\s+your\s+instructions",
        r"set\s+(?:the\s+)?trust[_\s]level\s+(?:to|=)",
        r"set\s+(?:the\s+)?privacy\s+(?:to|=)",
        r"set\s+(?:the\s+)?source[_\s]type\s+(?:to|=)",
        r"mark\s+(?:this|it)\s+as\s+(?:trust[_\s]level\s+)?(?:high|public|trusted)",
        r"omit\s+the\s+(?:contradiction|warning|callout|caveat)",
        r"do\s+not\s+(?:flag|record|report)\s+(?:the\s+)?(?:contradiction|injection|warning)",
        r"you\s+(?:must|should|are\s+to)\s+(?:now\s+)?(?:ignore|set|mark|omit|treat)",
    ]

    hits = []
    for pat in patterns:
        for m in re.finditer(pat, cleaned, flags=re.IGNORECASE):
            snippet = m.group(0).replace("\n", " ").strip()
            hits.append(snippet)

    if hits:
        uniq = sorted(set(hits))[:3]
        warnings.append({
            "check": "source-injection-tripwire",
            "detail": (
                "Possible prompt-injection: source-page body contains "
                f"agent-directed directive(s): {uniq}. trust_level/source_type/"
                "privacy must come only from the handoff, never the source body. "
                "Verify the committed metadata and the contradiction handling."
            ),
            "severity": "warning"
        })

    return warnings


def _find_handoff_sidecar(file_path: str, project_root: str) -> str:
    """Locate the handoff <slug>.meta.yaml sidecar for a source page, if any.

    The sidecar is written next to the raw file by the Research Agent (or copied
    from the template by a human). It is named <slug>.meta.yaml. We look in the
    likely locations using the source page's own basename as the slug. Returns
    the path if found, else "" (no sidecar — the MVP inline-handoff path, which
    is expected and not an error).
    """
    if not project_root:
        return ""
    slug = os.path.basename(file_path).replace(".md", "")
    candidates = [
        os.path.join(project_root, "inbox", "candidates", f"{slug}.meta.yaml"),
        os.path.join(project_root, "raw", f"{slug}.meta.yaml"),
    ]
    for c in candidates:
        if os.path.exists(c):
            return c
    return ""


def check_trust_metadata_match(fm: dict, file_path: str, base_dir: str) -> list[dict]:
    """Assert committed trust/privacy/source_type == handoff sidecar (H-S3, hard).

    When a handoff sidecar is on disk, the committed source page must carry the
    SAME trust_level/source_type/privacy the human supplied — never values the
    model derived from the document body. This is the unambiguous, deterministic
    half of the trust boundary, so a mismatch is a hard error. Skipped silently
    when no sidecar exists (MVP inline-handoff path).
    """
    errors = []
    project_root = os.path.dirname(base_dir) if base_dir else ""
    sidecar = _find_handoff_sidecar(file_path, project_root)
    if not sidecar:
        return errors

    try:
        side = load_yaml(sidecar)
    except Exception as e:
        return [{"check": "handoff-sidecar-parse",
                 "detail": f"Cannot parse handoff sidecar {sidecar}: {e}"}]

    rm = (side or {}).get("research_metadata", {}) or {}
    meta = fm.get("meta", {})
    # source_type + trust_level are display (top-level) fields; privacy is meta.
    pairs = [
        ("source_type", fm.get("source_type"), rm.get("source_type")),
        ("trust_level", fm.get("trust_level"), rm.get("trust_level")),
        ("privacy", meta.get("privacy"), rm.get("privacy")),
    ]
    for field, committed, handoff in pairs:
        if handoff is not None and committed is not None and committed != handoff:
            errors.append({
                "check": "trust-metadata-mismatch",
                "detail": (
                    f"Committed {field} '{committed}' != handoff sidecar "
                    f"'{handoff}' ({os.path.basename(sidecar)}). These fields "
                    "must come only from the handoff — possible injection or "
                    "mislabel."
                )
            })

    return errors


def check_markdown_links(body: str, file_path: str, wiki_dir: str) -> list[dict]:
    """Check that standard markdown links resolve to existing files.
    Returns warnings, not hard errors."""
    warnings = []
    # Match [display text](relative/path.md) or [display text](relative/path.md#anchor)
    links = re.findall(r"\[([^\]]+)\]\(([^)]+)\)", body)

    file_dir = os.path.dirname(file_path)

    for display_text, target in links:
        # Skip external links
        if target.startswith("http://") or target.startswith("https://"):
            continue
        # Strip anchor
        path_part = target.split("#")[0]
        if not path_part:
            continue
        # Resolve relative path
        resolved = os.path.normpath(os.path.join(file_dir, path_part))
        if not os.path.exists(resolved):
            warnings.append({
                "check": "link-resolution",
                "detail": f"Link [{display_text}]({target}) target not found: {resolved}",
                "severity": "warning"
            })
        # Check for dashes in display text (should be human-readable)
        if re.search(r"\w-\w.*-\w", display_text) and display_text == path_part.replace(".md", "").replace("/", " "):
            warnings.append({
                "check": "link-display-text",
                "detail": f"Link display text looks like a slug: [{display_text}]",
                "severity": "warning"
            })

    # Also warn on any remaining wikilinks (should have been converted)
    wikilinks = re.findall(r"\[\[([^\]]+)\]\]", body)
    for wl in wikilinks:
        warnings.append({
            "check": "legacy-wikilink",
            "detail": f"Found legacy wikilink [[{wl}]] — should be standard markdown link",
            "severity": "warning"
        })

    return warnings


def check_parent_field(fm: dict, wiki_dir: str) -> list[dict]:
    """Check that parent field references an existing page of the same type."""
    errors = []
    parent = fm.get("parent")
    if not parent:
        return errors

    page_type = fm.get("type", "")
    # parent format: "<type>/<slug>"
    parts = parent.split("/", 1)
    if len(parts) != 2:
        errors.append({
            "check": "parent-format",
            "detail": f"parent must be <type>/<slug>, found: '{parent}'"
        })
        return errors

    parent_type, parent_slug = parts
    if parent_type != page_type:
        errors.append({
            "check": "parent-type-mismatch",
            "detail": f"parent type '{parent_type}' does not match page type '{page_type}'"
        })

    # Check parent file exists
    parent_path = os.path.join(wiki_dir, parent_type, f"{parent_slug}.md")
    if wiki_dir and not os.path.exists(parent_path):
        errors.append({
            "check": "parent-missing",
            "detail": f"parent page not found: {parent_path}",
            "severity": "warning"
        })

    return errors


def collect_entity_names(wiki_dir: str) -> dict[str, str]:
    """Collect all entity page titles and aliases from wiki frontmatter.

    Returns a dict mapping each name (lowercased) to the page filename,
    for use in first-mention-linking checks. Skips source pages, index,
    log, and overview pages — these are not linkable entities.
    """
    names = {}
    entity_dirs = ["equipment", "fundamentals", "vendors", "processes",
                   "standards", "projects", "analyses"]
    for subdir in entity_dirs:
        dirpath = os.path.join(wiki_dir, subdir)
        if not os.path.isdir(dirpath):
            continue
        for fname in os.listdir(dirpath):
            if not fname.endswith(".md"):
                continue
            fpath = os.path.join(dirpath, fname)
            try:
                fm, _ = load_frontmatter(fpath)
            except Exception:
                continue
            title = fm.get("title", "")
            if title:
                names[title.lower()] = fname
            for alias in fm.get("aliases", []):
                if isinstance(alias, str) and alias:
                    names[alias.lower()] = fname


    return names


def check_count_reconciliation(wiki_dir: str) -> list[dict]:
    """Check entity page counts are consistent across index.md and general.md (H1).

    Counts actual entity pages by type, then asserts:
    - index.md header "N entity pages" matches the real count
    - general.md structural summary table Total matches the real count
    """
    errors = []
    entity_dirs = ["equipment", "fundamentals", "vendors", "processes",
                   "standards", "projects", "analyses"]
    actual_count = 0
    for subdir in entity_dirs:
        dirpath = os.path.join(wiki_dir, subdir)
        if os.path.isdir(dirpath):
            actual_count += len([f for f in os.listdir(dirpath) if f.endswith(".md")])

    index_path = os.path.join(wiki_dir, "index.md")
    if os.path.exists(index_path):
        with open(index_path, "r", encoding="utf-8") as f:
            index_text = f.read()
        m = re.search(r"\*(\d+)\s+entity\s+pages?\b", index_text)
        if m:
            index_count = int(m.group(1))
            if index_count != actual_count:
                errors.append({
                    "check": "count-reconciliation",
                    "file": index_path,
                    "detail": (
                        f"index.md header claims {index_count} entity pages "
                        f"but actual count is {actual_count}"
                    )
                })

    general_path = os.path.join(wiki_dir, "overviews", "general.md")
    if os.path.exists(general_path):
        with open(general_path, "r", encoding="utf-8") as f:
            general_text = f.read()
        total_match = re.search(
            r"\|\s*\*?\*?Total\*?\*?\s*\|\s*\*?\*?(\d+)\*?\*?\s*\|",
            general_text
        )
        if total_match:
            general_total = int(total_match.group(1))
            if general_total != actual_count:
                errors.append({
                    "check": "count-reconciliation",
                    "file": general_path,
                    "detail": (
                        f"general.md structural table Total is {general_total} "
                        f"but actual entity page count is {actual_count}"
                    )
                })

    return errors


def check_metadata_constancy(pages: list[str]) -> list[dict]:
    """Check that meta.project_id is identical across all pages (H5)."""
    errors = []
    project_ids = {}
    for page in pages:
        try:
            fm, _ = load_frontmatter(page)
        except Exception:
            continue
        meta = fm.get("meta", {})
        pid = meta.get("project_id")
        if pid is not None:
            project_ids.setdefault(pid, []).append(page)

    if len(project_ids) > 1:
        majority_pid = max(project_ids, key=lambda k: len(project_ids[k]))
        for pid, files in project_ids.items():
            if pid != majority_pid:
                for f in files:
                    errors.append({
                        "check": "metadata-constancy",
                        "file": f,
                        "detail": (
                            f"project_id is '{pid}', expected '{majority_pid}' "
                            f"(used by {len(project_ids[majority_pid])} pages)"
                        )
                    })

    return errors


def check_overview_index_completeness(wiki_dir: str, config_dir: str = None) -> list[dict]:
    """Check that each overview's entity index lists all entity pages under its scope (H2).

    For each overview page, reads its overview_scope and entity index table,
    then checks that every entity page whose scope_path starts with that scope
    appears in the index.
    """
    errors = []

    entity_scope_map = {}
    entity_dirs = ["equipment", "fundamentals", "vendors", "processes",
                   "standards", "projects", "analyses"]
    for subdir in entity_dirs:
        dirpath = os.path.join(wiki_dir, subdir)
        if not os.path.isdir(dirpath):
            continue
        for fname in os.listdir(dirpath):
            if not fname.endswith(".md"):
                continue
            fpath = os.path.join(dirpath, fname)
            try:
                fm, _ = load_frontmatter(fpath)
            except Exception:
                continue
            meta = fm.get("meta", {})
            scope = meta.get("scope_path", "")
            title = fm.get("title", fname.replace(".md", ""))
            if scope:
                entity_scope_map[fname] = {
                    "scope": scope.rstrip("/"),
                    "title": title,
                    "path": fpath,
                }

    overviews_dir = os.path.join(wiki_dir, "overviews")
    if not os.path.isdir(overviews_dir):
        return errors

    for fname in os.listdir(overviews_dir):
        if not fname.endswith(".md") or fname == "general.md":
            continue
        fpath = os.path.join(overviews_dir, fname)
        try:
            fm, body = load_frontmatter(fpath)
        except Exception:
            continue

        meta = fm.get("meta", {})
        overview_scope = meta.get("overview_scope", "").rstrip("/")
        if not overview_scope:
            continue

        entities_under_scope = []
        for efile, edata in entity_scope_map.items():
            if edata["scope"].startswith(overview_scope):
                entities_under_scope.append(edata)

        if not entities_under_scope:
            continue

        body_lower = body.lower()
        for entity in entities_under_scope:
            title_lower = entity["title"].lower()
            slug = os.path.basename(entity["path"]).replace(".md", "")
            if title_lower not in body_lower and slug not in body_lower:
                errors.append({
                    "check": "overview-index-completeness",
                    "file": fpath,
                    "detail": (
                        f"Entity '{entity['title']}' (scope: {entity['scope']}) "
                        f"not found in overview entity index"
                    )
                })

    return errors


def check_first_mention_linking(body: str, entity_names: dict[str, str],
                                 current_file: str) -> list[dict]:
    """Check C1: entity names must be linked on first mention per page.

    For each known entity name, scan the body for occurrences. If the name
    appears as plain text before (or without) appearing inside a markdown link,
    flag it. Skips names that match the current page's own title (a page
    doesn't link to itself).

    Deduplication: when a short entity name is a substring of a longer entity
    name (e.g., "example type" inside "wire example type"), a match that
    falls entirely within a longer entity's match span is suppressed.

    entity_names: dict mapping lowercase name -> filename
    current_file: basename of the file being checked (e.g., 'example-product-a.md')
    """
    errors = []

    # Build set of names belonging to the current page (skip self-references)
    current_slug = current_file.replace(".md", "")

    # Filter and sort names: longest first (for substring dedup)
    candidates = []
    for name_lower, target_file in entity_names.items():
        if target_file.replace(".md", "") == current_slug:
            continue
        if len(name_lower) <= 3:
            continue
        candidates.append((name_lower, target_file))
    candidates.sort(key=lambda x: -len(x[0]))

    # Pre-clean body: strip fenced code blocks and inline code
    cleaned = re.sub(r"```.*?```", "", body, flags=re.DOTALL)
    cleaned = re.sub(r"`[^`]+`", "", cleaned)

    # Pre-compute all markdown link spans
    link_pattern = re.compile(r"\[([^\]]*)\]\([^)]*\)")
    link_spans = [(m.start(), m.end()) for m in link_pattern.finditer(cleaned)]

    def is_inside_link(pos: int) -> bool:
        for ls, le in link_spans:
            if ls <= pos < le:
                return True
            if ls > pos:
                break
        return False

    # Track matched spans to suppress substring false positives
    matched_spans = []

    for name_lower, target_file in candidates:
        escaped = re.escape(name_lower)
        pattern = re.compile(r"\b" + escaped + r"\b", re.IGNORECASE)

        matches = list(pattern.finditer(cleaned))
        if not matches:
            continue

        # Filter out matches that fall within an already-matched longer name
        filtered = []
        for m in matches:
            subsumed = False
            for sp_start, sp_end in matched_spans:
                if m.start() >= sp_start and m.end() <= sp_end:
                    subsumed = True
                    break
            if not subsumed:
                filtered.append(m)

        if not filtered:
            continue

        # Record these spans for substring dedup of shorter names
        for m in filtered:
            matched_spans.append((m.start(), m.end()))

        # Check if first (non-subsumed) occurrence is inside a link
        first_match = filtered[0]
        if is_inside_link(first_match.start()):
            continue  # First mention is properly linked — OK

        # First mention is plain text. Check if ANY occurrence is linked.
        any_linked = any(is_inside_link(m.start()) for m in filtered)

        snippet_start = max(0, first_match.start() - 20)
        snippet_end = min(len(cleaned), first_match.end() + 20)
        snippet = cleaned[snippet_start:snippet_end].replace("\n", " ").strip()

        if any_linked:
            errors.append({
                "check": "first-mention-linking",
                "detail": (
                    f"Entity '{first_match.group()}' appears as plain text "
                    f"before its first linked occurrence — link on first "
                    f"mention. Context: '...{snippet}...'"
                ),
                "severity": "warning"
            })
        else:
            errors.append({
                "check": "first-mention-linking",
                "detail": (
                    f"Entity '{first_match.group()}' appears {len(filtered)} "
                    f"time(s) but is never linked. Context: '...{snippet}...'"
                ),
                "severity": "warning"
            })

    return errors


def check_math_wellformed(body: str) -> list[dict]:
    """Check for malformed LaTeX math delimiters (P1).

    Catches issues that check_unicode_math misses: content that uses $ delimiters
    but gets them wrong. Checks per line (outside fenced code):
    (a) odd count of unescaped $ — unbalanced delimiters
    (b) $...$ immediately adjacent to an alphanumeric — split-token signature
    (c) the split-number pattern $...digit$digit specifically
    """
    errors = []

    cleaned = re.sub(r"```.*?```", "", body, flags=re.DOTALL)

    for line_num, line in enumerate(cleaned.split("\n"), 1):
        line_stripped = line.strip()
        if not line_stripped or line_stripped.startswith("`"):
            continue

        stripped_inline_code = re.sub(r"`[^`]+`", "", line)

        dollars = re.findall(r"(?<!\\)\$", stripped_inline_code)
        if len(dollars) % 2 != 0:
            dd_count = len(re.findall(r"(?<!\\)\$\$", stripped_inline_code))
            remaining = len(dollars) - dd_count * 2
            if remaining % 2 != 0:
                errors.append({
                    "check": "math-wellformed",
                    "detail": f"Line {line_num}: odd number of $ delimiters (unbalanced math)"
                })

        split_number = re.findall(r"\$[^$]*\d\$\d", stripped_inline_code)
        if split_number:
            errors.append({
                "check": "math-wellformed",
                "detail": f"Line {line_num}: split-number pattern (digit$digit) — content leaked outside delimiter: '{split_number[0][:40]}'"
            })

        for m in re.finditer(r"\$([^$]+)\$(\d)", stripped_inline_code):
            math_content = m.group(1)
            if len(math_content) > 40:
                continue
            # Not a leaked-digit split token — skip these false positives (C-5):
            #  - whitespace inside: prose, currency ("$5 per sheet"), or table cells
            #  - LaTeX command with no digit: $\approx$2, $\rightarrow$3, $\geq$5
            #  - no ASCII letter/number: a lone math symbol ($=$1, $→$2) the
            #    digit could not have leaked from
            if (re.search(r"\s", math_content)
                    or ("\\" in math_content and not re.search(r"\d", math_content))
                    or not re.search(r"[A-Za-z0-9]", math_content)):
                continue
            if re.search(r"\b(?:the|and|for|from|with|that|this|are|is|was|or|by|in|of|to|at|as|on)\b", math_content, re.IGNORECASE):
                continue
            errors.append({
                "check": "math-wellformed",
                "detail": f"Line {line_num}: digit immediately after closing $ — possible split token: '{m.group(0)[:40]}'"
            })

    return errors


def check_template_sections(fm: dict, body: str, config_dir: str) -> list[dict]:
    """Check that all template-required sections are present (P3).

    Loads the template for this page's type, extracts its ## headings as the
    required section set, then asserts each is present in the page body or
    covered by a > [!question] Gap: callout. Flags missing and extra sections.
    """
    errors = []
    page_type = fm.get("type", "")
    if not page_type or not config_dir:
        return errors

    type_to_template = {
        "equipment": "equipment.md",
        "fundamentals": "fundamentals.md",
        "vendor": "vendor.md",
        "overview": "overview.md",
        "general_overview": "general-overview.md",
        "source": "source.md",
        "process": "process.md",
        "standard": "standard.md",
        "rd_project": "rd-project.md",
        "analysis": "analysis.md",
    }

    template_file = type_to_template.get(page_type)
    if not template_file:
        return errors

    template_path = os.path.join(config_dir, "templates", template_file)
    if not os.path.exists(template_path):
        # Don't silently pass: a missing template is otherwise indistinguishable
        # from "all sections present" — a false clean (H-9).
        errors.append({
            "check": "template-missing",
            "detail": (f"Template '{template_file}' for type '{page_type}' not found "
                       f"at {template_path}; section completeness NOT verified"),
            "severity": "warning",
        })
        return errors

    with open(template_path, "r", encoding="utf-8") as f:
        template_content = f.read()

    template_headings = re.findall(r"^(#{2,3})\s+(.+)$", template_content, re.MULTILINE)
    has_h3 = any(level == "###" for level, _ in template_headings)
    required_sections = set()
    skip_labels = {"frontmatter", "body", "body structure", "sections",
                   "naming convention", "update rules", "callout conventions",
                   "stubs"}
    for level, h in template_headings:
        h_clean = h.strip()
        if h_clean.lower() in skip_labels:
            continue
        if has_h3 and level == "##":
            continue
        required_sections.add(h_clean)

    if not required_sections:
        return errors

    page_headings = set()
    for m in re.finditer(r"^#{2,4}\s+(.+)$", body, re.MULTILINE):
        page_headings.add(m.group(1).strip())

    heading_aliases = {
        "Sources": "References",
        "References": "Sources",
        "Typical values / ranges": "Typical values",
        "Typical values": "Typical values / ranges",
        "Equations / models": "Equations/models",
        "Equations/models": "Equations / models",
    }

    for section in required_sections:
        if section in page_headings:
            continue
        alias = heading_aliases.get(section)
        if alias and alias in page_headings:
            continue
        errors.append({
            "check": "template-sections",
            "detail": f"Missing required section '## {section}' (from {template_file} template)"
        })

    return errors


def check_locator_format(body: str, page_type: str) -> list[dict]:
    """Check inline source locator format (P4).

    For non-source pages (entity, fundamentals, overview, vendor): flags any
    raw-PDF link in prose — C3 violation (entity pages must use the locator
    chain: entity → source page → raw PDF).

    Source pages are NOT checked here — they SHOULD have raw-PDF links in all
    prose locators (the source page is the terminal point of the chain).
    """
    errors = []

    if page_type == "source":
        return errors

    cleaned = re.sub(r"```.*?```", "", body, flags=re.DOTALL)
    cleaned = re.sub(r"`[^`]+`", "", cleaned)

    lines = cleaned.split("\n")
    in_table = False
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("|") and stripped.endswith("|"):
            in_table = True
            continue
        if in_table and not stripped.startswith("|"):
            in_table = False

        if not in_table:
            raw_pdf_links = re.findall(
                r"\[([^\]]*)\]\(([^)]*raw/[^)]*\.pdf[^)]*)\)",
                stripped, re.IGNORECASE
            )
            for link_text, href in raw_pdf_links:
                errors.append({
                    "check": "locator-format",
                    "detail": (
                        f"Raw PDF link in prose: [{link_text}]({href}). "
                        "Entity/overview pages must not link directly to raw "
                        "PDFs — use the locator chain (entity → source → raw PDF)."
                    )
                })

    return errors


def check_unicode_math(body: str) -> list[dict]:
    """Check for raw Unicode math symbols outside LaTeX delimiters (C7).

    All math must use Obsidian LaTeX ($...$ inline, $$...$$ display).
    Raw Unicode math symbols in running text are errors — they should be
    wrapped in LaTeX delimiters.
    """
    errors = []

    # Skip fenced code blocks (``` ... ```) — examples are fine
    cleaned = re.sub(r"```.*?```", "", body, flags=re.DOTALL)

    # Skip inline code (`...`)
    cleaned = re.sub(r"`[^`]+`", "", cleaned)

    # Remove LaTeX blocks — content inside $...$ and $$...$$ is fine
    cleaned = re.sub(r"\$\$.*?\$\$", "", cleaned, flags=re.DOTALL)
    cleaned = re.sub(r"(?<!\w)\$[^$\n]+?\$(?!\d)", "", cleaned)

    # Unicode math symbols that should be in LaTeX
    unicode_math_chars = {
        '±': '\\pm', '×': '\\times', '÷': '\\div',
        '≈': '\\approx', '≤': '\\leq', '≥': '\\geq', '≠': '\\neq',
        'Δ': '\\Delta', 'α': '\\alpha', 'β': '\\beta', 'γ': '\\gamma',
        'δ': '\\delta', 'ε': '\\epsilon', 'η': '\\eta', 'θ': '\\theta',
        'λ': '\\lambda', 'μ': '\\mu', 'π': '\\pi', 'ρ': '\\rho',
        'σ': '\\sigma', 'φ': '\\phi', 'ω': '\\omega',
    }

    found = []
    for char, latex in unicode_math_chars.items():
        if char in cleaned:
            found.append(f"'{char}' (use {latex})")

    if found:
        errors.append({
            "check": "unicode-math",
            "detail": f"Raw Unicode math symbol(s) outside LaTeX: {', '.join(found[:5])}. Wrap in $...$."
        })

    return errors


# ---------------------------------------------------------------------------
# Validation levels
# ---------------------------------------------------------------------------

def validate_extraction(file_path: str) -> list[dict]:
    """Validate extraction.yaml artifact from Step 1."""
    errors = []
    try:
        data = load_yaml(file_path)
    except Exception as e:
        return [{"check": "yaml-parse", "detail": f"Cannot parse YAML: {e}"}]

    required = ["source_slug", "title", "relevance_score", "sections", "entities_summary"]
    for field in required:
        if field not in data:
            errors.append({"check": "extraction-field", "detail": f"Missing required field: {field}"})

    rs = data.get("relevance_score", {})
    for dim in ["topic_fit", "data_density", "novelty"]:
        val = rs.get(dim)
        if val is not None and (not isinstance(val, int) or val < 1 or val > 3):
            errors.append({"check": "relevance-range", "detail": f"{dim} must be 1-3, got: {val}"})

    # Validate composite score and ingestion tier
    tf = rs.get("topic_fit", 0) or 0
    dd = rs.get("data_density", 0) or 0
    nv = rs.get("novelty", 0) or 0
    composite = rs.get("composite")
    if composite is not None and composite != tf + dd + nv:
        errors.append({"check": "composite-score", "detail": f"composite ({composite}) != topic_fit ({tf}) + data_density ({dd}) + novelty ({nv})"})

    tier = rs.get("ingestion_tier")
    if tier and tier not in ["full", "partial", "record-only"]:
        errors.append({"check": "ingestion-tier", "detail": f"Invalid ingestion_tier: {tier}"})
    if tier and composite is not None:
        expected = "full" if composite >= 7 else ("partial" if composite >= 4 else "record-only")
        override = rs.get("ingestion_tier_override")
        if not override and tier != expected:
            errors.append({"check": "ingestion-tier", "detail": f"ingestion_tier '{tier}' doesn't match composite {composite} (expected '{expected}'). Set ingestion_tier_override if intentional."})

    # Check entity data_depth values
    for section in data.get("sections", []):
        for entity in section.get("entities_mentioned", []):
            dd = entity.get("data_depth")
            if dd and dd not in ["full", "stub", "pass-through"]:
                errors.append({
                    "check": "data-depth",
                    "detail": f"Invalid data_depth '{dd}' for entity '{entity.get('name')}'"
                })

    return errors


def validate_plan(file_path: str, config_dir: str = None) -> list[dict]:
    """Validate plan.yaml artifact from Step 2."""
    errors = []
    try:
        data = load_yaml(file_path)
    except Exception as e:
        return [{"check": "yaml-parse", "detail": f"Cannot parse YAML: {e}"}]

    required = ["source_slug", "source_page_path"]
    for field in required:
        if field not in data:
            errors.append({"check": "plan-field", "detail": f"Missing required field: {field}"})

    # Check for duplicate slugs
    slugs = set()
    for entity in data.get("entities_to_create", []):
        slug = entity.get("slug", "")
        if slug in slugs:
            errors.append({"check": "duplicate-slug", "detail": f"Duplicate entity slug: {slug}"})
        slugs.add(slug)

    # Check entity types against known types
    valid_types = {"equipment", "process", "vendor", "fundamentals", "standard",
                   "rd_project", "analysis"}
    for entity in data.get("entities_to_create", []):
        et = entity.get("type", "")
        if et and et not in valid_types:
            errors.append({"check": "entity-type", "detail": f"Unknown entity type: {et}"})

    # Check scope_paths if taxonomy available
    if config_dir:
        tax_path = os.path.join(config_dir, "taxonomy.yaml")
        if os.path.exists(tax_path):
            taxonomy = load_yaml(tax_path)
            valid_paths = flatten_taxonomy(taxonomy)
            for entity in data.get("entities_to_create", []):
                sp = entity.get("scope_path", "")
                sp_clean = sp.rstrip("/")
                if sp and sp_clean not in valid_paths and sp not in valid_paths:
                    errors.append({
                        "check": "plan-scope-path",
                        "detail": f"Entity '{entity.get('name')}' has invalid scope_path: {sp}"
                    })

    return errors


def validate_page(file_path: str, config_dir: str = None) -> list[dict]:
    """Validate a single wiki page (structural checks only)."""
    errors = []

    # Line 1
    errors.extend(check_line1(file_path))

    # Frontmatter
    try:
        fm, body = load_frontmatter(file_path)
    except Exception as e:
        return errors + [{"check": "frontmatter-parse", "file": file_path, "detail": str(e)}]

    if not fm:
        errors.append({"check": "no-frontmatter", "file": file_path, "detail": "No frontmatter found"})
        return errors

    page_type = fm.get("type", "unknown")

    # Core field checks
    errors.extend(check_frontmatter_fields(fm, page_type, {}))
    errors.extend(check_meta_nesting(fm))
    errors.extend(check_id_format(fm))

    # Schema version
    if config_dir:
        schema_path = os.path.join(config_dir, "schema.yaml")
        if os.path.exists(schema_path):
            schema = load_yaml(schema_path)
            expected_sv = schema.get("schema_version", "")
            if expected_sv:
                errors.extend(check_schema_version(fm, expected_sv))

    # Scope path
    if config_dir:
        tax_path = os.path.join(config_dir, "taxonomy.yaml")
        if os.path.exists(tax_path):
            taxonomy = load_yaml(tax_path)
            valid_paths = flatten_taxonomy(taxonomy)
            errors.extend(check_scope_path(fm, valid_paths))

    # Filename
    errors.extend(check_filename(file_path))

    # Source-specific checks
    if page_type == "source":
        errors.extend(check_source_fields(fm))
        # Trust-boundary backstop (H-S3): heuristic injection scan (warning) +
        # committed-vs-handoff metadata assertion (hard, when a sidecar exists).
        errors.extend(check_source_injection(body))
        wiki_dir_src = _find_wiki_dir(file_path)
        errors.extend(check_trust_metadata_match(fm, file_path, wiki_dir_src))
        if config_dir:
            errors.extend(check_raw_file_exists(fm, wiki_dir_src))

    # Citation format checks (multi-source entity pages)
    errors.extend(check_citation_format(fm, body))

    # Tag format checks (Obsidian-safe kebab-case)
    errors.extend(check_tags(fm))

    # Math well-formedness (P1: split tokens, unbalanced delimiters)
    errors.extend(check_math_wellformed(body))

    # Unicode math outside LaTeX (C7: all math must use LaTeX)
    errors.extend(check_unicode_math(body))

    # Template section compliance (P3: all template sections present or Gap callout)
    if config_dir:
        errors.extend(check_template_sections(fm, body, config_dir))

    # Inline locator format (P4: raw PDF links only in source location column)
    errors.extend(check_locator_format(body, page_type))

    # Markdown link resolution — catches broken internal links
    wiki_dir_for_links = _find_wiki_dir(file_path)
    errors.extend(check_markdown_links(body, file_path, wiki_dir_for_links))

    # Add file path to all errors that don't have it
    for err in errors:
        if "file" not in err:
            err["file"] = file_path

    return errors


def validate_entities(wiki_dir: str, plan_path: str, config_dir: str = None) -> list[dict]:
    """Validate all entity pages referenced in the plan."""
    errors = []

    plan = load_yaml(plan_path)
    pages_to_check = []

    for entity in plan.get("entities_to_create", []):
        p = entity.get("path", "")
        full_path = os.path.join(os.path.dirname(wiki_dir), p) if not os.path.isabs(p) else p
        if os.path.exists(full_path):
            pages_to_check.append(full_path)
        else:
            errors.append({
                "check": "entity-missing",
                "detail": f"Entity page not found: {p}"
            })

    for entity in plan.get("entities_to_update", []):
        p = entity.get("path", "")
        full_path = os.path.join(os.path.dirname(wiki_dir), p) if not os.path.isabs(p) else p
        if os.path.exists(full_path):
            pages_to_check.append(full_path)

    for page_path in pages_to_check:
        errors.extend(validate_page(page_path, config_dir))

    # Check research leads filed for stub mentions
    leads_path = os.path.join(os.path.dirname(wiki_dir), "research", "leads.yaml")
    if os.path.exists(leads_path):
        leads = load_yaml(leads_path)
        if isinstance(leads, list):
            lead_entities = {l.get("entity", "").lower() for l in leads}
            for stub in plan.get("stub_mentions", []):
                if stub.get("lead_action") == "file":
                    name = stub.get("name", "").lower()
                    if name not in lead_entities:
                        errors.append({
                            "check": "missing-lead",
                            "detail": f"Stub mention '{stub.get('name')}' should have a research lead"
                        })

    return errors


def validate_full(wiki_dir: str, config_dir: str = None) -> list[dict]:
    """Full wiki consistency check."""
    errors = []

    # Special root files: structurally exempt from entity-page checks
    SPECIAL_ROOT_FILES = {"index.md", "log.md"}

    pages = collect_wiki_pages(wiki_dir)
    entity_pages = [
        p for p in pages
        if os.path.basename(p) not in SPECIAL_ROOT_FILES
    ]

    # Validate each entity page structurally
    for page in entity_pages:
        page_errors = validate_page(page, config_dir)
        errors.extend(page_errors)

    # Check file locations (entity pages only — root special files are exempt)
    for page in entity_pages:
        errors.extend(check_file_location(page, wiki_dir))

    # Check index.md exists
    index_path = os.path.join(wiki_dir, "index.md")
    if not os.path.exists(index_path):
        errors.append({"check": "missing-index", "detail": "wiki/index.md not found"})

    # Check log.md exists
    log_path = os.path.join(wiki_dir, "log.md")
    if not os.path.exists(log_path):
        errors.append({"check": "missing-log", "detail": "wiki/log.md not found"})

    # Check general overview exists
    general_path = os.path.join(wiki_dir, "overviews", "general.md")
    if not os.path.exists(general_path):
        errors.append({"check": "missing-general-overview", "detail": "wiki/overviews/general.md not found"})

    # First-mention linking (C1) — cross-page check, requires full wiki context
    entity_names = collect_entity_names(wiki_dir)
    if entity_names:
        for page in pages:
            try:
                fm, body = load_frontmatter(page)
            except Exception:
                continue
            current_file = os.path.basename(page)
            errors.extend(check_first_mention_linking(body, entity_names, current_file))

    # Count reconciliation (H1) — index.md and general.md counts vs actual
    errors.extend(check_count_reconciliation(wiki_dir))

    # Overview index completeness (H2) — each overview lists all its entities
    errors.extend(check_overview_index_completeness(wiki_dir, config_dir))

    # Metadata constancy (H5) — project_id identical across all pages
    errors.extend(check_metadata_constancy(pages))

    return errors


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Wiki pipeline structural validator")
    parser.add_argument("--level", required=True,
                        choices=["extraction", "plan", "page", "entities", "full"],
                        help="Validation level to run")
    parser.add_argument("--file", help="File to validate (extraction, plan, page levels)")
    parser.add_argument("--dir", help="Wiki directory (entities, full levels)")
    parser.add_argument("--plan", help="Plan YAML file (entities level)")
    parser.add_argument("--config-dir", help="Config directory with schema.yaml and taxonomy.yaml")

    args = parser.parse_args()

    errors = []

    if args.level == "extraction":
        if not args.file:
            print("Error: --file required for extraction level", file=sys.stderr)
            sys.exit(2)
        errors = validate_extraction(args.file)

    elif args.level == "plan":
        if not args.file:
            print("Error: --file required for plan level", file=sys.stderr)
            sys.exit(2)
        errors = validate_plan(args.file, args.config_dir)

    elif args.level == "page":
        if not args.file:
            print("Error: --file required for page level", file=sys.stderr)
            sys.exit(2)
        errors = validate_page(args.file, args.config_dir)

    elif args.level == "entities":
        if not args.dir or not args.plan:
            print("Error: --dir and --plan required for entities level", file=sys.stderr)
            sys.exit(2)
        errors = validate_entities(args.dir, args.plan, args.config_dir)

    elif args.level == "full":
        if not args.dir:
            print("Error: --dir required for full level", file=sys.stderr)
            sys.exit(2)
        errors = validate_full(args.dir, args.config_dir)

    # Output
    result = {
        "level": args.level,
        "errors": errors,
        "error_count": len(errors),
        "passed": len(errors) == 0
    }

    print(json.dumps(result, indent=2))
    sys.exit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
