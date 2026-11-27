import { X } from "lucide-react";

interface HelpPanelProps {
  onClose: () => void;
}

export function HelpPanel({ onClose }: HelpPanelProps) {
  return (
    <div
      className="fixed inset-0 z-50 bg-black/70 flex items-start sm:items-center justify-center p-4 overflow-y-auto"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-label="Help"
    >
      <div
        className="w-full max-w-lg border border-[#333] bg-[#0b0b0b] shadow-[0_24px_60px_rgba(0,0,0,.7)] animate-in"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between px-5 py-4 border-b border-[#252525]">
          <h2 className="text-[15px] font-semibold text-white">Help — how this app works</h2>
          <button
            onClick={onClose}
            aria-label="Close help"
            className="w-7 h-7 grid place-items-center text-[#999] hover:text-white hover:bg-[#1a1a1a] transition"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
        <div className="px-5 py-4 space-y-4 text-[13px] leading-relaxed text-[#bdbdbd]">
          <p>
            <strong className="text-white">What it does.</strong> The registry tracks
            non-human identities — certificates, service accounts, API keys, AI
            agents, and MCP servers — and finds the ones nobody owns (orphans).
            Every orphan gets a suggested owner with the evidence behind it.
          </p>
          <p>
            <strong className="text-white">Approve and Reject.</strong> In the orphan
            queue, type your name next to a suggestion, then Approve to assign
            that owner for real, or Reject to record that the suggestion was
            wrong. Your name is required — a human must make the call, and the
            decision is written to the audit log.
          </p>
          <p>
            <strong className="text-white">Import.</strong> Enter a domain in the
            import panel to pull its real certificates from public Certificate
            Transparency logs. Imported certs arrive as orphans: the logs prove
            a certificate exists, never who owns it.
          </p>
          <p>
            <strong className="text-white">Provenance.</strong> Open "provenance" on
            any certificate to see the proof chain: what is known about who
            created it, which lookup is still owed, and who is accountable.
          </p>
          <p>
            <strong className="text-white">Start over.</strong> Use the avatar menu
            (top right) → "Reset demo data" to rebuild the seeded registry.
          </p>
        </div>
        <div className="px-5 py-3.5 border-t border-[#252525] flex justify-end">
          <button
            onClick={onClose}
            className="h-8 px-4 bg-white text-black text-[12px] font-medium hover:bg-[#dcdcdc] transition"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
}
