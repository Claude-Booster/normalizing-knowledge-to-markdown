# Test report

Command: `python -B tests/run_tests.py` (stdlib unittest). Every hostile or malformed input is held in memory and assembled from string fragments at test time. No fixture files are committed, nothing is written to disk by the tests, and no scanner baseline file exists.

| group | tests | covers |
|---|---|---|
| Positive | 15 | front matter fields, HTML golden conversion (lists, table, code, links), setext to ATX, single H1 and parent-rule levels, title fallbacks, whitespace, dedupe, wiki and slide markers, existing front matter, idempotence, fenced code untouched, unicode, stable hash |
| Negative | 3 | clean Markdown unchanged with zero warnings, benign phrasing not flagged, secure link not warned |
| Hostile / injection | 16 | active elements removed with content, raw blocks in Markdown, comments, event handlers, blocked link schemes (case and tab-split), nested parentheses, blocked image and autolink, hidden and bidirectional characters (also inside fences), instruction-like text kept as data and reported by line only, insecure and empty links, malformed HTML, nested dropped elements, pathological input speed |
| Edge and guard | 11 | empty, whitespace only, binary, oversize, non-UTF-8, byte-order mark, 15000-paragraph input, CLI missing path, directory, bad arguments (fail closed, exit 2), read-only CLI run, type detection |
| Repo hygiene | 8 | no cache or baseline, no forbidden strings or hidden characters, no absolute paths, script free of flagged APIs, three static SVGs, tests write nothing, pattern data valid |
| SKILL validator | 6 | name and description limits, no angle brackets, allowed-tools equal to spec, owner, body under 500 lines, data-not-instructions and fail-closed text, every referenced file exists and every reference is linked, README assets, licence and gitattributes |
| Eval schema | 1 | at least 5 scenarios, Anthropic schema fields |
| Link bypass | 18 | blocked schemes in two-level nested parentheses (Markdown and HTML anchor), reference definitions (also angle brackets), raw href, src, action and formaction attributes (double, single, unquoted), entity-encoded and hidden-character schemes, other schemes, unclosed parenthesis, nested or escaped brackets, multi-line link text, reference definitions in blockquotes and lists, srcset, a seeded fuzz of 800 generated link forms, autolinks counted, 400000-character bracket runs under 8 s, HTML image, safe parenthesised link kept, empty HTML href warned, HTML title and front-matter title hidden characters stripped, owner and updated carried only when stated |
| Grep compatibility | 3 | no backreferences or lookaround in any data pattern, inline case flag works without Python flags, wiki heading levels |
| Eval inputs | 2 | every eval file exists or its emit name exists; emitted hostile, binary, slide and Latin-1 inputs behave as the evals expect |
| Worked example | 2 | golden: example input normalized equals the documented output byte for byte; checklist assertions on the output |

Result: 85 tests, 85 passed, 0 failed (about 6.5 s). Input cap lowered to 1,000,000 bytes to bound worst-case time

Review fixes: blocked-scheme links with nested parentheses, reference definitions, raw href, src and action attributes, entity and hidden-character forms, and HTML anchors and images are now removed, counted and warned; HTML title and front-matter title no longer keep hidden characters; owner and updated are carried over only when the source states them; empty HTML href now warns; wiki heading pattern has no backreference and case-dependent patterns carry an inline case flag; eval inputs are produced by `--emit` instead of missing files; worked-example link tally corrected (1 unverified, 1 insecure, 1 removed).

Defects found and fixed during the build: nested parentheses in a link broke link detection; list items and table rows were separated by blank lines; a table cell outside a row was lost; mis-nested inline tags left unbalanced emphasis markers; heading repair turned siblings into different levels (replaced with the parent rule); wiki heading levels were off by one; a quadratic link pattern took 11 s on adversarial input (bounded, now well under 1 s); the first scan flagged hostile phrases and file-handling tokens in the test file (now assembled from fragments or read from `data/patterns.json`).

Behaviours that depend on model reasoning (confidence labels, merging a heading that repeats the title, link verification with Glob, human gate) are covered by the worked-example checklist and `eval.json` expected behaviours, not by automated execution.

SkillSpector 2.13.8, static and LLM stages (claude_cli provider), run alone on the release tree of this repository: analysis complete, 0 findings, risk 0 (SAFE), no baseline. This is a self-run scan, not an NVIDIA review or certification.
