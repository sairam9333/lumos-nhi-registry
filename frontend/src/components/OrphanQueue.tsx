import { useEffect, useState } from "react";
import {
  Check,
  X,
  UserPlus,
  FileBadge,
  ShieldAlert,
  Clock,
  ChevronRight,
} from "lucide-react";
import type { OrphanRow, View } from "@/types";
import { assignOwner, fetchOrphans, rejectSuggestion } from "@/lib/api";
import { privilegeClasses, flagClasses, confidenceColor } from "@/lib/ui";

interface OrphanQueueProps {
  refreshKey?: number;
  onChanged?: () => void;
  onProvenance?: (view: View, label: string) => void;
}

export function OrphanQueue({ refreshKey = 0, onChanged, onProvenance }: OrphanQueueProps) {
  const [rows, setRows] = useState<OrphanRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [actor, setActor] = useState<Record<string, string>>({});
  const [rowError, setRowError] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState<Record<string, boolean>>({});

  useEffect(() => {
    let live = true;
    setLoading(true);
    fetchOrphans()
      .then((r) => {
        if (live) {
          setRows(r);
          setLoadError(null);
          setLoading(false);
        }
      })
      .catch((e: Error) => {
        if (live) {
          setLoadError(e.message);
          setLoading(false);
        }
      });
    return () => {
      live = false;
    };
  }, [refreshKey]);

  function fail(id: string, message: string) {
    setRowError((prev) => ({ ...prev, [id]: message }));
    setBusy((prev) => ({ ...prev, [id]: false }));
  }

  async function approve(row: OrphanRow) {
    const name = (actor[row.id] || "").trim();
    if (!row.suggestion) return;
    if (!name) return fail(row.id, "Enter your name — a human must approve.");
    setBusy((prev) => ({ ...prev, [row.id]: true }));
    setRowError((prev) => ({ ...prev, [row.id]: "" }));
    try {
      await assignOwner(row.id, row.suggestion.owner_id, name);
      setRows((r) => r.filter((x) => x.id !== row.id));
      onChanged?.();
    } catch (e) {
      fail(row.id, e instanceof Error ? e.message : "assign failed");
    }
  }

  async function reject(row: OrphanRow) {
    const name = (actor[row.id] || "").trim();
    if (!name) return fail(row.id, "Enter your name — a human must reject.");
    setBusy((prev) => ({ ...prev, [row.id]: true }));
    setRowError((prev) => ({ ...prev, [row.id]: "" }));
    try {
      await rejectSuggestion(row.id, row.suggestion?.owner_id ?? null, name);
      setRows((r) => r.filter((x) => x.id !== row.id));
      onChanged?.();
    } catch (e) {
      fail(row.id, e instanceof Error ? e.message : "reject failed");
    }
  }

  if (loading) {
    return (
      <section id="orphan-queue" className="border border-[#292929] bg-[#0b0b0b] p-5 text-[12.5px] text-[#888]">
        Loading orphan queue…
      </section>
    );
  }
  if (loadError) {
    return (
      <section id="orphan-queue" className="border border-[#292929] bg-[#0b0b0b] p-5 text-[12.5px] text-[#e7a0a0]">
        Could not load the orphan queue: {loadError}
      </section>
    );
  }

  return (
    <section id="orphan-queue" className="border border-[#292929] bg-[#0b0b0b] overflow-hidden">
      <div className="flex items-center justify-between px-5 sm:px-6 py-4 border-b border-[#292929]">
        <div className="flex items-center gap-2.5">
          <ShieldAlert className="w-4.5 h-4.5 text-[#bdbdbd]" />
          <h2 className="text-[15px] font-semibold text-white">
            Orphan queue
          </h2>
          <span className="text-[12px] px-2 py-0.5 rounded-full bg-[#1c1c1c] text-[#d6d6d6] border border-[#3c3c3c]">
            {rows.length}
          </span>
        </div>
        <span className="text-[12px] text-slate-500 hidden sm:block">
          Triage unowned identities
        </span>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left text-[13px]">
          <thead>
            <tr className="text-[11px] uppercase tracking-wider text-slate-500">
              <th className="font-medium px-5 sm:px-6 py-3">Identity</th>
              <th className="font-medium px-3 py-3">Privilege</th>
              <th className="font-medium px-3 py-3 hidden md:table-cell">Created / age</th>
              <th className="font-medium px-3 py-3">Risk flags</th>
              <th className="font-medium px-3 py-3">Suggested owner</th>
              <th className="font-medium px-5 sm:px-6 py-3 text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#252525]">
            {rows.map((o) => (
              <tr key={o.id} className="hover:bg-white/[0.015] transition">
                <td className="px-5 sm:px-6 py-4">
                  <div className="flex items-start gap-2.5">
                    <FileBadge className="w-4 h-4 text-slate-500 mt-0.5 shrink-0" />
                    <div>
                      <div className="font-medium text-white">{o.name}</div>
                      <div className="text-[12px] text-slate-500 mt-0.5">
                        {o.type.replace(/_/g, " ")} · {o.source}
                      </div>
                      {(o.detail.source === "certspotter" || o.source === "certspotter") && (
                        <span className="mt-1.5 inline-flex items-center gap-1 text-[11px] px-2 py-0.5 rounded-full bg-[#171717] text-[#bdbdbd] border border-[#353535]">
                          via Certificate Transparency
                        </span>
                      )}
                      {o.type === "certificate" && onProvenance && (
                        <div>
                          <button
                            onClick={() => onProvenance({ name: "provenance", identityId: o.id }, o.name)}
                            className="mt-1.5 text-[11.5px] text-[#c8c8c8] hover:text-white underline-offset-2 hover:underline"
                          >
                            provenance
                          </button>
                        </div>
                      )}
                    </div>
                  </div>
                </td>
                <td className="px-3 py-4">
                  <span className={`inline-flex items-center px-2 py-0.5 rounded-md text-[11.5px] font-medium capitalize ${privilegeClasses(o.privilege_level)}`}>
                    {o.privilege_level}
                  </span>
                </td>
                <td className="px-3 py-4 hidden md:table-cell">
                  <div className="text-slate-300">{o.created_at}</div>
                  <div className="text-[11.5px] text-slate-500 mt-0.5 flex items-center gap-1">
                    <Clock className="w-3 h-3" /> {o.age_days} days
                  </div>
                </td>
                <td className="px-3 py-4">
                  <div className="flex flex-wrap gap-1">
                    {o.risk_flags.length === 0 && (
                      <span className="text-[12px] text-slate-500">—</span>
                    )}
                    {o.risk_flags.map((f) => (
                      <span
                        key={f}
                        className={`inline-flex items-center px-2 py-0.5 rounded-md text-[11px] font-medium ${flagClasses(f)}`}
                      >
                        {f}
                      </span>
                    ))}
                  </div>
                </td>
                <td className="px-3 py-4 max-w-[260px]">
                  {o.suggestion ? (
                    <div>
                      <div className="flex items-center gap-1.5">
                        <UserPlus className="w-3.5 h-3.5 text-[#bdbdbd]" />
                        <span className="font-medium text-white">{o.suggestion.owner_name}</span>
                      </div>
                      <div className="text-[12px] text-slate-400 mt-0.5">
                        {o.suggestion.team} ·{" "}
                        <span className={confidenceColor(o.suggestion.confidence)}>
                          {o.suggestion.confidence}/100
                        </span>
                      </div>
                      <div className="text-[11px] text-slate-500 mt-0.5">
                        rule: {o.suggestion.rule}
                      </div>
                      <ul className="mt-1.5 space-y-0.5">
                        {o.suggestion.evidence.map((e, i) => (
                          <li key={i} className="text-[11.5px] text-slate-400 flex gap-1.5 leading-snug">
                            <ChevronRight className="w-3 h-3 mt-0.5 text-slate-600 shrink-0" />
                            {e}
                          </li>
                        ))}
                      </ul>
                    </div>
                  ) : (
                    <span className="text-[12px] text-slate-500">
                      no rule matched — manual investigation
                    </span>
                  )}
                </td>
                <td className="px-5 sm:px-6 py-4">
                  {o.suggestion ? (
                    <div className="flex flex-col gap-2 min-w-[180px]">
                      <input
                        type="text"
                        value={actor[o.id] || ""}
                        onChange={(e) =>
                          setActor((a) => ({ ...a, [o.id]: e.target.value }))
                        }
                        placeholder="your name"
                        className="w-full bg-[#050505] border border-[#303030] focus:border-[#777] rounded-lg px-2.5 py-1.5 text-[12.5px] text-white placeholder:text-slate-600 outline-none transition"
                      />
                      <div className="flex gap-2">
                        <button
                          onClick={() => approve(o)}
                          disabled={busy[o.id]}
                          className="flex-1 inline-flex items-center justify-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-[#1b1b1b] hover:bg-[#2a2a2a] text-white border border-[#414141] text-[12.5px] font-medium transition disabled:opacity-50"
                        >
                          <Check className="w-3.5 h-3.5" /> Approve
                        </button>
                        <button
                          onClick={() => reject(o)}
                          disabled={busy[o.id]}
                          className="flex-1 inline-flex items-center justify-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-transparent hover:bg-[#191919] text-[#999] hover:text-white border border-[#303030] text-[12.5px] font-medium transition disabled:opacity-50"
                        >
                          <X className="w-3.5 h-3.5" /> Reject
                        </button>
                      </div>
                      {rowError[o.id] && (
                        <div className="text-[11.5px] text-[#e7a0a0] leading-snug">{rowError[o.id]}</div>
                      )}
                    </div>
                  ) : (
                    <span className="text-slate-600 text-[12px]">—</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
