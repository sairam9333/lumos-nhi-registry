import type {
  Identity,
  OrphanRow,
  Owner,
  OwnerRow,
  Provenance,
  ReviewItem,
  Suggestion,
} from "@/types";

/**
 * Real API layer for the NHI Registry backend (app/main.py).
 * Same-origin, root-relative paths — the built app is served by
 * FastAPI under /ui, and every endpoint below lives at the origin root.
 * All shape adaptation between the backend and this UI happens here;
 * no component talks to fetch() directly, and there is no mock data.
 */

// The backend computes orphan age / cert-expiry flags against this
// reference date (app.main.REFERENCE_DATE); mirror it for age display.
const REFERENCE_DATE = new Date("2026-11-22T00:00:00Z");

async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) {
    let message = `${res.status} ${res.statusText}`;
    try {
      const body = await res.json();
      if (body?.detail) {
        message =
          typeof body.detail === "string"
            ? body.detail
            : JSON.stringify(body.detail);
      }
    } catch {
      /* keep the status-line message */
    }
    throw new Error(message);
  }
  return (await res.json()) as T;
}

function ageDays(createdAt: string): number {
  return Math.round(
    (REFERENCE_DATE.getTime() - new Date(createdAt).getTime()) / 86400000,
  );
}

// --- health / demo reset ---------------------------------------------------

export async function fetchHealth(): Promise<{ status: string; version: string }> {
  return api<{ status: string; version: string }>("/health");
}

export async function resetDemoData(): Promise<void> {
  await api("/seed", { method: "POST" });
}

// --- all identities (registry explorer) --------------------------------------

export type IdentityRow = Identity & { risk_flags: string[] };

export async function fetchIdentities(): Promise<IdentityRow[]> {
  const rows = await api<IdentityWithFlags[]>("/identities");
  return rows.map((r) => ({ ...r, risk_flags: r.risk_flags ?? [] }));
}

// --- stats ---------------------------------------------------------------

export interface RegistryStats {
  total: number;
  orphans: number;
  owned: number;
  byType: Record<string, number>;
}

interface StatsResponse {
  total: number;
  orphans: number;
  by_type: Record<string, number>;
  by_status: Record<string, number>;
}

export async function fetchStats(): Promise<RegistryStats> {
  const s = await api<StatsResponse>("/stats");
  return {
    total: s.total,
    orphans: s.orphans,
    owned: s.by_status?.owned ?? s.total - s.orphans,
    byType: s.by_type ?? {},
  };
}

// --- orphan queue ----------------------------------------------------------

interface SuggestResponse {
  identity_id: string;
  suggestion: Suggestion | null;
  message?: string;
}

type IdentityWithFlags = Identity & { risk_flags?: string[] };

export async function fetchOrphans(): Promise<OrphanRow[]> {
  const rows = await api<IdentityWithFlags[]>("/identities?status=orphan");
  return Promise.all(
    rows.map(async (ident) => {
      const age = ageDays(ident.created_at);
      const flags = [...(ident.risk_flags ?? [])];
      // The server-rendered dashboard adds orphan age as a flag; the
      // JSON list endpoint does not, so add it here for parity.
      if (age > 90) flags.push(`orphan-for-${age}d`);
      let suggestion: Suggestion | null = null;
      try {
        const s = await api<SuggestResponse>(
          `/identities/${ident.id}/suggest-owner`,
          { method: "POST" },
        );
        suggestion = s.suggestion;
      } catch {
        suggestion = null; // no suggestion renders as manual investigation
      }
      return { ...ident, age_days: age, risk_flags: flags, suggestion };
    }),
  );
}

// --- approve / reject ------------------------------------------------------

export async function assignOwner(
  identityId: string,
  ownerId: string,
  approvedBy: string,
): Promise<void> {
  await api(`/identities/${identityId}/assign`, {
    method: "POST",
    body: JSON.stringify({ owner_id: ownerId, approved_by: approvedBy }),
  });
}

export async function rejectSuggestion(
  identityId: string,
  ownerId: string | null,
  rejectedBy: string,
): Promise<void> {
  await api(`/identities/${identityId}/reject`, {
    method: "POST",
    body: JSON.stringify({ owner_id: ownerId, rejected_by: rejectedBy }),
  });
}

// --- owners + review ---------------------------------------------------------

export async function fetchOwners(): Promise<OwnerRow[]> {
  const [owners, identities] = await Promise.all([
    api<Owner[]>("/owners"),
    api<Identity[]>("/identities"),
  ]);
  return owners.map((o) => ({
    ...o,
    count: identities.filter((i) => i.owner_id === o.id).length,
  }));
}

interface ReviewResponse {
  owner: Owner;
  identities: ReviewItem[];
  count: number;
}

export async function fetchReview(
  ownerId: string,
): Promise<{ owner: Owner; items: ReviewItem[] }> {
  const r = await api<ReviewResponse>(`/owners/${ownerId}/review`);
  return { owner: r.owner, items: r.identities };
}

// --- provenance ----------------------------------------------------------------

export type IdentityDetail = Identity & { owner?: Owner | null };

export async function fetchIdentity(identityId: string): Promise<IdentityDetail> {
  return api<IdentityDetail>(`/identities/${identityId}`);
}

// Label + status derivation mirrors app/dashboard.py (STEP_LABELS and
// _step_status) so this UI and the server-rendered page agree exactly.
const STEP_LABELS: Record<string, string> = {
  certificate: "The certificate",
  port_fingerprint: "Port fingerprint",
  server_anchor: "Server anchor",
  issuance_records: "Issuance records",
  attestation: "Attestation",
};

interface ProvenanceStepRaw {
  step: string;
  finding: string;
  source: string;
  confidence: number | null;
}

interface ProvenanceRaw {
  verdict: string;
  accountable_owner: string | null;
  note: string;
  chain: ProvenanceStepRaw[];
}

function stepStatus(
  step: ProvenanceStepRaw,
  accountableOwner: string | null,
): string {
  switch (step.step) {
    case "certificate":
      return "recorded";
    case "port_fingerprint":
      return step.source.includes("pending") ? "pending" : "recorded";
    case "server_anchor":
    case "issuance_records":
      return step.confidence ? "evidence on file" : "lookup still owed";
    case "attestation":
      return accountableOwner
        ? "ready — owner named from a real record"
        : "open — next action";
    default:
      return "";
  }
}

export async function fetchProvenance(identityId: string): Promise<Provenance> {
  const p = await api<ProvenanceRaw>(`/identities/${identityId}/provenance`);
  return {
    verdict: p.verdict,
    accountable_owner: p.accountable_owner,
    note: p.note,
    chain: p.chain.map((s) => ({
      step: s.step,
      label: STEP_LABELS[s.step] ?? s.step,
      status: stepStatus(s, p.accountable_owner),
      finding: s.finding,
      source: s.source,
      confidence: s.confidence,
    })),
  };
}

// --- import ----------------------------------------------------------------------

export interface ImportResult {
  domain: string;
  imported: number;
  updated: number;
  total: number;
  error: string | null;
}

export async function importCertspotter(domain: string): Promise<ImportResult> {
  return api<ImportResult>("/discovery/import/certspotter", {
    method: "POST",
    body: JSON.stringify({ domain }),
  });
}
