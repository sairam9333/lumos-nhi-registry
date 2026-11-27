import { useEffect, useMemo, useState } from "react";
import { fetchStats, type RegistryStats } from "@/lib/api";
import { AlertTriangle, Bot, CheckCircle2, FileBadge, Fingerprint, Key, KeyRound, Server } from "lucide-react";

const TYPE_ICONS: Record<string, typeof KeyRound> = {
  certificate: FileBadge,
  service_account: KeyRound,
  api_key: Key,
  agent: Bot,
  mcp_server: Server,
};

interface StatsCardsProps {
  refreshKey?: number;
  /** Card keys hidden via "Configure view" (see lib/useCardVisibility). */
  hidden?: Set<string>;
}

export function StatsCards({ refreshKey = 0, hidden }: StatsCardsProps) {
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

  const cards = useMemo(
    () =>
      stats
        ? [
            { key: "Identities", label: "Identities", value: stats.total, icon: Fingerprint },
            { key: "Orphaned", label: "Orphaned", value: stats.orphans, icon: AlertTriangle },
            { key: "Owned", label: "Owned", value: stats.owned, icon: CheckCircle2 },
            ...Object.entries(stats.byType).map(([label, value]) => ({ key: label, label, value, icon: TYPE_ICONS[label] ?? KeyRound })),
          ].filter((c) => !hidden?.has(c.key))
        : [],
    [stats, hidden],
  );

  if (error) {
    return (
      <div className="border border-[#292929] bg-[#0b0b0b] p-4 text-[12.5px] text-[#e7a0a0]">
        Could not load registry overview: {error}
      </div>
    );
  }
  if (!stats) {
    return (
      <div className="border border-[#292929] bg-[#0b0b0b] p-4 text-[12.5px] text-[#888]">
        Loading registry overview…
      </div>
    );
  }

  return (
    <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-7 gap-px border border-[#292929] bg-[#292929]">
      {cards.map((card, index) => (
        <div key={card.key} className="bg-[#0b0b0b] p-4 min-h-[88px] hover:bg-[#121212] transition animate-in" style={{ animationDelay: `${index * 35}ms` }}>
          <div className="flex justify-between items-start">
            <span className="text-[10px] uppercase tracking-[.12em] text-[#777] capitalize">{card.label.replace(/[-_]/g, " ")}</span>
            <card.icon className="w-3.5 h-3.5 text-[#777]" strokeWidth={1.7} />
          </div>
          <div className="mt-3 text-2xl font-medium tracking-[-.04em] text-white tabular-nums">{card.value}</div>
        </div>
      ))}
    </div>
  );
}
