import { useState } from "react";
import { Check, Command, Play, SlidersHorizontal, Sparkles } from "lucide-react";
import type { View } from "@/types";
import { Header } from "@/components/Header";
import { StatsCards } from "@/components/StatsCards";
import { ImportPanel } from "@/components/ImportPanel";
import { OrphanQueue } from "@/components/OrphanQueue";
import { OwnersList } from "@/components/OwnersList";
import { ReviewPage } from "@/components/ReviewPage";
import { ProvenancePage } from "@/components/ProvenancePage";
import { Overview } from "@/components/Overview";
import { RegistryExplorer } from "@/components/RegistryExplorer";
import { HelpPanel } from "@/components/HelpPanel";
import { resetDemoData } from "@/lib/api";
import { STAT_CARD_KEYS, useCardVisibility } from "@/lib/useCardVisibility";

function App() {
  const [view, setView] = useState<View>({ name: "home" });
  // Breadcrumb label for the current sub-view, supplied by the list
  // component that navigated here (names come from the live API).
  const [trailLabel, setTrailLabel] = useState("");
  // Bumped whenever data changes (import, approve, reject, reset) so
  // the home sections refetch from the API.
  const [refreshKey, setRefreshKey] = useState(0);
  const refresh = () => setRefreshKey((k) => k + 1);

  const [helpOpen, setHelpOpen] = useState(false);
  const [configureOpen, setConfigureOpen] = useState(false);
  const { hidden, toggle } = useCardVisibility();

  function navigate(next: View, label = "") {
    setView(next);
    setTrailLabel(label);
  }

  async function handleResetDemo() {
    await resetDemoData();
    refresh();
    setView({ name: "home" });
    setTrailLabel("");
  }

  function goToQueue() {
    setView({ name: "home" });
    setTrailLabel("");
    // Wait for the home view to render before scrolling to the queue.
    requestAnimationFrame(() => {
      setTimeout(() => {
        document.getElementById("orphan-queue")?.scrollIntoView({ behavior: "smooth" });
      }, 50);
    });
  }

  const trail = view.name === "review"
    ? [trailLabel || "Review"]
    : view.name === "provenance"
      ? [trailLabel || "Provenance"]
      : view.name === "explorer"
        ? ["Explore registry"]
        : [];

  return (
    <div className="min-h-screen bg-[#050505]">
      <Header
        view={view}
        onProduct={() => navigate({ name: "home" })}
        onOverview={() => navigate({ name: "overview" })}
        onHelp={() => setHelpOpen(true)}
        onResetDemo={handleResetDemo}
        trail={trail}
      />
      {helpOpen && <HelpPanel onClose={() => setHelpOpen(false)} />}
      <main className="max-w-[1420px] mx-auto px-5 lg:px-8 py-8 lg:py-12">
        {view.name === "home" ? (
          <div className="space-y-8">
            <section className="screenshot-grid border border-[#292929] bg-[#090909] min-h-[330px] relative overflow-hidden flex items-end">
              <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_65%_72%,rgba(255,255,255,.10),transparent_26%),radial-gradient(ellipse_at_65%_84%,rgba(255,255,255,.045),transparent_44%)]" />
              <div className="absolute right-[17%] bottom-[-20%] w-[360px] h-[270px] rounded-[50%] border border-[#353535] shadow-[0_-20px_120px_rgba(255,255,255,.05)]" />
              <div className="absolute right-[20%] bottom-[-6%] w-[280px] h-[170px] rounded-[50%] border border-[#444]" />
              <div className="relative p-7 sm:p-10 lg:p-14 max-w-2xl animate-in">
                <div className="inline-flex items-center gap-2 text-[10px] uppercase tracking-[.16em] text-[#999] mb-5"><Sparkles className="w-3 h-3" /> Identity control plane</div>
                <h1 className="text-4xl sm:text-5xl lg:text-6xl font-medium leading-[.98] tracking-[-.065em] text-white">Make every identity<br /><span className="text-[#777]">accountable.</span></h1>
                <p className="mt-5 text-[13px] sm:text-[14px] leading-relaxed text-[#969696] max-w-md">A quiet command center for the certificates, service accounts, and tokens your systems depend on.</p>
                <div className="mt-7 flex flex-wrap gap-2.5">
                  <button onClick={goToQueue} className="inline-flex items-center gap-2 h-9 px-4 bg-white text-black text-[12px] font-medium hover:bg-[#dcdcdc] transition"><Play className="w-3.5 h-3.5 fill-current" /> Review queue</button>
                  <button onClick={() => navigate({ name: "explorer" })} className="inline-flex items-center gap-2 h-9 px-4 border border-[#4a4a4a] text-white text-[12px] hover:bg-white/10 transition"><Command className="w-3.5 h-3.5" /> Explore registry</button>
                </div>
              </div>
              <div className="absolute right-5 top-5 text-[10px] uppercase tracking-[.14em] text-[#656565]">Session 07 / Live</div>
            </section>

            <section id="registry-overview" className="relative flex items-end justify-between gap-4">
              <div><div className="text-[10px] uppercase tracking-[.16em] text-[#777]">Registry overview</div><h2 className="mt-2 text-xl font-medium tracking-[-.04em] text-white">Governance at a glance</h2></div>
              <button
                onClick={() => setConfigureOpen((o) => !o)}
                aria-expanded={configureOpen}
                className="hidden sm:inline-flex items-center gap-2 text-[12px] text-[#888] hover:text-white transition"
              >
                <SlidersHorizontal className="w-3.5 h-3.5" /> Configure view
              </button>
              {configureOpen && (
                <div className="absolute right-0 top-[calc(100%+10px)] z-20 w-64 border border-[#333] bg-[#0d0d0d] shadow-[0_16px_40px_rgba(0,0,0,.6)] p-3 animate-in">
                  <div className="text-[11px] uppercase tracking-[.13em] text-[#777] px-1 pb-2">Show stat cards</div>
                  <div className="space-y-0.5">
                    {STAT_CARD_KEYS.map(({ key, label }) => {
                      const visible = !hidden.has(key);
                      return (
                        <button
                          key={key}
                          onClick={() => toggle(key)}
                          aria-pressed={visible}
                          className="w-full flex items-center gap-2.5 px-2 py-1.5 text-left text-[12.5px] text-[#d6d6d6] hover:bg-[#1a1a1a] transition"
                        >
                          <span className={`w-4 h-4 grid place-items-center border ${visible ? "bg-white border-white text-black" : "border-[#4a4a4a] text-transparent"}`}>
                            <Check className="w-3 h-3" strokeWidth={3} />
                          </span>
                          {label}
                        </button>
                      );
                    })}
                  </div>
                  <button
                    onClick={() => setConfigureOpen(false)}
                    className="mt-2.5 w-full h-8 bg-white text-black text-[12px] font-medium hover:bg-[#dcdcdc] transition"
                  >
                    Done
                  </button>
                </div>
              )}
            </section>
            <StatsCards refreshKey={refreshKey} hidden={hidden} />
            <ImportPanel onImported={refresh} />
            <OrphanQueue refreshKey={refreshKey} onChanged={refresh} onProvenance={navigate} />
            <OwnersList onReview={navigate} refreshKey={refreshKey} />
          </div>
        ) : view.name === "overview" ? (
          <Overview refreshKey={refreshKey} hiddenCards={hidden} onReview={navigate} />
        ) : view.name === "explorer" ? (
          <RegistryExplorer refreshKey={refreshKey} onProvenance={navigate} />
        ) : view.name === "review" ? (
          <ReviewPage ownerId={view.ownerId} onBack={() => setView({ name: "home" })} onProvenance={navigate} />
        ) : (
          <ProvenancePage identityId={view.identityId} onBack={() => setView({ name: "home" })} />
        )}
      </main>
      <footer className="max-w-[1420px] mx-auto px-5 lg:px-8 py-8 border-t border-[#171717] text-[10px] uppercase tracking-[.13em] text-[#555] flex justify-between"><span>NHI Registry / Non-human identity governance</span><span>Reference date 2026-11-22</span></footer>
    </div>
  );
}

export default App;
