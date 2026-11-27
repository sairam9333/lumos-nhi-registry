"""Session 5 — server-rendered dashboard (no JS framework, no build step).

Pages, all rendered by Jinja2 templates defined in this file:

  GET  /                            stats + orphan queue + owners list
  POST /dashboard/assign            approve a suggestion (form) ->
                                    the Session 3 assign_owner() path
  POST /dashboard/reject            reject a suggestion (form) ->
                                    audit_log entry only, nothing assigned
  GET  /dashboard/review/{owner_id} one owner's access-review page
  POST /dashboard/import-certspotter  Session 6 form -> the CertSpotter
                                    CT-log import (app.discovery), then
                                    redirects home with a result notice
  GET  /dashboard/provenance/{identity_id}  Session 7: the proof-chain
                                    page for one certificate — renders
                                    the same build_provenance() chain
                                    the JSON API returns, linked from
                                    the orphan queue and review pages

The dashboard is a thin skin over the same data layer and the same
assign_owner() function the JSON API uses — there is no second,
dashboard-only way to change ownership. Risk flags are recomputed here
with the same rules as app.main (plus orphan age, which is a display
concern), rather than stored.
"""
from __future__ import annotations

import json
from datetime import date, datetime

from fastapi import APIRouter, Form, HTTPException, Query
from fastapi.responses import HTMLResponse, RedirectResponse
from jinja2 import Environment

from app.discovery import import_domain
from app.models import connect
from app.ownership import assign_owner, build_provenance, suggest_owner

router = APIRouter()
env = Environment(autoescape=True)
REFERENCE_DATE = date(2026, 11, 22)

CSS = """
body { font-family: system-ui, sans-serif; margin: 2rem auto; max-width: 1100px;
       padding: 0 1rem; color: #1a1a1a; }
h1 { font-size: 1.5rem; } h2 { margin-top: 2rem; }
.cards { display: flex; gap: 1rem; flex-wrap: wrap; }
.card { border: 1px solid #ddd; border-radius: 8px; padding: 1rem 1.25rem; }
.card .n { font-size: 1.8rem; font-weight: 700; }
table { border-collapse: collapse; width: 100%; margin-top: 0.5rem; }
th, td { border: 1px solid #ddd; padding: 0.45rem 0.6rem; text-align: left;
         vertical-align: top; font-size: 0.92rem; }
th { background: #f5f5f5; }
.flag { display: inline-block; background: #fde8e8; color: #8a1f1f;
        border-radius: 4px; padding: 0 0.35rem; margin: 0.1rem 0;
        font-size: 0.8rem; }
.evidence { margin: 0.2rem 0 0 1rem; padding: 0; font-size: 0.85rem; color: #444; }
input[type=text] { width: 9rem; }
button { cursor: pointer; }
.muted { color: #666; font-size: 0.88rem; }
.notice { border: 1px solid #b7d8b7; background: #eef7ee; border-radius: 8px;
          padding: 0.7rem 1rem; margin: 1rem 0; }
.ct { display: inline-block; background: #e8eefc; color: #1f3a8a;
      border-radius: 4px; padding: 0 0.35rem; font-size: 0.8rem; }
.warn { border: 1px solid #e3c878; background: #fdf6e0; border-radius: 8px;
        padding: 0.7rem 1rem; margin: 1rem 0; }
.step { border: 1px solid #ddd; border-radius: 8px; padding: 0.8rem 1rem;
        margin: 0.6rem 0; }
.step h3 { margin: 0 0 0.3rem 0; font-size: 1.02rem; }
.status { display: inline-block; background: #eef0f3; color: #333;
          border-radius: 4px; padding: 0 0.35rem; font-size: 0.8rem; }
"""

HOME = env.from_string("""
<!doctype html><html><head><meta charset="utf-8">
<title>NHI Registry</title><style>{{ css }}</style></head><body>
<h1>NHI Registry — non-human identity governance</h1>
{% if notice %}<div class="notice">{{ notice }}</div>{% endif %}
<div class="cards">
  <div class="card"><div class="n">{{ stats.total }}</div>identities</div>
  <div class="card"><div class="n">{{ stats.orphans }}</div>orphaned</div>
  <div class="card"><div class="n">{{ stats.by_status.get('owned', 0) }}</div>owned</div>
  {% for t, n in stats.by_type.items() %}
  <div class="card"><div class="n">{{ n }}</div>{{ t }}</div>
  {% endfor %}
</div>

<h2>Import real certificates</h2>
<p class="muted">Pull a domain's real certificates from the public
Certificate Transparency logs (via CertSpotter). They arrive as orphans —
the logs prove a cert exists, never who owns it.</p>
<form method="post" action="/dashboard/import-certspotter">
  <input type="text" name="domain" placeholder="github.com" required
         style="width:14rem">
  <button type="submit">Import certificates</button>
</form>

<h2>Orphan queue ({{ orphans|length }})</h2>
<table>
<tr><th>Identity</th><th>Privilege</th><th>Created (age)</th><th>Risk flags</th>
    <th>Suggested owner</th><th>Action</th></tr>
{% for o in orphans %}
<tr>
  <td><strong>{{ o.name }}</strong><br><span class="muted">{{ o.type }} · {{ o.source }}</span>
  {% if o.detail.get('source') == 'certspotter' or o.source == 'certspotter' %}<br><span class="ct">via Certificate Transparency</span>{% endif %}
  {% if o.type == 'certificate' %}<br><a href="/dashboard/provenance/{{ o.id }}">provenance</a>{% endif %}</td>
  <td>{{ o.privilege_level }}</td>
  <td>{{ o.created_at }}<br><span class="muted">{{ o.age_days }} days</span></td>
  <td>{% for f in o.risk_flags %}<span class="flag">{{ f }}</span> {% endfor %}</td>
  <td>
  {% if o.suggestion %}
    <strong>{{ o.suggestion.owner_name }}</strong> ({{ o.suggestion.team }})<br>
    confidence {{ o.suggestion.confidence }}/100 · rule: {{ o.suggestion.rule }}
    <ul class="evidence">{% for e in o.suggestion.evidence %}<li>{{ e }}</li>{% endfor %}</ul>
  {% else %}
    <span class="muted">no rule matched — manual investigation</span>
  {% endif %}
  </td>
  <td>
  {% if o.suggestion %}
    <form method="post" action="/dashboard/assign">
      <input type="hidden" name="identity_id" value="{{ o.id }}">
      <input type="hidden" name="owner_id" value="{{ o.suggestion.owner_id }}">
      <input type="text" name="approved_by" placeholder="your name" required>
      <button type="submit">Approve</button>
    </form>
    <form method="post" action="/dashboard/reject" style="margin-top:0.3rem">
      <input type="hidden" name="identity_id" value="{{ o.id }}">
      <input type="hidden" name="owner_id" value="{{ o.suggestion.owner_id }}">
      <input type="text" name="rejected_by" placeholder="your name" required>
      <button type="submit">Reject</button>
    </form>
  {% else %}<span class="muted">—</span>{% endif %}
  </td>
</tr>
{% endfor %}
</table>

<h2>Owners</h2>
<table>
<tr><th>Owner</th><th>Team</th><th>Identities</th><th></th></tr>
{% for ow in owners %}
<tr><td>{{ ow.name }}</td><td>{{ ow.team }}</td><td>{{ ow.count }}</td>
    <td><a href="/dashboard/review/{{ ow.id }}">review page</a></td></tr>
{% endfor %}
</table>
</body></html>
""")

REVIEW = env.from_string("""
<!doctype html><html><head><meta charset="utf-8">
<title>Review — {{ owner.name }}</title><style>{{ css }}</style></head><body>
<p><a href="/">← back to dashboard</a></p>
<h1>Access review — {{ owner.name }} ({{ owner.team }})</h1>
<p class="muted">{{ owner.email }} · {{ items|length }} identities owned.
Certify each one is still needed, or flag it for revocation.</p>
<table>
<tr><th>Identity</th><th>Type</th><th>Privilege</th><th>Last used</th><th>Risk flags</th></tr>
{% for i in items %}
<tr><td><strong>{{ i.name }}</strong><br><span class="muted">{{ i.source }}</span>
    {% if i.type == 'certificate' %}<br><a href="/dashboard/provenance/{{ i.id }}">provenance</a>{% endif %}</td>
    <td>{{ i.type }}</td><td>{{ i.privilege_level }}</td>
    <td>{{ i.last_used_at or 'never' }}</td>
    <td>{% for f in i.risk_flags %}<span class="flag">{{ f }}</span> {% endfor %}</td></tr>
{% endfor %}
</table>
</body></html>
""")


PROVENANCE = env.from_string("""
<!doctype html><html><head><meta charset="utf-8">
<title>Provenance — {{ ident.name }}</title><style>{{ css }}</style></head><body>
<p><a href="/">← back to dashboard</a></p>
<h1>Provenance — {{ ident.name }}</h1>
<p class="muted">{{ ident.type }} · status: {{ ident.status }} · privilege:
{{ ident.privilege_level }} · source: {{ ident.source }} · created:
{{ ident.created_at }} · last used: {{ ident.last_used_at or 'never' }}
{% if ident.expires_at %} · expires: {{ ident.expires_at }}{% endif %}</p>
{% if owner %}<p class="muted">Registry owner: {{ owner.name }}
({{ owner.team }}) — assigned in the registry; the proof chain below is
about who created this certificate and who is accountable for it.</p>{% endif %}
<p><strong>Verdict:</strong> {{ prov.verdict }}</p>
{% if prov.accountable_owner %}
<div class="notice"><strong>Accountable owner:</strong>
{{ prov.accountable_owner }} — named from a real CMDB server record in
this identity's evidence, not guessed.</div>
{% else %}
<div class="warn"><strong>No accountable owner is proven for this
identity.</strong> No owner is named here because no record backs one
yet. The chain below shows what is known, which lookup is still owed,
and the open next action — the attestation step.</div>
{% endif %}
<h2>Proof chain</h2>
{% for s in steps %}
<div class="step">
  <h3>Step {{ loop.index }} — {{ s.label }}
      <span class="muted">({{ s.step }})</span>
      <span class="status">{{ s.status }}</span></h3>
  <p style="margin:0.2rem 0">{{ s.finding }}</p>
  <p class="muted" style="margin:0.2rem 0">source: {{ s.source }}
  {% if s.confidence %} · confidence: {{ s.confidence }}/100{% endif %}</p>
</div>
{% endfor %}
<p class="muted">{{ prov.note }}</p>
</body></html>
""")

STEP_LABELS = {
    "certificate": "The certificate",
    "port_fingerprint": "Port fingerprint",
    "server_anchor": "Server anchor",
    "issuance_records": "Issuance records",
    "attestation": "Attestation",
}


def _step_status(step: dict, prov: dict) -> str:
    """Display status for one chain step, derived from the step's own
    fields — the same honesty rules as the engine: a step with no
    evidence says so."""
    name = step["step"]
    if name == "certificate":
        return "recorded"
    if name == "port_fingerprint":
        return "pending" if "pending" in step["source"] else "recorded"
    if name in ("server_anchor", "issuance_records"):
        return "evidence on file" if step.get("confidence") else "lookup still owed"
    if name == "attestation":
        return ("ready — owner named from a real record"
                if prov.get("accountable_owner") else "open — next action")
    return ""


def _risk_flags(ident: dict) -> list[str]:
    """Same rules as app.main._risk_flags, plus orphan age for display."""
    flags: list[str] = []
    if ident["status"] == "orphan" and ident["privilege_level"] in ("high", "critical"):
        flags.append("orphan-high-privilege")
    if ident["last_used_at"] is None:
        flags.append("never-used")
    if ident["type"] == "certificate" and ident["expires_at"]:
        days = (date.fromisoformat(ident["expires_at"]) - REFERENCE_DATE).days
        if days <= 30:
            flags.append(f"cert-expires-in-{days}d")
    if ident["status"] == "orphan":
        age = (REFERENCE_DATE - date.fromisoformat(ident["created_at"])).days
        if age > 90:
            flags.append(f"orphan-for-{age}d")
    return flags


@router.get("/", response_class=HTMLResponse)
def home(notice: str | None = Query(default=None)) -> str:
    conn = connect()
    total = conn.execute("SELECT COUNT(*) FROM identity").fetchone()[0]
    orphan_n = conn.execute(
        "SELECT COUNT(*) FROM identity WHERE status='orphan'").fetchone()[0]
    by_type = {r["type"]: r["n"] for r in conn.execute(
        "SELECT type, COUNT(*) n FROM identity GROUP BY type")}
    by_status = {r["status"]: r["n"] for r in conn.execute(
        "SELECT status, COUNT(*) n FROM identity GROUP BY status")}

    orphans = []
    for row in conn.execute(
            "SELECT * FROM identity WHERE status='orphan' ORDER BY id"):
        ident = dict(row)
        ident["detail"] = json.loads(ident["detail"])
        suggestion = suggest_owner(conn, ident)
        orphans.append({
            **ident,
            "age_days": (REFERENCE_DATE
                         - date.fromisoformat(ident["created_at"])).days,
            "risk_flags": _risk_flags(ident),
            "suggestion": suggestion.to_dict() if suggestion else None,
        })

    owners = []
    for row in conn.execute("SELECT * FROM owner ORDER BY team"):
        owner = dict(row)
        owner["count"] = conn.execute(
            "SELECT COUNT(*) FROM identity WHERE owner_id = ?",
            (owner["id"],)).fetchone()[0]
        owners.append(owner)
    conn.close()
    stats = {"total": total, "orphans": orphan_n,
             "by_type": by_type, "by_status": by_status}
    return HOME.render(css=CSS, stats=stats, orphans=orphans,
                       owners=owners, notice=notice)


@router.post("/dashboard/import-certspotter")
def dashboard_import_certspotter(domain: str = Form(...)):
    """Session 6: run the same import_domain() the JSON API uses and
    bounce back home with the outcome as a notice line. Import errors
    (bad domain, upstream down) are shown, not raised."""
    from urllib.parse import quote
    conn = connect()
    try:
        result = import_domain(domain, conn)
    finally:
        conn.close()
    if result["error"]:
        notice = f"Import for {result['domain']}: {result['error']}"
    else:
        notice = (f"Imported real certificates for {result['domain']}: "
                  f"{result['imported']} new, {result['updated']} updated "
                  f"— see the orphan queue below.")
    return RedirectResponse(f"/?notice={quote(notice)}", status_code=303)


@router.post("/dashboard/assign")
def dashboard_assign(identity_id: str = Form(...),
                     owner_id: str = Form(...),
                     approved_by: str = Form(...)):
    conn = connect()
    try:
        assign_owner(conn, identity_id, owner_id, approved_by)
    except ValueError as exc:
        conn.close()
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    conn.close()
    return RedirectResponse("/", status_code=303)


@router.post("/dashboard/reject")
def dashboard_reject(identity_id: str = Form(...),
                     owner_id: str = Form(...),
                     rejected_by: str = Form(...)):
    if not rejected_by.strip():
        raise HTTPException(status_code=400,
                            detail="rejected_by is required")
    conn = connect()
    exists = conn.execute("SELECT id FROM identity WHERE id = ?",
                          (identity_id,)).fetchone()
    if exists is None:
        conn.close()
        raise HTTPException(status_code=404, detail="identity not found")
    conn.execute(
        "INSERT INTO audit_log (actor, action, identity_id, detail,"
        " created_at) VALUES (?,?,?,?,?)",
        ("human", "reject_suggestion", identity_id,
         f"rejected_by={rejected_by.strip()}; proposed_owner={owner_id}",
         datetime.now().isoformat(timespec="seconds")))
    conn.commit()
    conn.close()
    return RedirectResponse("/", status_code=303)


@router.get("/dashboard/review/{owner_id}", response_class=HTMLResponse)
def review_page(owner_id: str) -> str:
    conn = connect()
    owner = conn.execute("SELECT * FROM owner WHERE id = ?",
                         (owner_id,)).fetchone()
    if owner is None:
        conn.close()
        raise HTTPException(status_code=404, detail="owner not found")
    items = []
    for row in conn.execute(
            "SELECT * FROM identity WHERE owner_id = ? ORDER BY id",
            (owner_id,)):
        ident = dict(row)
        ident["detail"] = json.loads(ident["detail"])
        ident["risk_flags"] = _risk_flags(ident)
        items.append(ident)
    conn.close()
    return REVIEW.render(css=CSS, owner=dict(owner), items=items)


@router.get("/dashboard/provenance/{identity_id}", response_class=HTMLResponse)
def provenance_page(identity_id: str) -> str:
    """Session 7 UI: the proof chain for one certificate, rendered from
    the same build_provenance() the JSON API uses — one chain, two
    skins, no dashboard-only logic. An identity with no proven
    accountable owner gets a page that says exactly that."""
    conn = connect()
    row = conn.execute("SELECT * FROM identity WHERE id = ?",
                       (identity_id,)).fetchone()
    if row is None:
        conn.close()
        raise HTTPException(status_code=404, detail="identity not found")
    ident = dict(row)
    ident["detail"] = json.loads(ident["detail"])
    owner = None
    if ident["owner_id"]:
        orow = conn.execute("SELECT * FROM owner WHERE id = ?",
                            (ident["owner_id"],)).fetchone()
        owner = dict(orow) if orow else None
    conn.close()
    prov = build_provenance(ident)
    steps = [{**s,
              "label": STEP_LABELS.get(s["step"], s["step"]),
              "status": _step_status(s, prov)} for s in prov["chain"]]
    return PROVENANCE.render(css=CSS, ident=ident, owner=owner,
                             prov=prov, steps=steps)
