import { useEffect, useState } from "react";
import { ArrowLeft, CheckCircle2, AlertTriangle, Link2 } from "lucide-react";
import type { Owner, Provenance } from "@/types";
import { fetchIdentity, fetchProvenance, type IdentityDetail } from "@/lib/api";
import { statusStepClasses, privilegeClasses } from "@/lib/ui";

interface ProvenancePageProps {
  identityId: string;
  onBack: () => void;
}

export function ProvenancePage({ identityId, onBack }: ProvenancePageProps) {
  const [ident, setIdent] = useState<IdentityDetail | null>(null);
  const [prov, setProv] = useState<Provenance | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let live = true;
    setLoading(true);
    Promise.all([fetchIdentity(identityId), fetchProvenance(identityId)])
      .then(([identity, provenance]) => {
        if (live) {
          setIdent(identity);
          setProv(provenance);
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
  }, [identityId]);

  if (loading) {
    return <div className="text-[13px] text-[#888]">Loading provenance…</div>;
  }
  if (error || !ident || !prov) {
    return (
      <div className="animate-in max-w-3xl">
        <button
          onClick={onBack}
          className="inline-flex items-center gap-1.5 text-[13px] text-slate-400 hover:text-white transition mb-5"
        >
          <ArrowLeft className="w-4 h-4" /> Back to dashboard
        </button>
        <div className="border border-[#292929] bg-[#0b0b0b] p-5 text-[13px] text-[#e7a0a0]">
          Could not load provenance{error ? `: ${error}` : ""}.
        </div>
      </div>
    );
  }
  const owner: Owner | null = ident.owner ?? null;

  return (
    <div className="animate-in max-w-3xl">
      <button
        onClick={onBack}
        className="inline-flex items-center gap-1.5 text-[13px] text-slate-400 hover:text-white transition mb-5"
      >
        <ArrowLeft className="w-4 h-4" /> Back to dashboard
      </button>

      <h1 className="text-xl sm:text-2xl font-semibold tracking-tight text-white">
        Provenance — {ident.name}
      </h1>

      <div className="mt-3 flex flex-wrap gap-x-3 gap-y-1 text-[13px] text-slate-400">
        <span className="capitalize">{ident.type.replace(/[-_]/g, " ")}</span>
        <span className="text-slate-600">·</span>
        <span>status: <span className="text-slate-300">{ident.status}</span></span>
        <span className="text-slate-600">·</span>
        <span>privilege:{" "}
          <span className={`inline-flex items-center px-1.5 py-0.5 rounded text-[11px] capitalize ${privilegeClasses(ident.privilege_level)}`}>
            {ident.privilege_level}
          </span>
        </span>
        <span className="text-slate-600">·</span>
        <span>source: <span className="text-slate-300">{ident.source}</span></span>
        <span className="text-slate-600">·</span>
        <span>created: <span className="text-slate-300">{ident.created_at}</span></span>
        <span className="text-slate-600">·</span>
        <span>last used: <span className="text-slate-300">{ident.last_used_at || "never"}</span></span>
        {ident.expires_at && (
          <>
            <span className="text-slate-600">·</span>
            <span>expires: <span className="text-slate-300">{ident.expires_at}</span></span>
          </>
        )}
      </div>

      {owner && (
        <p className="mt-3 text-[13px] text-slate-400">
          Registry owner: <span className="text-slate-200">{owner.name}</span> ({owner.team}) —
          assigned in the registry; the proof chain below is about who created this
          certificate and who is accountable for it.
        </p>
      )}

      <div className="mt-5 flex items-start gap-2.5 text-[14px]">
        <span className="text-slate-400">Verdict:</span>
        <span className="text-white font-medium">{prov.verdict}</span>
      </div>

      {prov.accountable_owner ? (
        <div className="mt-4 flex items-start gap-3 border border-[#444] bg-[#111] px-4 py-3.5">
          <CheckCircle2 className="w-5 h-5 text-white mt-0.5 shrink-0" />
          <div className="text-[13.5px] text-[#dedede]">
            <strong className="font-semibold">Accountable owner:</strong>{" "}
            {prov.accountable_owner} — named from a real CMDB server record in
            this identity's evidence, not guessed.
          </div>
        </div>
      ) : (
        <div className="mt-4 flex items-start gap-3 border border-[#383838] bg-[#101010] px-4 py-3.5">
          <AlertTriangle className="w-5 h-5 text-[#c7c7c7] mt-0.5 shrink-0" />
          <div className="text-[13.5px] text-[#cfcfcf]">
            <strong className="font-semibold">No accountable owner is proven for this identity.</strong>{" "}
            No owner is named here because no record backs one yet. The chain
            below shows what is known, which lookup is still owed, and the open
            next action — the attestation step.
          </div>
        </div>
      )}

      <h2 className="text-[15px] font-semibold text-white mt-8 mb-3">Proof chain</h2>
      <ol className="relative border-l border-[#373737] ml-3">
        {prov.chain.map((s, i) => (
          <li key={s.step} className="relative pl-7 pb-5 last:pb-0 animate-in" style={{ animationDelay: `${i * 60}ms` }}>
            <span className="absolute -left-[9px] top-1 w-4 h-4 rounded-full bg-[#0b0b0b] ring-2 ring-[#484848] grid place-items-center">
              <span className="w-1.5 h-1.5 rounded-full bg-white" />
            </span>
            <div className="border border-[#292929] bg-[#0b0b0b] p-4">
              <div className="flex items-center gap-2 flex-wrap">
                <h3 className="text-[14px] font-semibold text-white">
                  Step {i + 1} — {s.label}
                </h3>
                <span className={`inline-flex items-center px-2 py-0.5 rounded-md text-[11px] font-medium ${statusStepClasses(s.status)}`}>
                  {s.status}
                </span>
              </div>
              <p className="mt-2 text-[13px] text-slate-300 leading-relaxed">{s.finding}</p>
              <div className="mt-2 flex items-center gap-1.5 text-[11.5px] text-slate-500">
                <Link2 className="w-3 h-3" />
                source: <span className="text-slate-400">{s.source}</span>
                {s.confidence !== null && (
                  <>
                    <span className="text-slate-600">·</span>
                    <span className="text-slate-400">confidence {s.confidence}/100</span>
                  </>
                )}
              </div>
            </div>
          </li>
        ))}
      </ol>

      <p className="mt-5 text-[12.5px] text-slate-500 leading-relaxed">{prov.note}</p>
    </div>
  );
}
