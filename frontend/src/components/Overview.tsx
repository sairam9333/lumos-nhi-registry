import { useEffect, useState } from "react";
import { fetchStats, type RegistryStats } from "@/lib/api";
import { StatsCards } from "@/components/StatsCards";
import { OwnersList } from "@/components/OwnersList";
import type { View } from "@/types";

interface OverviewProps {
  refreshKey?: number;
  hiddenCards: Set<string>;
  onReview: (view: View, label: string) => void;
}

/**
 * The Overview tab: the registry's numbers and people, without the
 * Product view's hero, import panel, or triage queue.
 */
export function Overview({ refreshKey = 0, hiddenCards, onReview }: OverviewProps) {
  const [stats, setStats] = useState<RegistryStats | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let live = true;
    fetchStats()
      .then((s) => {
        if (live) {
          setStats(s);
          setError(null);
        }
      })
      .catch((e: Error) => {
        if (live) setError(e.message);
      });
    return () => {
      live = false;
    };
  }, [refreshKey]);

  const orphanShare = stats && stats.total > 0 ? Math.round((stats.orphans / stats.total) * 100) : 0;
  const typeSummary = stats
    ? Object.entries(stats.byType)
        .map(([t, n]) => `${n} ${t.replace(/_/g, " ")}${n === 1 ? "" : "s"}`)
        .join(" · ")
    : "";

  return (
    <div className="animate-in space-y-8">
      <div>
        <div className="text-[10px] uppercase tracking-[.16em] text-[#777]">Overview</div>
        <h1 className="mt-2 text-2xl font-medium tracking-[-.04em] text-white">The registry at a glance</h1>
        {error && <p className="mt-2 text-[13px] text-[#e7a0a0]">Could not load the summary: {error}</p>}
        {stats && (
          <p className="mt-2 text-[13.5px] leading-relaxed text-[#a8a8a8] max-w-2xl">
            {stats.total} non-human identities are tracked. {stats.owned} have an
            owner; {stats.orphans} are orphaned ({orphanShare}% of the registry)
            and waiting in the Product view's queue. By type: {typeSummary}.
          </p>
        )}
      </div>
      <StatsCards refreshKey={refreshKey} hidden={hiddenCards} />
      <OwnersList onReview={onReview} refreshKey={refreshKey} />
    </div>
  );
}
