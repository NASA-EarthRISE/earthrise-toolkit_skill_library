# Helper scripts

`concept_note.py` — state, completeness, scoring, and rendering for the concept note. Requires `pyyaml`.

```bash
python scripts/concept_note.py init   --state concept-note-state.yaml
python scripts/concept_note.py merge  --state concept-note-state.yaml --patch patch.yaml   # validated
python scripts/concept_note.py status --state concept-note-state.yaml                      # % done + next 3 questions
python scripts/concept_note.py score  --state concept-note-state.yaml                      # weighted 1-5 score
python scripts/concept_note.py render --state concept-note-state.yaml --out concept-note.md [--final]
```
Run `python scripts/concept_note.py <cmd> --help` for options.
