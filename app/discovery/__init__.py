"""Discovery — Session 2: the real TLS certificate scanner lives here.
Session 6 adds the Certificate Transparency import (certspotter.py).
Session 7 adds fingerprinting (fingerprint.py)."""
from app.discovery.certspotter import (
    CertSpotterError,
    fetch_issuances,
    import_domain,
)
from app.discovery.fingerprint import (
    fingerprint_and_store,
    fingerprint_host,
    is_self_signed,
    looks_like_server_name,
    port_fingerprint,
    probe_service,
)
from app.discovery.scanner import (
    fetch_certificate,
    parse_target,
    scan_and_store,
    scan_host,
)

__all__ = ["fetch_certificate", "parse_target", "scan_and_store", "scan_host",
           "CertSpotterError", "fetch_issuances", "import_domain",
           "fingerprint_and_store", "fingerprint_host", "is_self_signed",
           "looks_like_server_name", "port_fingerprint", "probe_service"]
