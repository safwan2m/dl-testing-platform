# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

A self-hosted, containerized testing platform for self-study. Users take timed tests (MCQ and fill-in-the-blank) with questions stored in SQLite. Full spec is in `spec.md`.

## Running Locally

```bash
py -m pip install -r requirements.txt
py app.py          # http://localhost:5000
```

The DB is auto-created and seeded with 168 pre-loaded questions on first run.

## Docker

```bash
docker compose up --build
```

Data persists in `./data/questions.db` via a volume mount.

## Python

Use `py` (not `python` or `python3`) for all Python commands on this machine.

## Architecture

- `app.py` — Flask app; routes, DB helpers, answer-matching logic, seeding on startup
- `data.py` — All pre-loaded Q&A as a Python list of dicts (168 questions: Transformer Models + Agentic AI)
- `questions.db` — SQLite DB with two tables: `questions` and `test_sessions`
- `templates/` — Jinja2 templates; `base.html` is the layout shell
- `static/style.css` — All styling (CSS custom properties, no framework)
- `static/app.js` — Timer countdown, MCQ highlight, progress counter, submit confirmation

## Key Behaviours

- **Seeding**: `seed_questions()` in `app.py` only inserts if the table is empty, so it's idempotent.
- **Answer matching**: `match_answer()` does case-insensitive comparison for MCQ and normalised (strip spaces/dashes/underscores, lowercase) comparison for fill-in-the-blank.
- **Timer enforcement**: client-side JS auto-submits at 0 s; server adds a 10 s grace window before marking a submission as `LATE`.
- **Sessions**: identified by UUID in the URL — no Flask session cookie needed. A submitted session redirects to `/results/<id>` on re-visit.
- **Adding questions**: `/input` form supports both types; uses `<datalist>` for topic autocomplete.
