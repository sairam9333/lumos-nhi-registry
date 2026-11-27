import { useEffect, useState } from "react";
import { Users, ChevronRight } from "lucide-react";
import { fetchOwners } from "@/lib/api";
import type { OwnerRow, View } from "@/types";

interface OwnersListProps {
  onReview: (view: View, label: string) => void;
  refreshKey?: number;
}

export function OwnersList({ onReview, refreshKey = 0 }: OwnersListProps) {
  const [ownerRows, setOwnerRows] = useState<OwnerRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let live = true;
    setLoading(true);
    fetchOwners()
      .then((rows) => {
        if (live) {
          setOwnerRows(rows);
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

  return (
    <section className="border border-[#292929] bg-[#0b0b0b] overflow-hidden">
      <div className="flex items-center gap-2.5 px-5 sm:px-6 py-4 border-b border-[#292929]">
        <Users className="w-4.5 h-4.5 text-[#bdbdbd]" />
        <h2 className="text-[15px] font-semibold text-white">Owners</h2>
      </div>
      {loading && <div className="px-5 sm:px-6 py-4 text-[12.5px] text-[#888]">Loading owners…</div>}
      {error && <div className="px-5 sm:px-6 py-4 text-[12.5px] text-[#e7a0a0]">Could not load owners: {error}</div>}
      <div className="divide-y divide-[#252525]">
        {ownerRows.map((o) => (
          <button
            key={o.id}
            onClick={() => onReview({ name: "review", ownerId: o.id }, o.name)}
            className="w-full flex items-center gap-4 px-5 sm:px-6 py-3.5 hover:bg-white/[0.04] transition group text-left"
          >
            <div className="w-9 h-9 rounded-full bg-[#1b1b1b] border border-[#3a3a3a] grid place-items-center text-[12px] font-semibold text-white shrink-0">
              {o.name.split(" ").map((p) => p[0]).join("").slice(0, 2)}
            </div>
            <div className="flex-1 min-w-0">
              <div className="font-medium text-white text-[14px] truncate">{o.name}</div>
              <div className="text-[12px] text-slate-500 truncate">{o.team} · {o.email}</div>
            </div>
            <div className="text-right shrink-0">
              <div className="text-[13px] font-semibold text-white tabular-nums">{o.count}</div>
              <div className="text-[11px] text-slate-500">identities</div>
            </div>
            <ChevronRight className="w-4 h-4 text-slate-600 group-hover:text-slate-300 group-hover:translate-x-0.5 transition" />
          </button>
        ))}
      </div>
    </section>
  );
}
