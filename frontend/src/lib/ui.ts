import type { PrivilegeLevel } from "@/types";

export function privilegeClasses(level: PrivilegeLevel): string {
  switch (level) {
    case "critical": return "bg-[#202020] text-white border border-[#626262]";
    case "high": return "bg-[#1a1a1a] text-[#e5e5e5] border border-[#4a4a4a]";
    case "medium": return "bg-[#151515] text-[#bdbdbd] border border-[#383838]";
    case "low": return "bg-[#101010] text-[#888] border border-[#2d2d2d]";
  }
}

export function flagClasses(flag: string): string {
  if (flag.includes("critical") || flag.includes("high-privilege")) return "bg-[#242424] text-white border border-[#5a5a5a]";
  if (flag.includes("expires") || flag.includes("orphan-for")) return "bg-[#1b1b1b] text-[#d1d1d1] border border-[#464646]";
  if (flag.includes("never")) return "bg-[#151515] text-[#a8a8a8] border border-[#373737]";
  return "bg-[#111] text-[#888] border border-[#2b2b2b]";
}

export function statusStepClasses(status: string): string {
  if (status.includes("ready") || status.includes("evidence") || status === "recorded") return "text-[#e5e5e5] bg-[#1b1b1b] border border-[#4a4a4a]";
  if (status.includes("open") || status.includes("owed") || status.includes("pending")) return "text-[#bdbdbd] bg-[#141414] border border-[#393939]";
  return "text-[#999] bg-[#101010] border border-[#2b2b2b]";
}

export function confidenceColor(confidence: number): string {
  if (confidence >= 80) return "text-white";
  if (confidence >= 60) return "text-[#c2c2c2]";
  return "text-[#919191]";
}
