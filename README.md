NHI Registry: Discovery, Owner Assignment and Governance for Non-Human Identities
What this is
Enterprises run thousands of non-human identities: service accounts, API
keys, AI agents, MCP servers and TLS certificates. In many companies
nobody can say who owns a large share of them. When a certificate
expires, or a key leaks, the first question is "whose is this", and too
often there is no answer.
This project is a working registry for those identities. It discovers
them, stores them in one place, works out who owns them using recorded
evidence, and runs a governance process that gets a human to confirm
each owner. Discovery finds the identity. Governance gives it an owner.
It was built by an engineer who works in enterprise identity and
certificate lifecycle management, and who has done this ownership hunt
by hand: scan results in one tool, an IP list in a spreadsheet, and
long calls with application teams that often end without an answer.
This system is that manual process turned into software.
The problem it works on
Discovery tools report what exists: an IP address, a port, a
  certificate, an expiry date.
They do not report who created it, which team owns it, or who should
  act when it is about to expire.
A large share of what they find is self-signed certificates created
  on a server by hand. Those never went to a certificate authority, so
  there is no central issuance record for them at all.
The result is a list of orphaned identities: live, sometimes highly
  privileged, and owned by nobody on paper.
How it works
Discovery. Two sources feed the registry. A TLS scanner connects to
   a host and reads the certificate it presents. A Certificate
   Transparency import pulls the public certificates of any domain
   from the public CT logs.
Registry. Every identity is stored with its type, source, creation
   date, last used date, privilege level, expiry date and status:
   owned or orphaned.
Owner assignment. A rule engine checks five sources of evidence, in
   a fixed order, and suggests an owner with a confidence score and
   the evidence written out. If no rule has evidence, it says so and
   the identity goes to manual investigation. It never guesses.
Governance. An agent walks the orphan queue from riskiest to least
   risky, prepares a suggestion and a draft message for each one, and
   logs every proposal. The agent cannot assign an owner. Only a human
   can approve, through the single assign path, and the approval is
   recorded with the approver's name.
Provenance. For certificates that arrive with only an IP address,
   the system builds a proof chain instead of a guess: the certificate
   facts, a fingerprint of the port and service behind it, the
   issuance records to check (the CA requester account, the management
   platform history), and finally an attestation step where the
   accountable team must replace the certificate, retire it, or accept
   the risk in writing.
Real data
Two of the discovery paths use real public data, not fixtures.
Live TLS scan. The scanner opens a real TLS connection and parses
  the X.509 certificate with the cryptography library: subject, SANs,
  issuer, serial number and validity dates. It reads certificates
  without verifying them, on purpose. A discovery tool that refuses
  self-signed or expired certificates would miss exactly the forgotten
  certificates it exists to find.
Certificate Transparency import. Every publicly trusted certificate
  a CA issues must be written to public, append-only CT logs, or
  browsers reject it. The import reads those logs through the free
  CertSpotter API and stores the certificates it finds: real issuers
  such as Sectigo and Let's Encrypt, real DNS names, real expiry
  dates. Anyone can repeat the same query and check the result.
  Importing github.com brings in about 10 live certificates, including
  a wildcard github.com certificate from Sectigo with an expiry date
  of 2026-11-27.
The owner side is sample data, and it has to be. No public source
records who inside a company owns a service account. That data is
private by nature. In a real deployment the registry would connect to
the company's own CMDB and HR systems for it. Here, 8 sample owners
stand in for that feed, and every real certificate imported from the
CT logs arrives as an orphan, because the logs prove a certificate
exists and never who owns it. Closing that gap is the point of the
project.
Status
The registry holds 60 seeded identities: 15 certificates, 12 service
accounts, 12 API keys, 11 AI agents and 10 MCP servers. 24 of them are
orphaned, which is 40 percent. On top of the seed data it can import
real certificates for any public domain, live.
There are two interfaces over one API:
A server-rendered dashboard at the root path, including a page that
  renders the provenance proof chain for any certificate.
A React interface at /ui with the same data: statistics, the orphan
  queue with approve and reject, the owners list, per-owner access
  reviews, the provenance page, a searchable explorer of all
  identities, and the import panel. Every control in it is wired to
  the API. There is no mock data in either interface.
50 automated tests pass.
Run it
You need Python 3.10 or newer.
    python3 -m venv .venv
    .venv/bin/pip install -r requirements.txt
    .venv/bin/python -m app.seed
    .venv/bin/uvicorn app.main:app --port 8000
Then open:
Dashboard: http://127.0.0.1:8000/
React interface: http://127.0.0.1:8000/ui
API documentation: http://127.0.0.1:8000/docs
Run the tests with:
    .venv/bin/python -m pytest tests/ -q
The download already contains a built copy of the React interface, so
/ui works with no extra step. If you change anything under
frontend/src, rebuild it with:
    cd frontend && npm install && npm run build
A short tour
Seed the database and start the server as above, then import real
certificates:
    curl -X POST localhost:8000/discovery/import/certspotter -H 'content-type: application/json' -d '{"domain": "github.com"}'
The registry goes from 60 identities and 24 orphans to 70 identities
and 34 orphans. The imported certificates are tagged "via Certificate
Transparency" in the queue. Call POST /agent/triage to watch the agent
prepare proposals for the whole queue while assigning nothing, then
approve one suggestion in either interface.
Two seeded rows explain the design:
legacy-billing.internal.example.com is an orphaned certificate with
  high privilege, expiring 2026-12-04. The rules suggest an owner in
  the Payments team at confidence 92, with the SAN evidence written
  next to the suggestion.
mcp-orphan-4 is a critical MCP server that can read secrets and run
  deployments. No rule has evidence for it, so the system returns no
  suggestion and marks it for manual investigation, out loud.
A full step-by-step demo script is in DEMO_SCRIPT.md.
API endpoints
    GET  /health
    GET  /stats
    GET  /identities?status=&type=
    GET  /identities/{id}
    POST /identities/{id}/suggest-owner     suggestion only, writes nothing
    POST /identities/{id}/assign            the only owner write path, approver required
    POST /identities/{id}/reject            records a rejection, assigns nothing
    POST /discovery/scan-certs              body: {"hosts": ["host:443"]}
    POST /discovery/fingerprint             scan plus port and service fingerprint
    POST /discovery/import/certspotter      body: {"domain": "github.com"}
    GET  /identities/{id}/provenance        the proof chain as JSON
    POST /agent/triage                      proposals only, assigns nothing
    GET  /owners
    GET  /owners/{owner_id}/review
    GET  /                                  dashboard
    GET  /dashboard/provenance/{id}         the proof chain as a page
    GET  /ui                                React interface
    POST /seed                              rebuild the seeded database (development only)
How it was built
Core registry. FastAPI and SQLite, with four tables: identity,
  owner, assignment and audit_log. See app/models and app/seed.py.
TLS scanner. app/discovery/scanner.py. Rescans update the existing
  row. They never create a duplicate and never remove an owner a human
  assigned. A dead host returns an error for that host only, never a
  failed batch.
Owner rule engine. app/ownership/engine.py. Five deterministic
  rules, ranked by evidence strength: the SAN to application map (92),
  tags (88), CODEOWNERS patterns (82), the service account naming
  convention (75), and the created and last used trail (60).
Governance agent. app/agent/triage.py. It imports the suggestion
  function and deliberately does not import the assign function, so
  there is no code path from the agent to an assignment. It works with
  no API key: drafting is deterministic, and an LLM, when configured,
  only polishes wording.
Certificate Transparency import. app/discovery/certspotter.py.
  Deduplication is by the certificate fingerprint, so a re-import
  updates rows, never duplicates them, and never resets an owner.
Fingerprinting and provenance. app/discovery/fingerprint.py and
  app/ownership/provenance.py. Port habits (for example 8443 usually
  means a Java servlet container, 9443 a WebSphere server, 5986
  Windows remote management), service responses, and self-signed
  detection feed the proof chain described above.
Interfaces. app/dashboard.py for the server-rendered dashboard and
  frontend/ for the React interface.
Study notes for each part are in the docs folder:
docs/session-1-notes.md, docs/sessions-2-5-notes.md,
docs/session-6-notes.md and docs/session-7-notes.md. The original
plan is in PROJECT_SPEC.md.
Design decisions
Deterministic rules before any language model. Ownership is an
  audit question. The answer has to be reproducible and explainable,
  so the rules run first and carry evidence. A model, when present,
  only improves wording.
The agent proposes and never assigns. Human approval is not a
  setting in this system. It is the architecture, and a test proves
  that a full triage run changes zero assignments.
Evidence beats confidence. A bare percentage means nothing. Every
  suggestion shows why: the SAN, the tag, the naming pattern, so the
  approver can judge it.
Discovery reads untrusted certificates. Inventory first, trust
  second. Refusing a self-signed certificate during discovery would
  hide the exact problem the registry exists to surface.
Real data where it is public, honesty where it is not. Certificates
  are public, so the demo uses real ones. Ownership is private, so the
  demo says so instead of faking it.
Limitations
The CT import reads the first page of results only. The API
  paginates, and very large domains can have more certificates than
  the first page returns.
CT logs cover publicly trusted certificates only. Internal CA
  certificates never appear in them, and neither does owner data.
The database is SQLite. The schema is plain SQL and ports directly
  to Postgres, which is the stated next step, along with search over
  the identity graph.
The 8 owners are sample people standing in for a CMDB or HR feed.
The provenance chain names an accountable team only when a record
  backs it. Where the server record has not been connected yet, the
  chain says the lookup is still owed rather than naming a team.
Tests
50 tests pass, covering the registry core, the scanner, the rule
engine, the agent (including the proof that triage assigns nothing),
both dashboards, the CT import with the network layer mocked (mapping,
deduplication, owner preservation on re-import, upstream error
handling), the fingerprint and provenance chain, and the React
interface mount. No test needs the network.