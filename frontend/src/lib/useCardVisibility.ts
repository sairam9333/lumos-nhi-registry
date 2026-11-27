import { useCallback, useState } from "react";

/**
 * Which stat cards the user has hidden via "Configure view".
 * Persisted in this browser's localStorage — it is a display
 * preference for the user's own app, not application data.
 */
const STORAGE_KEY = "nhi-hidden-stat-cards";

/** Every card key the stats section can render: the three totals
 *  plus one per backend identity type. */
export const STAT_CARD_KEYS: { key: string; label: string }[] = [
  { key: "Identities", label: "Identities" },
  { key: "Orphaned", label: "Orphaned" },
  { key: "Owned", label: "Owned" },
  { key: "certificate", label: "Certificate" },
  { key: "service_account", label: "Service account" },
  { key: "api_key", label: "API key" },
  { key: "agent", label: "Agent" },
  { key: "mcp_server", label: "MCP server" },
];

function load(): Set<string> {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return new Set();
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? new Set(parsed.map(String)) : new Set();
  } catch {
    return new Set();
  }
}

export function useCardVisibility() {
  const [hidden, setHidden] = useState<Set<string>>(load);

  const toggle = useCallback((key: string) => {
    setHidden((prev) => {
      const next = new Set(prev);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      try {
        localStorage.setItem(STORAGE_KEY, JSON.stringify([...next]));
      } catch {
        /* storage unavailable — state still applies for this session */
      }
      return next;
    });
  }, []);

  return { hidden, toggle };
}
