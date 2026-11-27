# Session 7 demo shot — add-on to DEMO_SCRIPT.md (draft, Nov 25; UI version added Nov 26)

Fits after Shot 4 (the detective), before Shot 5 (the agent). Adds about
30 seconds. Total video becomes about 2:30 — still fine.

## Use the UI (built Nov 26) — do this, not the curl version below

The provenance chain now has a page in the dashboard. On camera:

1. On the dashboard orphan queue, find
   `unknown-host-10-4-22-18.internal.example.com` and click its
   **provenance** link. That opens
   `http://127.0.0.1:8000/dashboard/provenance/nhi-012`.
2. Point at the banner first, then scroll the four steps. Say:

> "This one is the hard case from my real job. All we have is an IP
> and a strange name — no owner, no proper common name.
> The system builds a proof chain instead of guessing, and it shows
> it on screen.
> Step one: what the certificate itself says.
> Step two: the fingerprint — this one has not been fingerprinted
> yet, so the page says so instead of making one up.
> Step three: where the proof lives — the CA database and the Venafi
> history, the two lookups still owed.
> And step four: the server's support group gets this evidence pack,
> with three choices — replace it, retire it, or accept the risk in
> writing. Silence escalates.
> And look at the top — no owner is proven, so no owner is named.
> No owner is invented anywhere in this chain."

3. Click "back to dashboard" and continue with Shot 5.

What is actually on that page for nhi-012 (verified Nov 26, 45 tests
pass): banner "No accountable owner is proven for this identity";
four steps — certificate, port_fingerprint, issuance_records,
attestation. Step 2 reads "Not fingerprinted yet"; step 3 is the
issuance-records path (this seeded cert's issuer is Example Internal
CA, so the chain asks for the CA requester and Venafi history, not
the server-anchor path). Do NOT narrate a fingerprint as done, and
do NOT try a live fingerprint scan of this host on camera — its IP
(10.4.22.18) is made up for the demo, so there is nothing real to
scan. The fingerprint layer is proven by the tests (a real local
HTTPS server with a self-signed cert), not by this row.

## What it shows

The provenance chain for the IP-only orphan — the exact case from the
discovery project at work. No new setup: same server, same dashboard.
This shot needs no network at all (the chain is built from the data
already in the database), so it cannot fail on camera the way a live
import can.

## The shot — provenance chain, terminal fallback (about 30 seconds)

Only use this if the dashboard page will not load. In a terminal
(not the browser), run:

```
curl -s localhost:8000/identities/nhi-012/provenance | python3 -m json.tool
```

Or in the browser: open http://127.0.0.1:8000/docs, find
GET /identities/{identity_id}/provenance, enter `nhi-012`, Execute.

Point at the four steps as they appear. Say:

> "This one is the hard case from my real job. All we have is an IP
> and a strange name — no owner, no proper common name.
> The system builds a proof chain instead of guessing.
> Step one: what the certificate itself says.
> Step two: the fingerprint — this one has not been fingerprinted
> yet, so the chain says so instead of making one up.
> Step three: where the proof lives — the CA database and
> the Venafi history, the two lookups still owed. And step four: the
> server's support group gets this evidence pack, with three choices
> — replace it, retire it, or accept the risk in writing. Silence
> escalates. No owner is invented anywhere in this chain."

## Lines to get right

- The orphan's name on screen is `unknown-host-10-4-22-18` — say
  "IP and a strange name" and leave it there. Do not claim it is a
  real server from work; it is the seeded stand-in for that case.
- Do NOT try a live fingerprint scan of this host on camera. Its IP
  (10.4.22.18) is made up for the demo, so there is nothing real to
  scan. The fingerprint layer is proven by the tests (a real local
  HTTPS server with a self-signed cert), not by this row.
- If the curl output looks long on screen, scroll to the `chain`
  steps only — the four `step` lines are the story.

## Verified Nov 26 (before recording)

- 45 tests pass (41 from Sessions 1–7 + 4 new provenance-UI tests).
- `GET /identities/nhi-012/provenance` returns all four chain steps
  live, with `accountable_owner: null` — no owner invented.
- `GET /dashboard/provenance/nhi-012` renders the same four steps
  as a page, with the "No accountable owner is proven" banner.
- The zip (`lumos-nhi-registry.zip`, rebuilt Nov 26) now includes
  Session 7 (`fingerprint.py`, `provenance.py`, tests), the
  provenance UI (`dashboard.py`), and this add-on file.

## Timing reminder

The Shot 2 line — GitHub's real cert expires Nov 27 — stays true
only if you record by Nov 26. Tonight (Nov 26, Thanksgiving) is the
last day it holds as "in a few days".
If you record on Nov 27 instead, say "expires today, November 27"
only if you have checked that morning that the cert is still valid
and not revoked — do not reuse the "in a few days" line.
After Nov 27 the date line is dead: drop it and say only "this is
GitHub's real certificate, pulled live from Certificate
Transparency" — the demo still works, it just loses its best line.
