# FieldCodex

> Domain-agnostic research-wiki framework powered by four specialized Claude agents.

## Project layout

| Path | Purpose |
|------|---------|
| `agents/` | Agent prompts (`.md`) and Python tooling (`validate.py`, `research.py`) |
| `config/` | Project configuration -- `project.yaml` (name/slug), `focus.md` (domain focus), `taxonomy.yaml`, `sources.yaml`, `schema.yaml` |
| `config/templates/` | Wiki page templates (one per page type) |
| `docs/` | Operational specs -- handoff format, coherence-review methodology, reviewer metrics |
| `wiki/` | The knowledge wiki (agents populate it; validated against `config/schema.yaml`) |
| `inbox/candidates/` | Staged candidate sources awaiting triage |
| `research/leads.yaml` | Research lead queue |
| `tools/` | Utilities -- `rename.py` (rebrand the project in one command) |


## Key commands

```
python agents/validate.py --level full --dir wiki --config-dir config
python tools/rename.py "New Name" --dry-run
pip install -r requirements.txt
```

## Conventions

- Two canonical name tokens: `FieldCodex` (display) / `field-codex` (slug). Both are derived from `config/project.yaml`. Use `tools/rename.py` to change them.
- Never hardcode the project name -- always derive from `config/project.yaml`.
- Wiki pages must validate against `config/schema.yaml`.
- Only runtime dependency: `PyYAML>=6.0` (see `requirements.txt`).
- License: Apache-2.0.
