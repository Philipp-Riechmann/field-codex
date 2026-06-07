#!/usr/bin/env python3
"""Rebrand the whole repo in one command.

The project refers to itself through two canonical tokens, defined in
config/project.yaml:

    name: FieldCodex      # display name  (PascalCase)
    slug: field-codex     # slug / project_id / repo name (kebab-case)

This script reads the *current* tokens from project.yaml, then replaces them
with a new name (and its derived slug) across every text file in the repo, and
finally updates project.yaml itself. Because it reads the current tokens rather
than hard-coding "FieldCodex", it keeps working no matter how many times you
rename.

Usage:
    python tools/rename.py "New Name"            # apply
    python tools/rename.py "New Name" --dry-run  # preview, change nothing

After it runs, rename the repo's root folder by hand (a process can't rename its
own working directory) and update the GitHub remote if you've already pushed.
"""

import argparse
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("PyYAML is required: pip install pyyaml")

REPO_ROOT = Path(__file__).resolve().parent.parent
PROJECT_YAML = REPO_ROOT / "config" / "project.yaml"

# Directories never touched (vcs, caches, copyrighted/transient content).
SKIP_DIRS = {
    ".git", "__pycache__", ".obsidian", ".claude", "node_modules",
    "raw", "tmp", ".pytest_cache", ".venv", "venv",
}
# Only files we can safely treat as UTF-8 text are rewritten; anything that
# fails to decode is skipped, so binaries are never corrupted.


def slugify(name: str) -> str:
    """'My New Tool' -> 'my-new-tool'."""
    s = name.strip().lower()
    s = re.sub(r"[\s_]+", "-", s)
    s = re.sub(r"[^a-z0-9-]", "", s)
    s = re.sub(r"-+", "-", s).strip("-")
    return s


def load_current_tokens():
    data = yaml.safe_load(PROJECT_YAML.read_text(encoding="utf-8")) or {}
    name, slug = data.get("name"), data.get("slug")
    if not name or not slug:
        sys.exit(f"{PROJECT_YAML} must define both 'name' and 'slug'.")
    return name, slug


def iter_text_files():
    for path in REPO_ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.relative_to(REPO_ROOT).parts):
            continue
        yield path


def main():
    ap = argparse.ArgumentParser(description="Rebrand the repo to a new name.")
    ap.add_argument("new_name", help='New display name, e.g. "Field Atlas"')
    ap.add_argument("--dry-run", action="store_true",
                    help="Show what would change without writing.")
    args = ap.parse_args()

    old_name, old_slug = load_current_tokens()
    new_name = args.new_name.strip()
    new_slug = slugify(new_name)
    if not new_slug:
        sys.exit("Could not derive a slug from that name.")
    if (new_name, new_slug) == (old_name, old_slug):
        sys.exit("New name matches the current name; nothing to do.")

    print(f"Rename:  {old_name!r} -> {new_name!r}")
    print(f"Slug:    {old_slug!r} -> {new_slug!r}")
    print(f"Root:    {REPO_ROOT}\n")

    # Longer token first avoids partial overlaps; the two tokens don't overlap
    # here, but order-stability is cheap insurance.
    replacements = sorted(
        [(old_name, new_name), (old_slug, new_slug)],
        key=lambda p: len(p[0]), reverse=True,
    )

    changed = []
    for path in iter_text_files():
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue  # binary or unreadable — skip
        new_text = text
        for old, new in replacements:
            new_text = new_text.replace(old, new)
        if new_text != text:
            hits = sum(text.count(old) for old, _ in replacements)
            changed.append((path.relative_to(REPO_ROOT), hits))
            if not args.dry_run:
                path.write_text(new_text, encoding="utf-8")

    verb = "Would change" if args.dry_run else "Changed"
    total = sum(h for _, h in changed)
    for rel, hits in sorted(changed):
        print(f"  {verb}: {rel}  ({hits})")
    print(f"\n{verb} {total} occurrence(s) in {len(changed)} file(s).")
    if args.dry_run:
        print("Dry run — nothing written.")
    else:
        print(f"\nNext: rename the root folder to '{new_slug}' (or your preferred "
              f"form) by hand, and update the git remote if already pushed.")


if __name__ == "__main__":
    main()
