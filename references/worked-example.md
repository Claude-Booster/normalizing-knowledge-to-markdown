# Worked example

A wiki export (`kb-export.html`) goes in; one clean Markdown asset comes out. The two blocks below are checked byte for byte by `tests/run_tests.py` (WorkedExampleTests), so they are real behaviour, not illustration.

## Input

~~~html
<html><head><title>VPN Access Runbook</title></head><body>
<div class="wiki-content"><h2>VPN access runbook</h2>
<h4>Before you start</h4>
<p>You need an <b>approved ticket</b>. See <a href="http://wiki.example.com/access">the access policy</a> and the <a href="/docs/vpn-faq">FAQ</a>.</p>
<ul><li>Laptop enrolled in device management</li><li>MFA set up<ul><li>Authenticator app</li></ul></li></ul>
<h4>Steps</h4>
<ol><li>Open the client</li><li>Choose <code>corp-eu</code></li></ol>
<p>Contact the service desk if the connection drops twice in a row.</p>
<table><tr><th>Region</th><th>Gateway</th></tr><tr><td>EU</td><td>corp-eu</td></tr></table>
<p>Contact the service desk if the connection drops twice in a row.</p>
<p><a href="">Old link</a></p>
</div></body></html>
~~~

## Output

~~~markdown
---
title: "VPN Access Runbook"
source: "kb-export.html"
source_type: html
source_sha256: fb803290b4fe
normalized_with: normalizing-knowledge-to-markdown 0.1.0
word_count: 75
warnings: 2
---

# VPN Access Runbook

## VPN access runbook

### Before you start

You need an **approved ticket**. See [the access policy](http://wiki.example.com/access) and the [FAQ](/docs/vpn-faq).

- Laptop enrolled in device management
- MFA set up
  - Authenticator app

### Steps

1. Open the client
2. Choose `corp-eu`

Contact the service desk if the connection drops twice in a row.

| Region | Gateway |
| --- | --- |
| EU | corp-eu |

Old link
~~~

## What the run did

| Rule | Evidence |
| --- | --- |
| Single H1 from the page title (no H1 in the source) | `# VPN Access Runbook` inserted |
| Heading levels repaired (source jumped H2 to H4) | `####` became `###` (2 headings adjusted) |
| Duplicate paragraph removed once | the service-desk sentence appears once |
| Table, nested list, ordered list, code span converted | pipe table, indented bullet, `1.` `2.` |
| Empty link target dropped to plain text, flagged | `Old link`, warning `link_empty_target` |
| Insecure link kept but flagged | warning `link_insecure_scheme` (2 warnings in total) |
| Head block removed | the `head` element is a dropped element class |

## Reasoning layer (not scriptable)

The helper cannot judge these, so the agent does and labels each with a confidence:

- Is `## VPN access runbook` a duplicate of the H1? Proposed: merge, confidence medium, needs a human glance.
- Does `/docs/vpn-faq` resolve? Glob finds no such file in the corpus, so it is listed as unverified, never "fixed".
- Suggested `tags` and `summary` for the front matter are proposals only, marked `proposed`, never silently written.

## Self-check result (agent)

Single H1: pass. No skipped levels: pass. Active content in output: none. Links seen: 3 (1 relative and unverified: `/docs/vpn-faq`; 1 insecure: the access policy; 1 removed: the empty target). Fenced code untouched: n/a. Gaps flagged: yes.
