"use client";

import clsx from "clsx";
import { ReactNode } from "react";

export function Panel({ title, action, children, className }: { title?: string; action?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={clsx("border border-line bg-panel", className)}>
      {title && (
        <header className="flex items-center justify-between gap-3 border-b border-line px-3 py-2">
          <h2 className="text-[11px] font-semibold uppercase tracking-[0.16em] text-mist">{title}</h2>
          {action}
        </header>
      )}
      <div className="p-3">{children}</div>
    </section>
  );
}

export function Stat({ label, value, hint, tone }: { label: string; value: string; hint?: string; tone?: "up" | "down" | "flat" }) {
  return (
    <div className="border border-line bg-panel px-3 py-2.5">
      <div className="text-[10px] uppercase tracking-[0.14em] text-mist">{label}</div>
      <div className={clsx("mt-1 font-mono text-[18px] leading-none tabular-nums", tone === "up" && "text-up", tone === "down" && "text-down", !tone && "text-paper")}>{value}</div>
      {hint && <div className="mt-1 text-[11px] text-mist">{hint}</div>}
    </div>
  );
}

export function Badge({ children, tone = "neutral" }: { children: ReactNode; tone?: "neutral" | "gold" | "up" | "down" | "warn" }) {
  const tones = {
    neutral: "border-line text-mist",
    gold: "border-gold/50 text-gold",
    up: "border-up/40 text-up",
    down: "border-down/40 text-down",
    warn: "border-gold/40 text-gold",
  };
  return <span className={clsx("inline-flex items-center border px-1.5 py-0.5 text-[10px] uppercase tracking-[0.12em]", tones[tone])}>{children}</span>;
}

export function Button({ children, onClick, kind = "ghost", type = "button", disabled }: { children: ReactNode; onClick?: () => void; kind?: "ghost" | "gold" | "solid"; type?: "button" | "submit"; disabled?: boolean }) {
  return (
    <button
      type={type}
      disabled={disabled}
      onClick={onClick}
      className={clsx(
        "border px-2.5 py-1 text-[12px] tracking-wide disabled:opacity-40",
        kind === "gold" && "border-gold bg-gold/10 text-gold hover:bg-gold/20",
        kind === "solid" && "border-paper/20 bg-paper text-ink hover:bg-white",
        kind === "ghost" && "border-line text-paper hover:border-mist",
      )}
    >
      {children}
    </button>
  );
}

export function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="block">
      <span className="mb-1 block text-[10px] uppercase tracking-[0.14em] text-mist">{label}</span>
      {children}
    </label>
  );
}

export const inputClass = "w-full border border-line bg-ink px-2 py-1.5 text-[13px] text-paper outline-none focus:border-gold";

export function Notice({ children, tone = "warn" }: { children: ReactNode; tone?: "warn" | "bad" | "info" }) {
  return <div className={clsx("border px-3 py-2 text-[12px] leading-5", tone === "bad" ? "border-down/50 text-down" : tone === "info" ? "border-line text-mist" : "border-gold/40 text-gold")}>{children}</div>;
}

export function EmptyState({ onDemo, onPick }: { onDemo: () => void; onPick: (ticker: string) => void }) {
  const names = [
    ["RELIANCE.NS", "Reliance"],
    ["TCS.NS", "TCS"],
    ["INFY.NS", "Infosys"],
    ["HDFCBANK.NS", "HDFC Bank"],
    ["AAPL", "Apple"],
    ["MSFT", "Microsoft"],
    ["NVDA", "NVIDIA"],
    ["AMZN", "Amazon"],
  ];
  return (
    <div className="mx-auto max-w-3xl py-10">
      <div className="text-[11px] uppercase tracking-[0.18em] text-gold">Company research</div>
      <h1 className="mt-2 text-2xl font-medium tracking-tight">Open a listed company</h1>
      <p className="mt-2 max-w-xl text-[13px] leading-6 text-mist">Search by name or ticker. Figures appear only when a provider returns them. The demonstration company is labeled and is not a filing.</p>
      <div className="mt-5 grid grid-cols-2 gap-2 sm:grid-cols-4">
        {names.map(([ticker, name]) => (
          <button key={ticker} onClick={() => onPick(ticker)} className="border border-line bg-panel px-3 py-3 text-left hover:border-gold">
            <div className="font-mono text-[12px] text-gold">{ticker}</div>
            <div className="mt-1 text-[13px]">{name}</div>
          </button>
        ))}
      </div>
      <div className="mt-4">
        <Button kind="gold" onClick={onDemo}>Open labeled demonstration company</Button>
      </div>
    </div>
  );
}
