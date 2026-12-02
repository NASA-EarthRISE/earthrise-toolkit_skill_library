# Run the concept note builder inside a Claude Project

The skill works in any chat, but it shines in a **Claude Project**, where documents
and the running state persist across conversations.

## 1. Install the skill
- **Claude app:** `python scripts/package_skill.py Solution_Management/solution-concept-note`, then upload `dist/solution-concept-note.zip` under Settings → Capabilities → Skills.
- **Claude Code:** copy this folder to `~/.claude/skills/solution-concept-note/`.

## 2. Create the Project
Name it after the opportunity (e.g. "CSDA FM user research"). Paste this into the Project's **custom instructions**:

```text
This Project scopes one EarthRISE solution concept. Use the solution-concept-note skill in every conversation:
- On every message and every document added, capture concept-note fields into concept-note-state.yaml (via the skill's script) without interrupting me.
- End replies with one line showing concept-note progress, only when something new was captured.
- When I pause or ask, ask at most 3 questions for the missing required fields.
- Never invent names, dates, FTEs, sign-offs, or scores. Leave [TBD].
- Commands: /concept status · /concept draft · /concept score · /concept final.
- Save concept-note-state.yaml and concept-note.md back to the Project after each update.
```

## 3. Seed it
Drop in what you have: the partner email or request, slides, prior notes, the current
**Tier Reference Chart**, and, if you have one, `solution-profile.yaml` from the
co-development toolkit. Then just talk about the project.

## 4. Finish
`/concept status` until it says READY TO FINALIZE → `/concept final` → circulate the note
for PoC check-off. Record each sign-off in chat ("Social science approved 2026-12-10") so it is captured.
