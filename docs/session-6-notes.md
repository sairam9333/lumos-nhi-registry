# Session 6 notes — real-data import (CertSpotter / CT logs), done 2026-11-23

Read this after `sessions-2-5-notes.md`. This session added the second
real discovery source, the demo script, and the outreach drafts. The
code is one new file: `app/discovery/certspotter.py`.

## What Certificate Transparency is, in simple words

When a CA issues a public certificate, it must also write a record of
that cert into **Certificate Transparency (CT) logs** — public,
append-only lists that anyone can read. Browsers enforce this: a cert
that is not in the logs gets rejected. So the logs are a complete
public record of every publicly trusted cert ever issued: which CA,
which DNS names, when it expires.

Think of it as a public notice board for certificates. Qualys scans
servers one by one; CT logs are the board where issuance itself is
announced. Both are real data. Neither one says who *owns* anything.

**CertSpotter** (by SSLMate) is just a search index over those logs.
Its free API — `GET https://api.certspotter.com/v1/issuances?domain=…`
— returns the unexpired certs for a domain as JSON. No account, no
key for basic queries. (crt.sh is the other well-known index over the
same logs; it was down with a 502 the night this was built, which is
itself a good lesson: have two doors into the same data.)

## How the import works, step by step (`import_domain()`)

1. **Validate the domain** — trimmed, lowercased, matched against a
   simple domain regex. Bad input returns `{"error": "invalid domain…"}`
   with zero counts. Nothing raises; the endpoint answers 200 with the
   error in the body, the same style as the scanner's per-host errors.
2. **Fetch** — `fetch_issuances()` makes ONE httpx GET (first page
   only) with `expand=dns_names&expand=issuer`, `trust_env` left on so
   proxy env vars are honoured. Non-200, network failure, or non-JSON
   all become a `CertSpotterError`, which the caller turns into the
   result's `error` field.
   - Environment footnote: this VM's `NO_PROXY` contains bracketed
     IPv6 entries that httpx's env parser chokes on
     (`InvalidURL: Invalid port`). `fetch_issuances` drops just those
     entries from the process env during the call and restores them
     after. The proxy config itself is untouched.
3. **Map** — `issuance_to_cert()` turns each issuance into our cert
   shape: name = first `dns_names` entry; issuer = `friendly_name`
   (e.g. "Sectigo", "Let's Encrypt"), falling back to the full issuer
   DN; `expires_at` = the date part of `not_after`; `created_at` = the
   date part of `not_before`. Records missing a hash, DNS names, or an
   expiry are skipped — too incomplete to store.
4. **Store** — `store_issuance()` mirrors `scanner.store_certificate()`:
   - **Identity id = `ct-<first 12 hex of cert_sha256>`.** The id comes
     from the cert itself, so the same cert always maps to the same row.
   - **Dedup:** look up by that id (and, belt-and-braces, by the
     `cert_sha256` recorded in other certs' detail JSON). Found →
     UPDATE only `expires_at` and `detail`. Not found → INSERT as a
     `certificate`, status `orphan`, privilege `medium`, source
     `certspotter`.
   - **Owner preservation is a consequence of the update shape:** the
     UPDATE never touches `owner_id` or `status`, so a cert a human
     claimed after import stays claimed after a re-import — it just
     gets its fresh expiry. A test proves this end to end (import →
     assign → re-import with a renewed expiry → still owned, new date).
   - The detail JSON records `source: "certspotter"`, the queried
     domain, the full `dns_names` list, the full issuer DN, the
     `cert_sha256`, and the `revoked` flag — the dashboard uses
     `source` to tag these rows "via Certificate Transparency".
5. **Report** — `{domain, imported, updated, total, results[], error}`.
   The dashboard form (`POST /dashboard/import-certspotter`) calls the
   same function and redirects home with the outcome as a notice line.

Verified live the night it was built: importing `github.com` brought
in **10 real certs** (9 Sectigo, 1 Let's Encrypt), stats went
60 → 70 identities / 24 → 34 orphans, a re-import reported
0 new / 10 updated, and the governance agent triaged all 34 orphans
while assigning nothing.

## Likely interview questions

**"Where does your real data come from?"**
Two public sources. Live TLS handshakes — the cert a server presents
to anyone who connects, parsed with the `cryptography` library. And
Certificate Transparency logs via CertSpotter — the public record of
every publicly trusted cert issuance. Both are verifiable by anyone;
the demo's GitHub cert (Sectigo, expires 2026-11-27) can be checked
against GitHub's own site or any CT search.

**"Why Certificate Transparency?"**
Because it's the one complete, free, public dataset of real
certificates. Scanning finds certs on hosts you know about; CT logs
find certs for a domain whether or not you know the hosts — including
certs nobody remembers issuing, which is exactly the orphan problem.

**"What are CT logs' limits?"**
Three, and say them plainly. (1) **Public certs only** — internal
private-CA certs never appear; inside a company you'd pair this with
scanning and CA/Venafi inventory. (2) **No owner data, ever** — the
logs prove existence, not ownership; that gap is the whole reason the
registry, rules, and governance agent exist. (3) **It's an index over
other people's logs** — providers have downtime and pagination;
the import takes the first page only today, and crt.sh being down
that night is why the code treats upstream failure as data, not a crash.

**"Why does the id come from the cert hash?"**
Idempotent imports. Re-running discovery must refresh the world, not
duplicate it. Deriving identity from the cert's own fingerprint makes
import a convergent operation — same input, same rows — and it's what
lets a rescan/re-import update expiry without ever touching ownership.

**"What would you do next with this?"**
Pagination (`after=<id>`) for large domains; scheduled re-imports so
expiry is tracked continuously, not on demand; the same importer shape
for internal CA inventory (the Venafi side of my day job); Postgres
underneath once it's multi-user.

## Files this session added

- `app/discovery/certspotter.py` — the importer (above)
- `tests/test_certspotter.py` — 8 tests, HTTP fully mocked
- `DEMO_SCRIPT.md` — the 2-minute recording script
- `docs/outreach-drafts.md` — Lumos outreach drafts (NOT sent)
- Dashboard: import form + CT tag · README: rewritten as finished
- App version: **0.6.0** · Tests: **37 passing**
