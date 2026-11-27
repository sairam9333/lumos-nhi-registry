// The backend's identity types (app/models CHECK constraint), verbatim.
export type IdentityType = "certificate" | "service_account" | "api_key" | "agent" | "mcp_server";
export type PrivilegeLevel = "low" | "medium" | "high" | "critical";
export type IdentityStatus = "owned" | "orphan";

export interface Identity {
  id: string;
  name: string;
  type: IdentityType;
  status: IdentityStatus;
  privilege_level: PrivilegeLevel;
  source: string;
  created_at: string;
  last_used_at: string | null;
  expires_at: string | null;
  owner_id: string | null;
  detail: Record<string, unknown>;
}

export interface Owner {
  id: string;
  name: string;
  team: string;
  email: string;
}

export interface Suggestion {
  owner_id: string;
  owner_name: string;
  team: string;
  confidence: number;
  rule: string;
  evidence: string[];
}

export interface OrphanRow extends Identity {
  age_days: number;
  risk_flags: string[];
  suggestion: Suggestion | null;
}

export interface OwnerRow extends Owner {
  count: number;
}

export interface ReviewItem extends Identity {
  risk_flags: string[];
}

export interface ProvenanceStep {
  step: string;
  label: string;
  status: string;
  finding: string;
  source: string;
  confidence: number | null;
}

export interface Provenance {
  verdict: string;
  accountable_owner: string | null;
  note: string;
  chain: ProvenanceStep[];
}

export type View =
  | { name: "home" }
  | { name: "overview" }
  | { name: "explorer" }
  | { name: "review"; ownerId: string }
  | { name: "provenance"; identityId: string };
