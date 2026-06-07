---
name: init
description: Guided first-time setup for FieldCodex
---

# FieldCodex Setup

Walk the user through initial configuration, step by step.

## Steps

1. Ask what domain/field they want to build a knowledge wiki for. Get a brief description of the field, what they care about most, and what is explicitly out of scope.
2. Help them edit `config/focus.md` with their domain description, scope boundaries, key topics, and priorities. Replace the placeholder headings with real ones. Each `## heading/` needs a Priority, In scope, Out of scope, and Routing rule. Leaf headings should be written as dense domain vocabulary for feed generation.
3. Help them set up `config/taxonomy.yaml` with a tree of categories that mirrors the headings they wrote in `focus.md`. Use kebab-case, leaf nodes as `{}`.
4. Help them configure `config/sources.yaml`:
   - Set `apis.crossref.mailto` to their email.
   - Replace the example feeds with real queries for their domain.
   - Fill in `trust_proxies.venue_whitelist` with authoritative journals/venues.
   - Optionally add competitors to watch.
5. Optionally rename the project: `python tools/rename.py "Their Name"`.
6. Run validation: `python agents/validate.py --level full --dir wiki --config-dir config`.
7. Summarize what was configured and suggest next steps (run the Editor agent to start discovering sources).

## Guidelines

- Be conversational, not overwhelming -- one step at a time.
- Show the current content of each config file before asking for changes.
- Provide domain-appropriate examples when helping fill in taxonomy and sources.
- When building feeds, use multi-word quoted phrases for precision and unquoted single terms for breadth.
- Validate after each major change to catch scope_path mismatches early.
- If the user is unsure about venues or feeds, suggest starting with two or three obvious ones -- they can expand later.
