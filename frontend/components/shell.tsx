"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { FormEvent, useEffect, useState } from "react";
import clsx from "clsx";
import {
  BarChart3,
  Calculator,
  FileSpreadsheet,
  GitCompare,
  LayoutDashboard,
  LineChart,
  MessagesSquare,
  PieChart,
  Search,
  Settings,
  SlidersHorizontal,
  Table2,
} from "lucide-react";
import { CompanyHit, api } from "@/lib/api";
import { pct, sharePrice } from "@/lib/format";
import { WorkspaceProvider, useWorkspace } from "./workspace";
import { Badge, Button } from "./ui";

const NAV = [
  { href: "/", label: "Overview", icon: LayoutDashboard },
  { href: "/research", label: "Company Research", icon: Search },
  { href: "/statements", label: "Financial Statements", icon: Table2 },
  { href: "/ratios", label: "Financial Ratios", icon: PieChart },
  { href: "/model", label: "Financial Modelling", icon: Calculator },
  { href: "/dcf", label: "DCF Valuation", icon: LineChart },
  { href: "/comps", label: "Comparable Analysis", icon: GitCompare },
  { href: "/scenarios", label: "Scenario Analysis", icon: BarChart3 },
  { href: "/sensitivity", label: "Sensitivity Analysis", icon: SlidersHorizontal },
  { href: "/analyst", label: "AI Research Analyst", icon: MessagesSquare },
  { href: "/reports", label: "Reports & Exports", icon: FileSpreadsheet },
  { href: "/settings", label: "Settings", icon: Settings },
];

export function Shell({ children }: { children: React.ReactNode }) {
  return (
    <WorkspaceProvider>
      <div className="flex h-screen min-w-[1100px]">
        <aside className="flex w-56 shrink-0 flex-col border-r border-line bg-[#0b1220]">
          <div className="border-b border-line px-4 py-4">
            <div className="text-[11px] tracking-[0.28em] text-gold">VALORA</div>
            <div className="mt-1 text-[13px] text-paper">Financial intelligence</div>
          </div>
          <nav className="flex-1 overflow-auto py-2">
            <Nav />
          </nav>
          <div className="border-t border-line px-3 py-3 text-[10px] leading-4 text-mist">Not investment advice. Figures stay blank when a provider does not return them.</div>
        </aside>
        <div className="flex min-w-0 flex-1 flex-col">
          <Topbar />
          <main className="flex-1 overflow-auto px-4 py-4">{children}</main>
        </div>
      </div>
    </WorkspaceProvider>
  );
}

function Nav() {
  const path = usePathname();
  return (
    <ul>
      {NAV.map((item) => {
        const active = item.href === "/" ? path === "/" : path.startsWith(item.href);
        const Icon = item.icon;
        return (
          <li key={item.href}>
            <Link href={item.href} className={clsx("flex items-center gap-2 border-l-2 px-3 py-1.5 text-[13px]", active ? "border-gold bg-white/5 text-paper" : "border-transparent text-mist hover:text-paper")}>
              <Icon size={14} strokeWidth={1.5} />
              {item.label}
            </Link>
          </li>
        );
      })}
    </ul>
  );
}

function Topbar() {
  const { analysis, loading, openTicker, refresh, period, setPeriod, currency, setCurrency, saveStudy, user } = useWorkspace();
  const [query, setQuery] = useState("");
  const [hits, setHits] = useState<CompanyHit[]>([]);
  const [searchState, setSearchState] = useState<"idle" | "loading" | "empty" | "error">("idle");
  const [saveError, setSaveError] = useState<string | null>(null);
  const profile = analysis?.profile;

  useEffect(() => {
    const text = query.trim();
    if (text.length < 2) {
      setHits([]);
      setSearchState("idle");
      return;
    }
    setSearchState("loading");
    let active = true;
    const handle = setTimeout(() => {
      api.search(text)
        .then((result) => {
          if (!active) return;
          setHits(result.results);
          setSearchState(result.results.length ? "idle" : "empty");
        })
        .catch(() => {
          if (!active) return;
          setHits([]);
          setSearchState("error");
        });
    }, 250);
    return () => {
      active = false;
      clearTimeout(handle);
    };
  }, [query]);

  async function onSave(event: FormEvent) {
    event.preventDefault();
    setSaveError(null);
    try {
      await saveStudy();
    } catch (err) {
      setSaveError(err instanceof Error ? err.message : "Save failed");
    }
  }

  const upside = analysis?.dcf?.upside;
  return (
    <header className="relative z-40 flex h-14 items-center gap-3 border-b border-line bg-[#0b1220] px-4">
      <form className="relative w-72" onSubmit={(event) => { event.preventDefault(); if (hits[0]) { openTicker(hits[0].ticker); setQuery(""); setHits([]); } }}>
        <Search size={14} className="absolute left-2 top-2.5 text-mist" />
        <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search company or ticker" className="w-full border border-line bg-ink py-1.5 pl-7 pr-2 text-[13px] outline-none focus:border-gold" />
        {(hits.length > 0 || searchState === "loading" || searchState === "empty" || searchState === "error") && (
          <ul className="absolute left-0 right-0 top-full z-40 mt-1 max-h-72 overflow-auto border border-line bg-panel shadow-lg">
            {searchState === "loading" && hits.length === 0 && <li className="px-2 py-2 text-[12px] text-mist">Searching…</li>}
            {searchState === "empty" && <li className="px-2 py-2 text-[12px] text-mist">No listed companies matched.</li>}
            {searchState === "error" && <li className="px-2 py-2 text-[12px] text-down">Search did not complete. Try again.</li>}
            {hits.map((hit) => (
              <li key={`${hit.ticker}-${hit.exchange || ""}`}>
                <button type="button" className="block w-full px-2 py-1.5 text-left hover:bg-white/5" onClick={() => { openTicker(hit.ticker); setQuery(""); setHits([]); setSearchState("idle"); }}>
                  <span className="font-mono text-[12px] text-gold">{hit.ticker}</span>
                  <span className="ml-2 text-[12px] text-mist">{hit.name}</span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </form>
      {profile && (
        <div className="min-w-0 flex-1">
          <div className="truncate text-[13px]">
            <span className="font-medium">{profile.name}</span>
            <span className="ml-2 font-mono text-gold">{analysis?.ticker}</span>
            {analysis?.demonstration && <span className="ml-2"><Badge tone="warn">Demonstration</Badge></span>}
            {analysis?.company_type === "bank" && <span className="ml-2"><Badge tone="gold">Bank</Badge></span>}
          </div>
          <div className="truncate text-[11px] text-mist">
            {profile.exchange || "Exchange unavailable"} · {analysis?.currency} · {analysis?.basis} · {sharePrice(profile.share_price)} {upside !== null && upside !== undefined ? `· model ${pct(upside)} vs price` : ""}
            {loading ? " · updating" : ""}
          </div>
        </div>
      )}
      <select value={period} onChange={(event) => setPeriod(event.target.value as "annual" | "quarterly")} className="border border-line bg-ink px-2 py-1 text-[12px]">
        <option value="annual">Annual</option>
        <option value="quarterly">Quarterly</option>
      </select>
      <select value={currency} onChange={(event) => setCurrency(event.target.value)} className="border border-line bg-ink px-2 py-1 text-[12px]">
        <option value="native">Reporting currency</option>
        <option value="USD">Translate to USD</option>
        <option value="INR">Translate to INR</option>
      </select>
      <Button onClick={refresh}>Refresh</Button>
      <form onSubmit={onSave}>
        <Button kind="gold" type="submit">Save study</Button>
      </form>
      {!user && <Link href="/settings" className="text-[12px] text-mist hover:text-paper">Sign in</Link>}
      {saveError && <span className="max-w-[180px] truncate text-[11px] text-down">{saveError}</span>}
    </header>
  );
}
