---
name: solution-concept-note
description: Builds a complete EarthRISE Solution Concept Note by listening across a Claude Project chat and dropped documents, extracting every bracketed field of the concept note form (title, leads, tier, Center check, EarthRISE objectives, problem/need, tasks, source, outcomes, approach, partners, users, scope, LOE, timeframe, considerations) plus the Concept Decision Support scoring sheet, prompting only for what is missing, and rendering the finished note. Use when someone is scoping a new project or opportunity, says concept note, solution concept, scope this project, fill out the concept form, tier recommendation, decision support score, or drops a proposal, email, or partner request and wants it turned into a concept note.
---

# Solution Concept Note Builder

## Purpose
Turn the messy early scoping of an EarthRISE opportunity (chat, emails, slides, partner requests, prior notes) into a complete, review-ready **Solution Concept Note** in the program's standard form. The skill runs in the background of a Claude Project: every turn it captures what it hears into a shared state file, keeps a running completeness check, asks for missing fields a few at a time, and renders the note on request. Scores and math come from `scripts/concept_note.py`, never from prose.

## Inputs
- `partner.request` — the need, the partner, the decision, the AOI, or a forwarded request (pasted or attached).
- `report.md` — any supporting documents dropped into the Project (proposals, workshop notes, prior concept drafts, emails).
- `project.plan` — optional existing `solution-profile.yaml` from `sco-toolkit-orchestrator`; reused, never re-asked.

## Outputs
- `project.plan` — `concept-note.md`: the Solution Concept Note in form order (header, objectives, Concept Summary, LOE, timeframe, considerations, references, Concept Decision Support Tool with criterion means and Total Weighted Score). State lives in `concept-note-state.yaml`.
- `issue.list` — Open items: unanswered required fields, draft fields to confirm, unscored criteria, and sign-offs still needed.

## Files
- `references/field-schema.yaml` — every field: id, label, required, the one question to ask, extraction cues. **Authoritative field list.**
- `references/earthrise-goals.yaml` — the only valid objective ids (1.1–3.2).
- `references/signoff-roster.yaml` — PoC roles for the "Approved by" check-off.
- `references/state.example.yaml` — a part-filled worked example.
- `references/project-setup.md` — how to attach this skill to a Claude Project so it listens all the time.

## Steps

### A. Start (once per project)
1. Look for `concept-note-state.yaml` in the Project or conversation. If it exists, load it and **never re-ask** anything already filled.
2. If not, run `python scripts/concept_note.py init --state concept-note-state.yaml`. If a `solution-profile.yaml` exists, map it first: `meta.solution_title → title`, `meta.solution_manager → solution_manager`, `impact.problem_statement → problem_need`, `stakeholders → external_stakeholders`, `user_groups → intended_users`, `milestones → timeframe`. Tag these `PROFILE`.
3. Tell the user in one line: the note is being tracked, they can keep talking or drop documents, and the commands are `/concept status`, `/concept draft`, `/concept score`, `/concept final`.

### B. Listen (every turn, silently)
4. Read the user's message and any new document. For each field in `field-schema.yaml`, check its `cues`. When content clearly answers a field, write a patch:
   ```yaml
   fields:
     problem_need: {value: "...", source: "DOC:partner_email.pdf"}
   ```
   Source tags: `USER` (said in chat), `DOC:<filename>` (from a document), `STAKEHOLDER` (user says a partner said it), `PROFILE`, `AI-DRAFT` (you synthesized it), `ASSUMPTION`.
5. Merge with `python scripts/concept_note.py merge --state concept-note-state.yaml --patch patch.yaml`. If the merge is rejected (bad objective id, score outside 1–5, unknown field), fix the patch; do not bypass the script.
6. Overwrite a confirmed field only when the user gives newer information, and say so in one line ("Updated timeframe: 12 → 14 months").
7. Do not interrupt the conversation for every capture. Append at most a one-line footer when something was captured: `Concept note: 14/19 required · captured problem_need, loe`.

### C. Prompt (when there is a natural pause, or the user asks)
8. Run `status`. Ask the `next_questions` it returns, **max 3 per turn**, required fields first, in form order. Offer a draft answer where you can ("Based on the ODSI request, Source looks like: *initiated through the ODSI program office*. Correct?").
9. For `objectives`, propose ids from `earthrise-goals.yaml` with a one-phrase reason each; the user confirms.
10. For `tier_recommendation`, propose a tier with the reason (number of NASA programs, external stakeholders, LOE/budget), then ask the user to confirm against the current Tier Reference Chart. If the chart isn't in the Project, ask for it; never invent tier thresholds.
11. For the scoring sheet, ask for each 1–5 score **with** its explanation. You may suggest a score as `AI-DRAFT` with reasoning drawn from captured fields, but the user (or stakeholders) must confirm. Then run `score` and report criterion means and the weighted total exactly as printed.
12. If the user says `fast` or `just draft it`, draft every empty narrative field from what's captured as `AI-DRAFT`, merge, and list what must be validated.

### D. Render
13. `/concept draft` → `render --out concept-note.md` (keeps provenance tags and the Open items list). Deliver it as a Docs artifact when that type is available, otherwise send the file.
14. `/concept final` → `render --final`. The script refuses if required fields are empty, drafts are unconfirmed, or scores are missing; report what's blocking. Use `--allow-gaps` only when the user explicitly accepts the gaps, and list them in the reply.
15. Write the latest `concept-note-state.yaml` and `concept-note.md` back to the Project so the next session resumes from them.

## Narrative rules
- Problem/Need: 1 paragraph — who has the need, what decision it affects, what fails without it, what EarthRISE will do about it.
- Tasks: numbered, each starting with an action verb; separate EarthRISE work from partner-led work.
- Proposed Approach: use the default headings from the schema unless the user changes them; the script renumbers 1..n (fixes gaps like 1-2-3-4-6).
- Concept Summary total stays within 1–3 pages; tighten wording rather than drop fields.
- LOE: one row per team with FTE and a one-clause description; the script prints the total.

## Guardrails
- Never invent people, PoC sign-offs, dates, partner names, agreements, budgets, FTEs, or scores. Empty stays `[TBD]`; unknown partners use placeholders like `<<state agency>>`.
- Never compute the weighted score in prose; always use `score`/`render`.
- Never mark a sign-off checked unless the user states that role approved and gives a date.
- Never present `AI-DRAFT` content as stakeholder evidence; it shows a tag until confirmed.
- Don't write PII, CUI, export-controlled locations, or partner-restricted data into the state file; warn and use placeholders if pasted. Keep reviewer names in the Project copy only, never in the public library repo.
- Scope: this skill writes the concept note. For a full results framework, hand off to `sco-01-designing-for-impact`; for a partner progress update, use `partner-status-brief`.

## Example
**Input (dropped doc + chat):** "ODSI wants user research before they build a CSDA foundation model. 14 months, CONUS. Data Science ~1 FTE, Science 3, GIT 1.2, EIA 0.75, Comms 2, Solution coordination 3."
**Captured:** `source`, `problem_need` (DOC), `scope_geography`, `timeframe`, `loe` (USER); proposed objectives 1.1, 1.2, 1.5, 2.1, 2.3 and Tier 2 for confirmation.
**Prompt:** "3 things still needed: (1) working title, (2) Science Lead, (3) Solution Manager."
**After scoring (2,5 · 3,4,1 · 5,4,4,5,5):** `score` → 3.50 · 2.67 · 4.60 → **Total 3.5 / 5**. Full worked state: `references/state.example.yaml`.

## Hand-offs
- Upstream: `sco-toolkit-orchestrator` (`solution-profile.yaml`), `sco-04-stakeholder-mapping` (stakeholders), `sco-05-needs-assessment` (needs, users).
- Downstream: approved note → `sco-01-designing-for-impact` (results framework), `sco-03-economic-impact-assessment` (EIA plan), `sco-10-implementation-monitoring-plan` (work plan from LOE/timeframe), `partner-status-brief`.
