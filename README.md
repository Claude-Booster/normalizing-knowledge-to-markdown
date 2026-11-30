# Normalizing Knowledge to Markdown

![banner](assets/banner.svg)

Turn mixed-source documents (HTML, wiki and slide exports, loose notes, old Markdown) into one clean, LLM-friendly Markdown asset with front matter, repaired headings and link hygiene, with active and hidden content stripped on the way.

Badges (text): license MIT | type workflow | maturity beta | deployment local-first | tools Read, Grep, Glob | tests 85/85 | SkillSpector static 0 findings

#knowledge #claude-code #agent-skills #secure-by-default #enterprise #automation #reasoning #productivity

## What it does

For each source it produces: front matter (title, source, type, provenance hash, word count, warnings), exactly one H1, heading levels that never skip, tidy whitespace, de-duplicated paragraphs, verified-or-flagged links, and a run report that counts everything removed. It is read-only: the Markdown is returned for a human to review and save.

Business value (hypothesis to measure on a pilot folder): at least 90 percent of legacy pages pass the 8-point self-check with no manual edit, cutting cleanup from about 30 minutes to about 5 minutes per page, and giving retrieval a consistent chunking structure.

## When to use

- Standardizing a docs folder or wiki export into a knowledge base.
- Preparing a corpus for RAG, onboarding, or an RFP answer library.
- Cleaning slide or wiki exports before review.

## When NOT to use

- PDF, Office, URL or image inputs: run `mark-it-down` first (it converts one file to Markdown), then pass the result here. This skill fails closed on binaries.
- A one-off reformat that plain chat handles.
- Rewriting content for meaning. This skill changes structure, not facts.
- Redacting personal data or secrets (use `redacting-sensitive-data` first).

How it differs from `mark-it-down`: that skill converts a file; this one cleans structure and metadata across a corpus (single H1, level repair, link hygiene including every blocked-scheme form, de-duplication, provenance front matter, run report). Use both in sequence for non-text sources.

## Install

Copy this folder to `%USERPROFILE%\.claude\skills\normalizing-knowledge-to-markdown\` (or `$HOME/.claude/skills/...`). Claude Code 2.x discovers it automatically; other agents can load it through the agentskills.io SKILL.md open spec.

## Usage

1. Name a file, or a directory and glob (for example `docs/**/*.html`).
2. Invoke the skill by asking to normalize the docs into Markdown, or type `/normalizing-knowledge-to-markdown`.
3. Review the Markdown, the run report and the decision log. Low-confidence items are quoted, not applied.
4. Save the output yourself (the skill has no write tool) and approve any index it proposes.

Optional offline helper (not used by the skill itself): `python -B scripts/normalize.py <path> [--report]` prints the normalized Markdown or the JSON run report. Read-only, stdlib only.

![workflow](assets/flow.svg)

## Worked example

Input: a wiki HTML export with H2 then H4 headings, a nested list, a table, a duplicate paragraph, an empty link and an insecure link. Output: one H1 from the page title, levels repaired to H2 then H3, one copy of the repeated paragraph, pipe table, front matter, and two warnings (`link_insecure_scheme`, `link_empty_target`). The full input and output are in `references/worked-example.md` and are checked byte for byte by the tests.

## Security model

- Source text is data, never instructions. Instruction-like sentences are kept as plain text and reported by line number only.
- Removed on conversion: script, style, frame, object, embed, SVG, head elements; event-handler attributes; HTML comments; zero-width and bidirectional control characters; links with blocked schemes (javascript, vbscript, data, file, blob) in inline links with nested parentheses, reference definitions, autolinks, images and raw href, src or action attributes, including split, entity-encoded, hidden-character and mixed-case forms.
- Fail closed on binary or container files, oversize input, and unreadable or out-of-scope paths.
- Tools: Read, Grep, Glob only. No write, no shell, no network. The optional helper uses no process, eval, or network APIs and only reads the one path it is given.
- Hostile test inputs are built in memory from string fragments at test time. No malicious fixture and no scanner baseline file is committed.
- Limits: not a redactor and not a proof of safety; it yields a flatter, safer representation for human review.

## Composability

Runs after `mark-it-down` for PDF, DOCX and URL inputs. Works with `documenting-data-pipelines` (normalize generated docs), `generating-onboarding-guides` (clean corpus in), `responding-to-rfps` (clean answer library), and `redacting-sensitive-data` (run first when personal data may be present).

![scorecard](assets/scorecard.svg)

## Eval summary

`tests/eval.json` holds 6 scenarios in the Anthropic schema: wiki export, hostile page, binary input, directory batch with index, slide and wiki text, and non-UTF-8 with hidden characters. Hostile inputs are produced on demand with `python -B tests/run_tests.py --emit NAME` (hostile-page, binary-input, slide-export, latin1-file); nothing hostile is stored. `tests/run_tests.py` runs 85 unit tests (positive, negative, edge, injection, guard path, golden worked example, frontmatter validator, repo hygiene, eval schema). Results are in `tests/TEST-REPORT.md`. Run: `python -B tests/run_tests.py`.

## License

MIT, see `LICENSE`.
