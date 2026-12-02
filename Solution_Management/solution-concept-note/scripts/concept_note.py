#!/usr/bin/env python3
"""Deterministic helper for the solution-concept-note skill.

Keeps the concept note's running state in one YAML file, reports what is still
missing, computes the Concept Decision Support score, and renders the final
EarthRISE Solution Concept Note in Markdown.

Usage:
  python concept_note.py init   --state concept-note-state.yaml
  python concept_note.py merge  --state concept-note-state.yaml --patch patch.yaml
  python concept_note.py status --state concept-note-state.yaml [--json]
  python concept_note.py score  --state concept-note-state.yaml
  python concept_note.py render --state concept-note-state.yaml --out concept-note.md [--final] [--allow-gaps]

State file shape (see references/state.example.yaml):
  meta:   {schema_version, last_updated, status}
  fields: {<field_id>: {value, source, status}}   status: empty | draft | confirmed
  scores: {<item_id>: {score 1-5, explanation, source}}
  open_items: [str]
Provenance (source): USER | DOC:<filename> | STAKEHOLDER | PROFILE | AI-DRAFT | ASSUMPTION
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
REF = HERE.parent / "references"
SOURCES = ("USER", "STAKEHOLDER", "PROFILE", "AI-DRAFT", "ASSUMPTION")
TBD = "[TBD]"


def load_yaml(p: Path) -> dict:
    return yaml.safe_load(p.read_text(encoding="utf-8")) or {}


def schema() -> dict:
    return load_yaml(REF / "field-schema.yaml")


def goals() -> dict:
    out = {}
    for g in load_yaml(REF / "earthrise-goals.yaml")["goals"]:
        for o in g["objectives"]:
            out[o["id"]] = (g, o["text"])
    return out


def iter_fields(sch: dict):
    for sec in sch["sections"]:
        for f in sec["fields"]:
            yield sec, f


def score_items(sch: dict):
    for c in sch["scoring"]:
        for it in c["items"]:
            yield c, it


def empty(v) -> bool:
    return v is None or v == "" or v == [] or v == {}


# ---------------------------------------------------------------- init / merge
def cmd_init(a) -> int:
    p = Path(a.state)
    if p.exists() and not a.force:
        print(f"{p} exists; use --force to overwrite", file=sys.stderr)
        return 1
    sch = schema()
    state = {
        "meta": {"schema_version": sch["version"], "last_updated": dt.date.today().isoformat(),
                 "status": "in-progress"},
        "fields": {f["id"]: {"value": None, "source": None, "status": "empty"} for _, f in iter_fields(sch)},
        "scores": {it["id"]: {"score": None, "explanation": None, "source": None} for _, it in score_items(sch)},
        "open_items": [],
    }
    p.write_text(yaml.safe_dump(state, sort_keys=False, allow_unicode=True), encoding="utf-8")
    print(f"initialized {p}")
    return 0


def deep_merge(base, patch):
    if isinstance(base, dict) and isinstance(patch, dict):
        for k, v in patch.items():
            base[k] = deep_merge(base.get(k), v) if k in base else v
        return base
    return patch


def validate_state(state: dict) -> list[str]:
    sch = schema()
    ids = {f["id"]: f for _, f in iter_fields(sch)}
    gl = goals()
    errs = []
    for fid, fv in (state.get("fields") or {}).items():
        if fid not in ids:
            errs.append(f"unknown field '{fid}'")
            continue
        src = (fv or {}).get("source")
        if src and not (src in SOURCES or str(src).startswith("DOC:")):
            errs.append(f"{fid}: source '{src}' must be one of {SOURCES} or DOC:<file>")
        f, val = ids[fid], (fv or {}).get("value")
        if f["kind"] == "choice" and not empty(val) and str(val) not in f["options"]:
            errs.append(f"{fid}: '{val}' not in {f['options']}")
        if f["kind"] == "multi" and not empty(val):
            bad = [x for x in val if str(x) not in gl]
            if bad:
                errs.append(f"{fid}: unknown objective ids {bad}")
    for sid, sv in (state.get("scores") or {}).items():
        s = (sv or {}).get("score")
        if s is not None and not (isinstance(s, (int, float)) and 1 <= s <= 5):
            errs.append(f"score {sid}: {s} must be 1-5")
    return errs


def cmd_merge(a) -> int:
    p = Path(a.state)
    state = load_yaml(p)
    patch = load_yaml(Path(a.patch)) if a.patch != "-" else yaml.safe_load(sys.stdin.read())
    state = deep_merge(state, patch or {})
    for fv in state["fields"].values():  # keep status consistent with value
        if empty(fv.get("value")):
            fv["status"] = "empty"
        elif fv.get("status") in (None, "empty"):
            fv["status"] = "confirmed" if fv.get("source") not in ("AI-DRAFT", "ASSUMPTION") else "draft"
    errs = validate_state(state)
    if errs:
        print("merge rejected:\n  " + "\n  ".join(errs), file=sys.stderr)
        return 1
    state["meta"]["last_updated"] = dt.date.today().isoformat()
    p.write_text(yaml.safe_dump(state, sort_keys=False, allow_unicode=True), encoding="utf-8")
    print(f"merged into {p}")
    return 0


# ---------------------------------------------------------------- scoring
def compute_scores(state: dict) -> dict:
    sch = schema()
    scores = state.get("scores") or {}
    res, total, complete = {}, 0.0, True
    for c in sch["scoring"]:
        vals = [scores.get(it["id"], {}).get("score") for it in c["items"]]
        given = [v for v in vals if v is not None]
        mean = sum(given) / len(given) if len(given) == len(vals) else None
        complete &= mean is not None
        res[c["id"]] = {"title": c["title"], "weight": c["weight"], "mean": mean,
                        "missing": [it["id"] for it, v in zip(c["items"], vals) if v is None]}
        if mean is not None:
            total += mean * c["weight"]
    res["total"] = round(total, 2) if complete else None
    return res


def cmd_score(a) -> int:
    r = compute_scores(load_yaml(Path(a.state)))
    for k, v in r.items():
        if k == "total":
            continue
        m = f"{v['mean']:.2f}" if v["mean"] is not None else f"incomplete (missing {', '.join(v['missing'])})"
        print(f"{v['title']} (x{v['weight']}): {m}")
    print(f"Total Weighted Score: {r['total'] if r['total'] is not None else 'incomplete'} / 5")
    return 0


# ---------------------------------------------------------------- status
def compute_status(state: dict) -> dict:
    sch = schema()
    fields = state.get("fields") or {}
    rows, missing_req, drafts = [], [], []
    for sec, f in iter_fields(sch):
        fv = fields.get(f["id"]) or {}
        st = "empty" if empty(fv.get("value")) else fv.get("status", "draft")
        rows.append({"id": f["id"], "label": f["label"], "section": sec["title"],
                     "required": f["required"], "status": st, "source": fv.get("source")})
        if f["required"] and st == "empty":
            missing_req.append(f)
        if st == "draft":
            drafts.append(f["id"])
    req = [r for r in rows if r["required"]]
    done = sum(1 for r in req if r["status"] != "empty")
    sc = compute_scores(state)
    missing_scores = [m for k, v in sc.items() if k != "total" for m in v["missing"]]
    return {
        "required_filled": done, "required_total": len(req),
        "pct": round(100 * done / len(req)) if req else 100,
        "rows": rows, "drafts_to_confirm": drafts, "missing_scores": missing_scores,
        "next_questions": [f["ask"] for f in missing_req[:3]],
        "total_score": sc["total"],
        "complete": not missing_req and not missing_scores and not drafts,
    }


def cmd_status(a) -> int:
    s = compute_status(load_yaml(Path(a.state)))
    if a.json:
        print(json.dumps(s, indent=2))
        return 0
    icon = {"empty": "⬜", "draft": "🟡", "confirmed": "✅"}
    print(f"Concept note: {s['required_filled']}/{s['required_total']} required fields ({s['pct']}%)")
    cur = None
    for r in s["rows"]:
        if r["section"] != cur:
            cur = r["section"]
            print(f"\n{cur}")
        req = "*" if r["required"] else " "
        src = f" [{r['source']}]" if r["source"] else ""
        print(f"  {icon.get(r['status'], '?')} {req} {r['label']}{src}")
    print(f"\nScoring: {'missing ' + ', '.join(s['missing_scores']) if s['missing_scores'] else 'all items scored'}"
          f" · total = {s['total_score'] if s['total_score'] is not None else 'n/a'}")
    if s["drafts_to_confirm"]:
        print(f"Drafts to confirm: {', '.join(s['drafts_to_confirm'])}")
    if s["next_questions"]:
        print("\nNext questions:")
        for i, q in enumerate(s["next_questions"], 1):
            print(f"  {i}. {q}")
    print(f"\nREADY TO FINALIZE: {'yes' if s['complete'] else 'no'}")
    return 0


# ---------------------------------------------------------------- render
def tag(fv: dict, final: bool) -> str:
    src = (fv or {}).get("source")
    if final or not src or src in ("USER",) or str(src).startswith("DOC:") or src in ("STAKEHOLDER", "PROFILE"):
        return ""
    return f" `[{src}]`"


def as_lines(val) -> list[str]:
    if isinstance(val, list):
        return [str(x) for x in val]
    return [str(val)]


def render(state: dict, final: bool) -> str:
    sch = schema()
    gl = goals()
    F = state.get("fields") or {}
    v = lambda k: (F.get(k) or {}).get("value")  # noqa: E731
    t = lambda k: tag(F.get(k), final)  # noqa: E731
    txt = lambda k: (str(v(k)) if not empty(v(k)) else TBD) + t(k)  # noqa: E731
    out = []
    w = out.append

    w(f"**Solution Concept Title:** {txt('title')}\n")
    w(f"**Proposed Science Lead:** {txt('science_lead')}\n")
    w(f"**Proposed Solution Manager:** {txt('solution_manager')}\n")
    team = v("additional_team")
    w(f"**Additional Proposed Solution Team:** {', '.join(as_lines(team)) if not empty(team) else TBD}{t('additional_team')}\n")
    w(f"**Date Submitted:** {txt('date_submitted')}\n")
    rb = v("reviewed_by")
    w(f"**Reviewed by:** {', '.join(as_lines(rb)) if not empty(rb) else TBD}\n")

    w("**Approved by:** *(All needed PoCs will check off the document with a date)*\n")
    signed = {s.get("role"): s for s in (v("approvals") or [])}
    for r in load_yaml(REF / "signoff-roster.yaml")["roster"]:
        s = signed.get(r["role"], {})
        box = "x" if s.get("date") else " "
        who = f" — {s['name']}" if s.get("name") else ""
        when = f" ({s['date']})" if s.get("date") else ""
        w(f"- [{box}] {r['role']}{who}{when}")
    w("")
    w(f"**Tier Recommendation:** {txt('tier_recommendation')}\n")
    w("**Center(s) Check:** *(Briefly describe how all relevant stakeholders at Centers are aware of and in agreement with this concept)*\n")
    w(f"{txt('center_check')}\n")

    w("**Primary EarthRISE Goal(s) & Objective(s) this supports:**\n")
    objs = v("objectives") or []
    if objs:
        for oid in objs:
            w(f"- **Objective {oid}:** {gl[str(oid)][1]}")
        w(t("objectives").strip() + "\n" if t("objectives") else "")
    else:
        w(f"{TBD}\n")

    w("**Concept Summary:** *Concept summary should be 1-3 pages in length and address all the areas below:*\n")
    w("**Problem/Need:**\n")
    w(f"{txt('problem_need')}\n")

    w("# **Tasks:**\n")
    tasks = v("tasks")
    if empty(tasks):
        w(f"{TBD}\n")
    else:
        for i, x in enumerate(as_lines(tasks), 1):
            w(f"{i}. {x}")
        w(t("tasks") + "\n")
    w(f"**Source:** {txt('source')}\n")

    w("**Opportunity/Anticipated Outcomes and Impact:**\n")
    oc = v("outcomes_impact")
    if empty(oc):
        w(f"{TBD}\n")
    else:
        lines = as_lines(oc)
        w(lines[0] + "\n")
        if len(lines) > 1:
            w("Expected outcomes include:\n")
            for x in lines[1:]:
                w(f"* {x}")
        w(t("outcomes_impact") + "\n")

    w("**Proposed Approach:**\n")
    ap = v("approach") or []
    if not ap:
        w(f"{TBD}\n")
    for i, step in enumerate(ap, 1):  # always renumbered 1..n
        w(f"**{i}. {step.get('heading', TBD)}**\n")
        w(f"{step.get('text') or TBD}\n")
    if ap:
        w(t("approach"))

    ip = v("internal_partners")
    w(f"**Internal (NASA) Partners and Stakeholders:** {', '.join(as_lines(ip)) if not empty(ip) else TBD}{t('internal_partners')}\n")
    w("**Explanation for recommended TIER for approval authority:**\n")
    w(f"{txt('tier_explanation')}\n")
    ex = v("external_stakeholders")
    w(f"**Stakeholder(s) (External):** {', '.join(as_lines(ex)) if not empty(ex) else TBD}{t('external_stakeholders')}\n")
    w("**Intended Users / Beneficiaries:**\n")
    iu = v("intended_users")
    for x in (as_lines(iu) if not empty(iu) else [TBD]):
        w(f"- {x}")
    w(t("intended_users") + "\n")
    w(f"**Scope/Scale/Geography:** {txt('scope_geography')}\n")

    w("**Anticipated LOE (level and type of effort):**\n")
    loe = v("loe") or []
    if not loe:
        w(f"{TBD}\n")
    total_fte = 0.0
    for row in loe:
        fte = row.get("fte")
        total_fte += float(fte or 0)
        w(f"- [ ] {row.get('team', TBD)}: ~{fte if fte is not None else TBD} LOE {row.get('description') or ''}".rstrip())
    if loe:
        w(f"\n*Total ≈ {total_fte:g} FTE*{t('loe')}\n")
    w(f"**Expected/Desired timeframe:** {txt('timeframe')}\n")

    ac = v("additional_considerations")
    w("**Additional Considerations (optional):**\n")
    w(("\n".join(f"- {x}" for x in as_lines(ac)) if not empty(ac) else "None noted.") + t("additional_considerations") + "\n")
    rf = v("references")
    w("**References**\n")
    w(("\n".join(f"- {x}" for x in as_lines(rf)) if not empty(rf) else "None.") + "\n")

    # ---- Concept Decision Support Tool
    w("**Concept Decision Support Tool**\n")
    w("*NOTE: Completed by the relevant EarthRISE personnel with input from stakeholders. This is a screening tool, "
      "not an objective measure. Each criterion is scored 1–5 and then weighted.*\n")
    sc = compute_scores(state)
    S = state.get("scores") or {}
    for c in sch["scoring"]:
        w(f"| Criterion | Detailed Scoring Descriptors | Score (1-5) | Detailed Explanation |")
        w("| :---- | :---- | :---- | :---- |")
        for j, it in enumerate(c["items"]):
            s = S.get(it["id"]) or {}
            first = f"**{c['title']} ({int(c['weight'] * 100)}%)**" if j == 0 else ""
            score = s.get("score") if s.get("score") is not None else TBD
            src = "" if final or not s.get("source") or s.get("source") == "USER" else f" `[{s['source']}]`"
            w(f"| {first} | **{it['id']}. {it['label']}:** {it['descriptor']} | {score} | {s.get('explanation') or ''}{src} |")
        m = sc[c["id"]]["mean"]
        w(f"| **Score (criterion mean): {m:.2f}** | | | |\n" if m is not None else f"| **Score: {TBD}** | | | |\n")
    tot = sc["total"]
    w(f"**Total Weighted Score:** {tot if tot is not None else TBD} / 5\n")
    w("(Mission & Strategic Fit × 0.3) + (Technical Capacity/Feasibility/Stakeholder Readiness × 0.4) + "
      "(Key Selection Criteria × 0.3)\n")

    if not final:
        oi = state.get("open_items") or []
        st = compute_status(state)
        w("---\n### Open items (remove before submission)\n")
        for q in st["next_questions"]:
            w(f"- ❓ {q}")
        for d in st["drafts_to_confirm"]:
            w(f"- 🟡 Confirm draft field: `{d}`")
        for m in st["missing_scores"]:
            w(f"- ⬜ Score item {m}")
        for x in oi:
            w(f"- {x}")
    return "\n".join(out).replace("\n\n\n", "\n\n")


def cmd_render(a) -> int:
    state = load_yaml(Path(a.state))
    st = compute_status(state)
    if a.final and not st["complete"] and not a.allow_gaps:
        print("not ready for --final; run `status` (use --allow-gaps to override)", file=sys.stderr)
        return 1
    Path(a.out).write_text(render(state, a.final), encoding="utf-8")
    print(f"wrote {a.out} ({st['pct']}% required fields, total score {st['total_score']})")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init", help="create an empty state file")
    p.add_argument("--state", default="concept-note-state.yaml")
    p.add_argument("--force", action="store_true")
    p.set_defaults(fn=cmd_init)
    p = sub.add_parser("merge", help="merge a YAML patch into the state (validated)")
    p.add_argument("--state", default="concept-note-state.yaml")
    p.add_argument("--patch", required=True, help="patch file, or - for stdin")
    p.set_defaults(fn=cmd_merge)
    p = sub.add_parser("status", help="completeness report + next questions")
    p.add_argument("--state", default="concept-note-state.yaml")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_status)
    p = sub.add_parser("score", help="compute the weighted decision-support score")
    p.add_argument("--state", default="concept-note-state.yaml")
    p.set_defaults(fn=cmd_score)
    p = sub.add_parser("render", help="render the concept note markdown")
    p.add_argument("--state", default="concept-note-state.yaml")
    p.add_argument("--out", default="concept-note.md")
    p.add_argument("--final", action="store_true", help="strip provenance tags and open items")
    p.add_argument("--allow-gaps", action="store_true")
    p.set_defaults(fn=cmd_render)
    a = ap.parse_args()
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
