import { useEffect, useRef, useState } from "react";
import { ChevronRight, CircleHelp, ExternalLink, RotateCcw, ShieldCheck } from "lucide-react";
import type { View } from "@/types";
import { fetchHealth } from "@/lib/api";

interface HeaderProps {
  view: View;
  onProduct: () => void;
  onOverview: () => void;
  onHelp: () => void;
  onResetDemo: () => Promise<void>;
  trail: string[];
}

export function Header({ view, onProduct, onOverview, onHelp, onResetDemo, trail }: HeaderProps) {
  const [menuOpen, setMenuOpen] = useState(false);
  const [version, setVersion] = useState<string | null>(null);
  const [resetting, setResetting] = useState(false);
  const [resetNote, setResetNote] = useState<string | null>(null);
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let live = true;
    fetchHealth()
      .then((h) => {
        if (live) setVersion(h.version);
      })
      .catch(() => {
        if (live) setVersion(null);
      });
    return () => {
      live = false;
    };
  }, []);

  useEffect(() => {
    if (!menuOpen) return;
    function onDocClick(e: MouseEvent) {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setMenuOpen(false);
      }
    }
    document.addEventListener("mousedown", onDocClick);
    return () => document.removeEventListener("mousedown", onDocClick);
  }, [menuOpen]);

  async function handleReset() {
    setResetting(true);
    setResetNote(null);
    try {
      await onResetDemo();
      setResetNote("Demo data reset to the seeded registry.");
    } catch (e) {
      setResetNote(e instanceof Error ? `Reset failed: ${e.message}` : "Reset failed.");
    } finally {
      setResetting(false);
    }
  }

  const tabClasses = (active: boolean) =>
    `px-3 py-2 rounded-md transition ${active ? "bg-[#191919] text-white" : "hover:bg-[#121212] hover:text-white"}`;

  return (
    <header className="h-[72px] border-b border-[#252525] bg-[#050505] relative z-30">
      <div className="max-w-[1420px] mx-auto h-full px-5 lg:px-8 flex items-center gap-7">
        <button onClick={onProduct} className="flex items-center gap-2.5 shrink-0 group">
          <div className="w-7 h-7 rounded-[7px] bg-white grid place-items-center group-hover:bg-neutral-200 transition">
            <ShieldCheck className="w-4 h-4 text-black" strokeWidth={2.7} />
          </div>
          <span className="text-[14px] font-semibold tracking-[-.02em] text-white">NHI Registry</span>
        </button>

        <nav className="hidden md:flex items-center gap-1 text-[12px] text-[#929292]">
          <button onClick={onProduct} className={tabClasses(view.name === "home")}>
            Product
          </button>
          <button onClick={onOverview} className={tabClasses(view.name === "overview")}>
            Overview
          </button>
          {trail.map((item) => (
            <span key={item} className="flex items-center gap-1 text-[#707070]">
              <ChevronRight className="w-3.5 h-3.5" />
              <span className="text-[#bdbdbd] max-w-[190px] truncate">{item}</span>
            </span>
          ))}
        </nav>

        <div className="ml-auto flex items-center gap-4 text-[12px]">
          <a
            href="/docs"
            target="_blank"
            rel="noreferrer"
            className="hidden sm:flex items-center gap-1.5 text-[#8b8b8b] hover:text-white transition"
          >
            Docs <ExternalLink className="w-3 h-3" />
          </a>
          <button onClick={onHelp} className="hidden sm:flex items-center gap-1.5 text-[#8b8b8b] hover:text-white transition">
            <CircleHelp className="w-3.5 h-3.5" /> Help
          </button>
          <span className="hidden lg:flex items-center gap-2 text-[#777]">
            <span className="w-1.5 h-1.5 rounded-full bg-[#cfcfcf] animate-pulse-soft" /> Live
          </span>
          <div className="relative" ref={menuRef}>
            <button
              onClick={() => setMenuOpen((o) => !o)}
              aria-haspopup="menu"
              aria-expanded={menuOpen}
              className="w-7 h-7 rounded-full bg-[#ededed] text-black grid place-items-center text-[10px] font-bold hover:bg-white transition"
            >
              AR
            </button>
            {menuOpen && (
              <div className="absolute right-0 top-[calc(100%+10px)] w-60 border border-[#333] bg-[#0d0d0d] shadow-[0_16px_40px_rgba(0,0,0,.6)] p-2 animate-in" role="menu">
                <div className="px-2.5 py-2 border-b border-[#232323]">
                  <div className="text-[12px] text-white font-medium">NHI Registry</div>
                  <div className="text-[11px] text-[#777] mt-0.5">
                    {version ? `App version ${version}` : "Version unavailable"}
                  </div>
                </div>
                <button
                  onClick={handleReset}
                  disabled={resetting}
                  className="mt-1.5 w-full flex items-center gap-2 px-2.5 py-2 text-left text-[12px] text-[#d6d6d6] hover:bg-[#1a1a1a] hover:text-white transition disabled:opacity-50"
                  role="menuitem"
                >
                  <RotateCcw className="w-3.5 h-3.5" />
                  {resetting ? "Resetting…" : "Reset demo data"}
                </button>
                <p className="px-2.5 py-1.5 text-[11px] leading-snug text-[#666]">
                  Rebuilds the seeded registry (60 identities, 24 orphans). Approvals and imports are discarded.
                </p>
                {resetNote && (
                  <p className="px-2.5 py-1.5 text-[11px] leading-snug text-[#b8d5bb]">{resetNote}</p>
                )}
              </div>
            )}
          </div>
        </div>
      </div>
    </header>
  );
}
