import { useEffect, useState } from "react";
import { ArrowLeft, FileBadge, Mail, ShieldAlert } from "lucide-react";
import type { Owner, ReviewItem, View } from "@/types";
import { fetchReview } from "@/lib/api";
import { privilegeClasses, flagClasses } from "@/lib/ui";

interface ReviewPageProps {
  ownerId: string;
  onBack: () => void;
  onProvenance: (v: View, label: string) => void;
}

export function ReviewPage({ ownerId, onBack, onProvenance }: ReviewPageProps) {
  const [owner, setOwner] = useState<Owner | null>(null);
  const [items, setItems] = useState<ReviewItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let live = true;
    setLoading(true);
    fetchReview(ownerId)
      .then((r) => {
        if (live) {
          setOwner(r.owner);
          setItems(r.items);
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
  }, [ownerId]);

  if (loading) {
    return <div className="text-[13px] text-[#888]">Loading access review…</div>;
  }
  if (error || !owner) {
    return (
      <div className="animate-in">
        <button
          onClick={onBack}
          className="inline-flex items-center gap-1.5 text-[13px] text-slate-400 hover:text-white transition mb-5"
        >
          <ArrowLeft className="w-4 h-4" /> Back to dashboard
        </button>
        <div className="border border-[#292929] bg-[#0b0b0b] p-5 text-[13px] text-[#e7a0a0]">
          Could not load this review{error ? `: ${error}` : ""}.
        </div>
      </div>
    );
  }

  return (
    <div className="animate-in">
      <button
        onClick={onBack}
        className="inline-flex items-center gap-1.5 text-[13px] text-slate-400 hover:text-white transition mb-5"
      >
        <ArrowLeft className="w-4 h-4" /> Back to dashboard
      </button>

      <div className="flex flex-col sm:flex-row sm:items-end gap-4 mb-6">
        <div className="w-14 h-14 rounded-2xl bg-[#1b1b1b] border border-[#3a3a3a] grid place-items-center text-[18px] font-semibold text-white">
          {owner.name.split(" ").map((p) => p[0]).join("").slice(0, 2)}
        </div>
        <div className="flex-1">
          <h1 className="text-xl sm:text-2xl font-semibold tracking-tight text-white">
            Access review — {owner.name}
          </h1>
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[13px] text-slate-400 mt-1">
            <span className="inline-flex items-center gap-1.5">
              <Mail className="w-3.5 h-3.5" /> {owner.email}
            </span>
            <span className="text-slate-600">·</span>
            <span>{owner.team}</span>
            <span className="text-slate-600">·</span>
            <span>{items.length} identities owned</span>
          </div>
        </div>
      </div>

      <div className="border border-[#292929] bg-[#0b0b0b] px-4 py-3 text-[13px] text-slate-300 mb-5">
        Certify each identity is still needed, or flag it for revocation.
      </div>

      <div className="border border-[#292929] bg-[#0b0b0b] overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-[13px]">
            <thead>
              <tr className="text-[11px] uppercase tracking-wider text-slate-500">
                <th className="font-medium px-5 sm:px-6 py-3">Identity</th>
                <th className="font-medium px-3 py-3">Type</th>
                <th className="font-medium px-3 py-3">Privilege</th>
                <th className="font-medium px-3 py-3 hidden sm:table-cell">Last used</th>
                <th className="font-medium px-5 sm:px-6 py-3">Risk flags</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#252525]">
              {items.map((i) => (
                <tr key={i.id} className="hover:bg-white/[0.015] transition">
                  <td className="px-5 sm:px-6 py-4">
                    <div className="flex items-start gap-2.5">
                      <FileBadge className="w-4 h-4 text-slate-500 mt-0.5 shrink-0" />
                      <div>
                        <div className="font-medium text-white">{i.name}</div>
                        <div className="text-[12px] text-slate-500 mt-0.5">{i.source}</div>
                        {i.type === "certificate" && (
                          <button
                            onClick={() => onProvenance({ name: "provenance", identityId: i.id }, i.name)}
                            className="mt-1.5 text-[11.5px] text-[#c8c8c8] hover:text-white underline-offset-2 hover:underline"
                          >
                            provenance
                          </button>
                        )}
                      </div>
                    </div>
                  </td>
                  <td className="px-3 py-4 capitalize text-slate-300">{i.type.replace(/[-_]/g, " ")}</td>
                  <td className="px-3 py-4">
                    <span className={`inline-flex items-center px-2 py-0.5 rounded-md text-[11.5px] font-medium capitalize ${privilegeClasses(i.privilege_level)}`}>
                      {i.privilege_level}
                    </span>
                  </td>
                  <td className="px-3 py-4 hidden sm:table-cell text-slate-300">
                    {i.last_used_at || (
                      <span className="inline-flex items-center gap-1 text-[#cfcfcf]">
                        <ShieldAlert className="w-3.5 h-3.5" /> never
                      </span>
                    )}
                  </td>
                  <td className="px-5 sm:px-6 py-4">
                    <div className="flex flex-wrap gap-1">
                      {i.risk_flags.length === 0 && (
                        <span className="text-[12px] text-emerald-300">none</span>
                      )}
                      {i.risk_flags.map((f) => (
                        <span
                          key={f}
                          className={`inline-flex items-center px-2 py-0.5 rounded-md text-[11px] font-medium ${flagClasses(f)}`}
                        >
                          {f}
                        </span>
                      ))}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
