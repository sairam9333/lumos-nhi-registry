import { useEffect, useMemo, useState } from "react";
import { ChevronDown, ChevronRight, FileBadge, Search } from "lucide-react";
import type { View } from "@/types";
import { fetchIdentities, type IdentityRow } from "@/lib/api";
import { privilegeClasses, flagClasses } from "@/lib/ui";

interface RegistryExplorerProps {
  refreshKey?: number;
  onProvenance: (view: View, label: string) => void;
}

const TYPE_OPTIONS = ["all", "certificate", "service_account", "api_key", "agent", "mcp_server"];
const STATUS_OPTIONS = ["all", "orphan", "owned"];

export function RegistryExplorer({ refreshKey = 0, onProvenance }: RegistryExplorerProps) {
  const [rows, setRows] = useState<IdentityRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");
  const [expandedId, setExpandedId] = useState<string | null>(null);

  useEffect(() => {
    let live = true;
    setLoading(true);
    fetchIdentities()
      .then((r) => {
        if (live) {
          setRows(r);
          setError(null);
          setLoading(false);
        }
      })
      .catch((e: Error) => {
        if (live) {
          setError(e.message);
          setLoading(false);
        }
      });
    return () => {
      live = false;
    };
  }, [refreshKey]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return rows.filter((r) => {
      if (typeFilter !== "all" && r.type !== typeFilter) return false;
      if (statusFilter !== "all" && r.status !== statusFilter) return false;
      if (q && !r.name.toLowerCase().includes(q)) return false;
      return true;
    });
  }, [rows, search, typeFilter, statusFilter]);

  return (
    <div className="animate-in space-y-5">
      <div>
        <div className="text-[10px] uppercase tracking-[.16em] text-[#777]">Registry explorer</div>
        <h1 className="mt-2 text-2xl font-medium tracking-[-.04em] text-white">Every identity in the registry</h1>
        <p className="mt-2 text-[13px] text-[#969696] max-w-lg leading-relaxed">
          Search and filter all identities. Open a row to see its recorded
          details; certificates open their provenance proof chain.
        </p>
      </div>

      <div className="flex flex-col sm:flex-row gap-2.5">
        <label className="flex items-center gap-2 flex-1 bg-[#0b0b0b] border border-[#303030] px-3 h-10 focus-within:border-[#777] transition">
          <Search className="w-3.5 h-3.5 text-[#666] shrink-0" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by name…"
            className="w-full bg-transparent text-[13px] text-white placeholder:text-[#565656] outline-none"
          />
        </label>
        <select
          value={typeFilter}
          onChange={(e) => setTypeFilter(e.target.value)}
          className="h-10 bg-[#0b0b0b] border border-[#303030] px-3 text-[13px] text-white outline-none focus:border-[#777] transition"
          aria-label="Filter by type"
        >
          {TYPE_OPTIONS.map((t) => (
            <option key={t} value={t}>
              {t === "all" ? "All types" : t.replace(/_/g, " ")}
            </option>
          ))}
        </select>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="h-10 bg-[#0b0b0b] border border-[#303030] px-3 text-[13px] text-white outline-none focus:border-[#777] transition"
          aria-label="Filter by status"
        >
          {STATUS_OPTIONS.map((s) => (
            <option key={s} value={s}>
              {s === "all" ? "All statuses" : s}
            </option>
          ))}
        </select>
      </div>

      {loading && <div className="text-[13px] text-[#888]">Loading registry…</div>}
      {error && (
        <div className="border border-[#292929] bg-[#0b0b0b] p-5 text-[13px] text-[#e7a0a0]">
          Could not load the registry: {error}
        </div>
      )}

      {!loading && !error && (
        <section className="border border-[#292929] bg-[#0b0b0b] overflow-hidden">
          <div className="px-5 sm:px-6 py-3.5 border-b border-[#292929] text-[12px] text-[#888]">
            {filtered.length} of {rows.length} identities
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-[13px]">
              <thead>
                <tr className="text-[11px] uppercase tracking-wider text-slate-500">
                  <th className="font-medium px-5 sm:px-6 py-3">Identity</th>
                  <th className="font-medium px-3 py-3">Type</th>
                  <th className="font-medium px-3 py-3">Status</th>
                  <th className="font-medium px-3 py-3">Privilege</th>
                  <th className="font-medium px-3 py-3 hidden md:table-cell">Source</th>
                  <th className="font-medium px-5 sm:px-6 py-3 text-right">Detail</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#252525]">
                {filtered.map((r) => {
                  const expanded = expandedId === r.id;
                  return [
                    <tr key={r.id} className="hover:bg-white/[0.015] transition">
                      <td className="px-5 sm:px-6 py-3.5">
                        <div className="flex items-start gap-2.5">
                          <FileBadge className="w-4 h-4 text-slate-500 mt-0.5 shrink-0" />
                          <div>
                            <div className="font-medium text-white">{r.name}</div>
                            <div className="text-[11.5px] text-slate-500 mt-0.5">{r.id}</div>
                          </div>
                        </div>
                      </td>
                      <td className="px-3 py-3.5 capitalize text-slate-300">{r.type.replace(/_/g, " ")}</td>
                      <td className="px-3 py-3.5">
                        <span className={`inline-flex items-center px-2 py-0.5 rounded-md text-[11.5px] font-medium capitalize ${r.status === "orphan" ? "bg-[#1b1b1b] text-[#e5e5e5] border border-[#4a4a4a]" : "bg-[#101010] text-[#999] border border-[#2d2d2d]"}`}>
                          {r.status}
                        </span>
                      </td>
                      <td className="px-3 py-3.5">
                        <span className={`inline-flex items-center px-2 py-0.5 rounded-md text-[11.5px] font-medium capitalize ${privilegeClasses(r.privilege_level)}`}>
                          {r.privilege_level}
                        </span>
                      </td>
                      <td className="px-3 py-3.5 hidden md:table-cell text-slate-400">{r.source}</td>
                      <td className="px-5 sm:px-6 py-3.5 text-right whitespace-nowrap">
                        {r.type === "certificate" && (
                          <button
                            onClick={() => onProvenance({ name: "provenance", identityId: r.id }, r.name)}
                            className="mr-3 text-[12px] text-[#c8c8c8] hover:text-white underline-offset-2 hover:underline"
                          >
                            provenance
                          </button>
                        )}
                        <button
                          onClick={() => setExpandedId(expanded ? null : r.id)}
                          aria-expanded={expanded}
                          className="inline-flex items-center gap-1 text-[12px] text-[#c8c8c8] hover:text-white transition"
                        >
                          {expanded ? <ChevronDown className="w-3.5 h-3.5" /> : <ChevronRight className="w-3.5 h-3.5" />}
                          {expanded ? "hide" : "details"}
                        </button>
                      </td>
                    </tr>,
                    expanded ? (
                      <tr key={`${r.id}-detail`} className="bg-[#080808]">
                        <td colSpan={6} className="px-5 sm:px-6 py-4">
                          <div className="grid sm:grid-cols-2 gap-x-8 gap-y-1.5 text-[12.5px] max-w-3xl">
                            <DetailRow label="Created" value={r.created_at} />
                            <DetailRow label="Last used" value={r.last_used_at ?? "never"} />
                            <DetailRow label="Expires" value={r.expires_at ?? "—"} />
                            <DetailRow label="Owner" value={r.owner_id ?? "none — orphan"} />
                            {Object.entries(r.detail ?? {}).map(([k, v]) => (
                              <DetailRow key={k} label={k} value={formatDetailValue(v)} />
                            ))}
                          </div>
                          {r.risk_flags.length > 0 && (
                            <div className="flex flex-wrap gap-1 mt-3">
                              {r.risk_flags.map((f) => (
                                <span key={f} className={`inline-flex items-center px-2 py-0.5 rounded-md text-[11px] font-medium ${flagClasses(f)}`}>
                                  {f}
                                </span>
                              ))}
                            </div>
                          )}
                        </td>
                      </tr>
                    ) : null,
                  ];
                })}
                {filtered.length === 0 && (
                  <tr>
                    <td colSpan={6} className="px-5 sm:px-6 py-6 text-[13px] text-[#888]">
                      No identities match these filters.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  );
}

function DetailRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex gap-2">
      <span className="text-[#666] capitalize shrink-0">{label.replace(/_/g, " ")}:</span>
      <span className="text-[#d6d6d6] break-all">{value}</span>
    </div>
  );
}

function formatDetailValue(v: unknown): string {
  if (v === null || v === undefined) return "—";
  if (Array.isArray(v)) return v.map((x) => String(x)).join(", ");
  if (typeof v === "object") return JSON.stringify(v);
  return String(v);
}
