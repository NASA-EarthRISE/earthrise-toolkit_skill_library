# Solution Concept Note Builder

![status](https://img.shields.io/badge/skill-draft-lightgrey) ![domain](https://img.shields.io/badge/domain-Solution__Management-purple)

**What:** Fills the EarthRISE Solution Concept Note form, every bracketed field plus the Concept Decision Support scoring sheet, from a running Project conversation and the documents you drop in. Prompts only for what's missing; renders the finished note.
**When to use:** scoping a new project or opportunity; "concept note", "solution concept", "fill out the concept form", "tier recommendation", "decision support score"; or dropping a partner request and asking for a concept note.
**Owner:** @MayerT1 · **Maintainers:** @MayerT1

## Install
- **Claude Code:** copy this folder to `~/.claude/skills/solution-concept-note/`.
- **Claude app:** `python scripts/package_skill.py Solution_Management/solution-concept-note` → upload the zip in Claude's skills settings.
- **Always-on in a Project:** see [`references/project-setup.md`](references/project-setup.md) (paste-ready Project instructions).

## How it works
```mermaid
flowchart LR
  A[Chat + dropped docs] -->|cues per field| B[patch.yaml]
  B -->|concept_note.py merge, validated| C[(concept-note-state.yaml)]
  C -->|status| D[≤3 questions for gaps]
  D --> A
  C -->|score| E[criterion means + weighted total]
  C -->|render / --final| F[concept-note.md]
```
Every value carries provenance (`USER`, `DOC:<file>`, `STAKEHOLDER`, `PROFILE`, `AI-DRAFT`, `ASSUMPTION`). `--final` refuses to render while required fields, draft confirmations, or scores are missing.

## Inputs → Outputs
| In | Out |
|---|---|
| `partner.request`, `report.md`, optional `project.plan` (solution-profile.yaml) | `project.plan` (concept-note.md), `issue.list` (open items) |

## Commands
| Command | Does |
|---|---|
| `/concept status` | % of required fields done, what's draft, next 3 questions |
| `/concept score` | Walks the 1–5 scoring sheet; prints criterion means + Total Weighted Score |
| `/concept draft` | Renders the note with provenance tags + Open items |
| `/concept final` | Clean, submission-ready note (blocked until complete) |

## Example
Prompt: *"Here's ODSI's request (attached). 14 months, CONUS, Data Science 1 FTE, Science 3, GIT 1.2…"*
Result: fields captured with `DOC:`/`USER` tags, objectives 1.1/1.2/1.5/2.1/2.3 and Tier 2 proposed for confirmation, then "3 things still needed: title, Science Lead, Solution Manager." Scores 2,5 · 3,4,1 · 5,4,4,5,5 → **3.5 / 5**. See `references/state.example.yaml`.

## Chains with
- Upstream: `sco-toolkit-orchestrator`, `sco-04-stakeholder-mapping`, `sco-05-needs-assessment`
- Downstream: `sco-01-designing-for-impact`, `sco-03-economic-impact-assessment`, `sco-10-implementation-monitoring-plan`, `partner-status-brief`

## Changelog
- 0.1.0: initial draft; schema for all form fields, validated state merge, scoring, renderer, Project setup guide.
