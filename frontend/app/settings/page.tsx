"use client";

import { FormEvent, useEffect, useState } from "react";
import { Button, Field, Notice, Panel, inputClass } from "@/components/ui";
import { useWorkspace } from "@/components/workspace";
import { SystemStatus, api } from "@/lib/api";

export default function SettingsPage() {
  const { user, login, register, logout, projects, openTicker } = useWorkspace();
  const [system, setSystem] = useState<SystemStatus | null>(null);
  const [form, setForm] = useState({ email: "demo@valora.ai", password: "ValoraDemo#1", name: "" });
  const [error, setError] = useState<string | null>(null);
  const [mode, setMode] = useState<"login" | "register">("login");

  useEffect(() => {
    api.system().then(setSystem).catch((err) => setError(err.message));
  }, []);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    try {
      if (mode === "login") await login(form.email, form.password);
      else await register(form.email, form.password, form.name || form.email);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed");
    }
  }

  return (
    <div className="grid grid-cols-2 gap-3">
      <Panel title="Account">
        {user ? (
          <div className="space-y-3 text-[13px]">
            <p>{user.name}<br /><span className="text-mist">{user.email}</span></p>
            <Button onClick={logout}>Sign out</Button>
            <div>
              <div className="mb-2 text-[11px] uppercase tracking-[0.14em] text-mist">Saved studies</div>
              {projects.length === 0 && <p className="text-[12px] text-mist">No saved studies yet. Open a company and use Save study.</p>}
              <ul className="space-y-1">
                {projects.map((project) => (
                  <li key={project.id}>
                    <button className="text-gold hover:underline" onClick={() => openTicker(project.ticker)}>{project.name}</button>
                    <span className="ml-2 font-mono text-[11px] text-mist">{project.ticker}</span>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        ) : (
          <form className="space-y-3" onSubmit={submit}>
            <p className="text-[12px] leading-5 text-mist">A local demo account is created on first launch: demo@valora.ai / ValoraDemo#1. Change it if this machine is shared.</p>
            {mode === "register" && <Field label="Name"><input className={inputClass} value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} /></Field>}
            <Field label="Email"><input className={inputClass} value={form.email} onChange={(event) => setForm({ ...form, email: event.target.value })} /></Field>
            <Field label="Password"><input type="password" className={inputClass} value={form.password} onChange={(event) => setForm({ ...form, password: event.target.value })} /></Field>
            {error && <Notice tone="bad">{error}</Notice>}
            <div className="flex gap-2">
              <Button kind="gold" type="submit">{mode === "login" ? "Sign in" : "Create account"}</Button>
              <Button onClick={() => setMode(mode === "login" ? "register" : "login")}>{mode === "login" ? "Need an account" : "Have an account"}</Button>
            </div>
          </form>
        )}
      </Panel>
      <Panel title="Connections">
        {!system && <p className="text-[12px] text-mist">Reading system status…</p>}
        {system && (
          <dl className="space-y-2 text-[13px]">
            <Row label="Database" value={system.database} />
            <Row label="Provider setting" value={system.data_provider_setting} />
            <Row label="FMP key" value={system.credentials.fmp ? "Configured" : "Not set — Yahoo Finance is the working source"} />
            <Row label="Alpha Vantage key" value={system.credentials.alphavantage ? "Configured" : "Not set"} />
            <Row label="OpenAI key" value={system.credentials.openai ? "Configured" : "Not set — research stays deterministic"} />
            <Row label="SEC user agent" value={system.credentials.sec_user_agent ? "Set" : "Empty"} />
            <Row label="Statement basis" value={system.statement_basis} />
            <Row label="Standalone" value={system.standalone_statements ? "Available" : system.standalone_reason} />
          </dl>
        )}
        <p className="mt-3 text-[12px] leading-5 text-mist">{system?.disclaimer}</p>
      </Panel>
      <Panel title="What is never invented" className="col-span-2">
        <ul className="grid grid-cols-2 gap-2 text-[12px] leading-5 text-mist">
          <li>Missing statement lines stay blank. They are not filled with an industry average.</li>
          <li>Equity risk premium and terminal growth are labeled assumptions, not market prints.</li>
          <li>The balance sheet is not forced to balance. A difference stays visible.</li>
          <li>Standalone Indian statutory statements are marked unavailable.</li>
          <li>Segment forecasts run only when a provider returns segment revenue.</li>
          <li>Language-model prose cannot add a number that is not in the fact pack without being marked unsupported.</li>
        </ul>
      </Panel>
    </div>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return <div className="grid grid-cols-[160px_1fr] gap-2 border-b border-line/70 py-1"><dt className="text-mist">{label}</dt><dd>{value}</dd></div>;
}
