# Session 7 notes — fingerprinting + provenance (done 2026-11-25)

Read this top to bottom once, then read the code in the same order.
Session 7 answers the question from the discovery project at work:
an IP and a strange cert name, most often self-signed, no SAN, no CSR,
no CA record — how do you find the owner?

## The honest core, in one line

**The proof is never inside the certificate. It is in the records of
its birth.** A self-signed cert has no birth records at all — it was
made on the server itself — so the chain anchors on the server instead.

## What Session 7 built

**1. Fingerprinting layer — `app/discovery/fingerprint.py`**

Three things, all from the outside, with no server login:

- **Self-signed detection.** Issuer == subject means the cert signed
  itself. No CA, no CSR, no central record — stop looking for one.
- **Port fingerprint.** Ports have habits: 5986 is WinRM, 8443 is
  usually Tomcat/Java, 9443 smells like WebSphere, 7002 is WebLogic.
  The port names the *species* of listener before anything else.
- **Service probing.** A plain HTTPS GET / lets the service introduce
  itself: the `Server:` header, a redirect to a real hostname, the
  page title. A redirect is gold — it often reveals the app's true
  DNS name. A service that does not speak HTTP just comes back as an
  error, which is itself evidence.

Endpoint: `POST /discovery/fingerprint` with `{"hosts": [...]}`.
It scans, probes, and stores the fingerprint on the identity row.
A rescan updates, never duplicates, and never steals an owner.

**2. Provenance engine — `app/ownership/provenance.py`**

`GET /identities/{id}/provenance` returns the proof chain, in order:

1. **certificate** — what the cert says (name, issuer, serial,
   created date, expiry) and what it cannot say.
2. **port_fingerprint** — the port guess and what the service said,
   or "not fingerprinted yet" if that step was skipped.
3. **server_anchor** (self-signed) or **issuance_records** (CA-issued)
   — self-signed: IP -> server name -> app on that port -> the
   server's support group in the CMDB, plus the creation date matched
   against change tickets. CA-issued: the CA database (CSR requester)
   and Venafi history (who requested and approved) — the two lookups
   are named exactly, not pretended.
4. **attestation** — the server's support group gets the evidence
   pack with a deadline and three exits: replace it with a managed
   certificate, retire the certificate, or accept the risk in writing.
   Silence escalates to their manager.

## The UI page — provenance in the dashboard (added 2026-11-26, v0.8.0)

The chain started API-only (`GET /identities/{id}/provenance`). It now
has a page: **`GET /dashboard/provenance/{identity_id}`** in
`app/dashboard.py`, so the demo shows the proof chain in the browser
instead of raw JSON.

What it shows, top to bottom:

- The identity header: name, type, status, privilege, source, created /
  last-used / expiry — plus the registry owner, if one is assigned
  (labelled as the registry assignment, a different thing from the
  chain's accountable owner).
- The **verdict** line from the engine (self-signed → anchor on the
  server; CA-issued → check the issuance records).
- The owner banner. If `accountable_owner` is set, it names the group
  and says the CMDB record backs it. If it is null, the page says
  plainly **"No accountable owner is proven for this identity"** and
  points at the attestation as the open next action. It never renders
  an invented owner.
- The **four chain steps in order**, each with a human label, the raw
  step name (same names as the JSON), a status derived from the step's
  own fields (`recorded` / `pending` / `lookup still owed` /
  `evidence on file` / `open — next action`), the finding text, its
  source, and its confidence when it has one.

One chain, two skins: the page calls the same `build_provenance()` as
the API — there is no dashboard-only provenance logic to drift. You
reach it from the **"provenance" link** on every certificate in the
orphan queue, and on certificates listed on owner review pages. An
unknown identity id returns a clean 404, same as the API.

## The design decision to be able to explain

**No owner is ever invented.** `accountable_owner` in the response
is set only when real CMDB data is present in the identity detail
(`detail["cmdb"]`); otherwise it is None and the chain says exactly
which lookup is still owed. And the honest limit: no product can read
a file on a server it has no access to. The last mile is a 5-minute
check on the box (`netsh http show sslcert`, matched by thumbprint) —
the chain ends by tracking that check, not by guessing past it.

## How to read the code

- `app/discovery/fingerprint.py` — `is_self_signed()`,
  `looks_like_server_name()`, `port_fingerprint()`, `probe_service()`,
  `fingerprint_host()` / `fingerprint_and_store()`.
- `app/ownership/provenance.py` — `build_provenance()`, a pure
  function: no network, no database writes. The two plug-in points
  are `detail["cmdb"]` (server record) and `detail["venafi_history"]`.
- `app/main.py` — the two new endpoints, version bumped to 0.7.0.
- `app/dashboard.py` — the provenance page (v0.8.0): `PROVENANCE`
  template, `_step_status()` (status derived from each step's own
  fields), and the `provenance_page()` route, which loads the identity
  and hands it to `build_provenance()` exactly like the API does.

## Tests

`tests/test_session7_provenance.py` (4 tests) generates its own
self-signed cert named `wnapp1234.internal.example.com`, serves it
behind a real HTTPS server that answers GET / with a Server header
and a page title, and proves: self-signed detected, server-name hint
fires, the probe captures the title, the provenance chain has all
four steps in order, the attestation lists all three exits, and no
owner is invented (`accountable_owner` is None). A second test proves
the seeded IP-only orphan `unknown-host-10-4-22-18` says "not
fingerprinted yet" instead of guessing.

**45 tests pass** (41 through the Session 7 API + 4 new UI tests in
`tests/test_session7_dashboard_provenance.py`: the nhi-012 page shows
all four steps and claims no owner, an owned CA-issued cert's page
renders its chain, a bad id is a 404, and the orphan queue links to
the page).
