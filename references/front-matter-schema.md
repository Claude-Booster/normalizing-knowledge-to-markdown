# Front matter schema

Written as YAML between `---` lines, first in the file. Strings that may contain colons or quotes are written as JSON strings (valid YAML).

| Field | Required | Source | Rule |
| --- | --- | --- | --- |
| `title` | yes | R6 | Matches the single H1. |
| `source` | yes | file name only | No directory path, so the asset stays portable. |
| `source_type` | yes | R1 | html, markdown, or text. |
| `source_sha256` | yes | first 12 hex of the SHA-256 of the raw source bytes | Provenance and change detection. |
| `normalized_with` | yes | skill name and version | Traceability. |
| `word_count` | yes | body words | Sanity check and chunking hint. |
| `warnings` | yes | count | Details live in the run report, not in the file. |
| `tags` | no | agent | Only if grounded in the text; each entry marked `proposed` until a human accepts. |
| `summary` | no | agent | One sentence quoted or paraphrased from the text; `proposed` until accepted. |
| `owner`, `updated` | no | source only | Copied only when the source states them. Never inferred. |

Absent fields are omitted, not filled with placeholders, and are listed as gaps in the run report.
