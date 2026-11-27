import { useState } from "react";
import { AlertCircle, Check, Download, Loader2 } from "lucide-react";
import { importCertspotter } from "@/lib/api";

interface ImportPanelProps {
  onImported?: () => void;
}

export function ImportPanel({ onImported }: ImportPanelProps) {
  const [domain, setDomain] = useState("");
  const [status, setStatus] = useState<"idle" | "loading" | "done" | "error">("idle");
  const [message, setMessage] = useState("");

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const target = domain.trim();
    if (!target) return;
    setStatus("loading");
    try {
      const result = await importCertspotter(target);
      if (result.error) {
        setStatus("error");
        setMessage(`Import for ${result.domain}: ${result.error}`);
      } else {
        setStatus("done");
        setMessage(
          `Imported certificates for ${result.domain}: ${result.imported} new, ${result.updated} updated.`,
        );
        onImported?.();
      }
    } catch (err) {
      setStatus("error");
      setMessage(
        `Import for ${target}: ${err instanceof Error ? err.message : "request failed"}`,
      );
    }
  }

  return (
    <section className="border border-[#292929] bg-[#0b0b0b] p-5 sm:p-6">
      <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-5">
        <div>
          <div className="flex items-center gap-2 text-[11px] uppercase tracking-[.13em] text-[#8a8a8a]"><Download className="w-3.5 h-3.5" /> Import certificates</div>
          <p className="text-[13px] text-[#8b8b8b] mt-2 max-w-xl leading-relaxed">Pull real certificates from public Certificate Transparency logs. They arrive as orphans — the logs prove a cert exists, never who owns it.</p>
        </div>
        <form onSubmit={submit} className="flex gap-2 w-full lg:w-auto">
          <input value={domain} onChange={(e) => setDomain(e.target.value)} placeholder="github.com" className="h-10 w-full lg:w-56 bg-[#050505] border border-[#303030] px-3 text-[13px] text-white placeholder:text-[#565656] outline-none focus:border-[#777] transition" />
          <button disabled={status === "loading"} className="h-10 shrink-0 inline-flex items-center gap-2 border border-white bg-white text-black px-4 text-[12px] font-medium hover:bg-[#d9d9d9] disabled:opacity-60 transition">
            {status === "loading" ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Download className="w-3.5 h-3.5" />} Import
          </button>
        </form>
      </div>
      {status !== "idle" && <div className={`mt-4 flex items-center gap-2 text-[12px] ${status === "error" ? "text-[#e7a0a0]" : "text-[#b8d5bb]"}`}>{status === "error" ? <AlertCircle className="w-3.5 h-3.5" /> : <Check className="w-3.5 h-3.5" />}{message}</div>}
    </section>
  );
}
