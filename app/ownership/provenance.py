"""Session 7 — provenance engine: the proof chain for an orphan cert.

The deal-breaker for the discovery project: prove who created / owns a
certificate that arrived with nothing but an IP and a server-style
name, most often self-signed, with no SAN, no CSR and no CA record —
and with the CMDB lookup and the app teams already tried and unhelpful.

The honest core: **the proof is never inside the certificate. It is in
the records of its birth.** This module assembles those records into
one chain, in order of strength, and says plainly where the chain ends:

Two paths, by cert kind:

- **CA-issued cert** -> issuance records first: the CA database stores
  the account that submitted the CSR (its "Requester Name"), and
  Venafi history stores who requested and approved it. That is 98%
  proof. (These two lookups are plug-in points: no company CA or
  Venafi is reachable from this demo, so the chain names the exact
  record to check instead of pretending to have checked it.)
- **Self-signed cert** -> server anchoring: no CA record exists, so the
  chain anchors on the server — IP -> server name -> the app serving
  that port (from the fingerprint) -> the server's support group in
  the CMDB. The cert's ``not_before`` date is the day someone created
  it, to match against change tickets on that server.

The last step is always an **attestation**, never a guess: the server's
support group gets the evidence pack with a deadline and three exits —
replace it with a managed cert, retire it, or sign that they accept
the risk. Silence escalates. App teams can ignore an email; they
cannot ignore a tracked attestation with their manager on the path.

A chain never names an owner without evidence. ``accountable_owner``
is set only when real CMDB data is present in the identity detail
(``detail["cmdb"]``); otherwise it is None and the chain says exactly
what lookup is still owed. No product can read a file on a server it
has no access to — the chain ends with the one 5-minute check on the
box (``netsh http show sslcert`` matched by thumbprint) as the last
mile, tracked instead of emailed and forgotten.
"""
from __future__ import annotations

ATTESTATION_EXITS = ["replace with a managed certificate",
                     "retire the certificate",
                     "accept the risk in writing"]


def build_provenance(ident: dict) -> dict:
    """Build the evidence chain for one identity dict (detail already
    parsed JSON). Pure function — no network, no database writes."""
    detail = ident.get("detail") or {}
    fp = detail.get("fingerprint") or {}
    is_self_signed = fp.get("is_self_signed")
    if is_self_signed is None:
        # No fingerprint yet: fall back to the issuer stored at scan time.
        is_self_signed = (detail.get("issuer") in (detail.get("cn"), None)
                          and ident.get("name") is not None
                          and detail.get("issuer") == detail.get("cn"))
    cert_name = detail.get("cn") or ident.get("name")
    sans = detail.get("san") or []
    chain: list[dict] = []

    # Step 1 — the certificate itself: what it says, and what it cannot say.
    chain.append({
        "step": "certificate",
        "finding": (
            f"Cert '{cert_name}' — issuer '{detail.get('issuer')}', "
            f"serial {detail.get('serial')}, created {detail.get('not_before')}, "
            f"expires {ident.get('expires_at')}. "
            + ("Self-signed: issuer == subject, so no CA, no CSR, "
               "no central issuance record exists."
               if is_self_signed else
               "CA-issued: an issuance record exists somewhere.")
            + (f" SANs: {', '.join(sans)}." if sans else " No SANs.")
        ),
        "confidence": None,
        "source": "TLS handshake (scanner)",
    })

    # Step 2 — port fingerprint + service probe (only if fingerprinted).
    if fp:
        probe = fp.get("service_probe") or {}
        probe_bits = []
        if probe.get("ok"):
            if probe.get("server_header"):
                probe_bits.append(f"Server header: {probe['server_header']}")
            if probe.get("redirect_to"):
                probe_bits.append(f"redirects to {probe['redirect_to']}")
            if probe.get("title"):
                probe_bits.append(f"page title: {probe['title']}")
            if probe.get("status") is not None:
                probe_bits.append(f"HTTP {probe['status']}")
        else:
            probe_bits.append(f"service did not answer HTTP: {probe.get('error')}")
        chain.append({
            "step": "port_fingerprint",
            "finding": (
                f"Port {fp.get('port', {}).get('port')}: "
                f"{fp.get('port', {}).get('likely_service')} — "
                f"{fp.get('port', {}).get('hint')}. "
                + (" ".join(probe_bits) if probe_bits else "")
                + (" Cert name looks like a server hostname, not an app name."
                   if fp.get("server_name_hint") else "")
            ),
            "confidence": None,
            "source": "fingerprint layer (port + service probe)",
        })
    else:
        chain.append({
            "step": "port_fingerprint",
            "finding": "Not fingerprinted yet — run POST /discovery/fingerprint "
                       "on this host:port to learn the port, the service "
                       "behind it, and whether the cert is self-signed.",
            "confidence": None,
            "source": "fingerprint layer — pending",
        })

    # Step 3 — the birth records (CA-issued) or the server anchor (self-signed).
    cmdb = detail.get("cmdb") or {}
    if is_self_signed:
        chain.append({
            "step": "server_anchor",
            "finding": (
                "No CA record to check — the cert was made on the server "
                "itself. Anchor on the server: IP -> server name "
                f"'{cert_name}' -> the app serving this port "
                "(fingerprint above) -> that server's support group in "
                "the CMDB. The cert's creation date "
                f"({detail.get('not_before')}) narrows which change "
                "tickets touched the server that week."
                + (f" CMDB says this server belongs to {cmdb.get('support_group')} "
                   f"({cmdb.get('application')})." if cmdb else
                   " CMDB lookup for the server is still owed — query by "
                   "server name, not by cert name.")
            ),
            "confidence": 98 if cmdb else None,
            "source": "CMDB server record" if cmdb else "CMDB lookup — pending",
        })
    else:
        chain.append({
            "step": "issuance_records",
            "finding": (
                "Check the CA database by serial number for the CSR "
                "requester account, and Venafi history for who requested "
                "and approved this cert. Either record names the creator "
                "with proof."
                + (" Venafi history on file: " + str(detail.get("venafi_history"))
                   if detail.get("venafi_history") else
                   " Neither record has been checked yet — these are the "
                   "two lookups to run.")
            ),
            "confidence": 98 if detail.get("venafi_history") else None,
            "source": "CA database + Venafi history",
        })

    # Step 4 — attestation: accountability, not confession.
    accountable = cmdb.get("support_group") if cmdb else None
    chain.append({
        "step": "attestation",
        "finding": (
            (f"Accountable owner: {accountable} (from the CMDB server record)."
             if accountable else
             "Accountable owner: the server's support group (from the CMDB) — "
             "not yet looked up, so not named here. ")
            + "Send them this evidence pack with a deadline. Three exits: "
            + ", ".join(ATTESTATION_EXITS)
            + ". Silence escalates to their manager. The last mile is a "
              "5-minute check on the box (netsh http show sslcert, matched "
              "by thumbprint) — the only step no outside tool can do."
        ),
        "confidence": None,
        "source": "attestation flow",
    })

    return {
        "identity_id": ident.get("id"),
        "identity_name": ident.get("name"),
        "is_self_signed": bool(is_self_signed),
        "verdict": ("self-signed — no CA record; anchor on the server"
                    if is_self_signed else
                    "CA-issued — check the CA requester and Venafi history"),
        "accountable_owner": accountable,
        "chain": chain,
        "note": "No owner is invented here. A chain step with no evidence "
                "says so, and the attestation names the accountable group "
                "only when a real record backs it.",
    }
