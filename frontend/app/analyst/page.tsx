"use client";

import { FormEvent, useState } from "react";
import { Gate } from "@/components/gate";
import { Badge, Button, Panel } from "@/components/ui";
import { useWorkspace } from "@/components/workspace";
import { Research, api } from "@/lib/api";

const PROMPTS = [
  "Is this company financially healthy?",
  "What are its biggest financial risks?",
  "Why has its EBITDA margin changed?",
  "Is its valuation expensive compared with the model?",
  "What is driving revenue growth?",
  "What are the major red flags?",
  "What is the investment thesis?",
  "What assumptions have the greatest impact on valuation?",
];

export default function AnalystPage() {
  return <Gate><Analyst /></Gate>;
}

function Analyst() {
  const { ticker, assumptions } = useWorkspace();
  const [question, setQuestion] = useState(PROMPTS[0]);
  const [result, setResult] = useState<Research | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function ask(event?: FormEvent, prompt = question) {
    event?.preventDefault();
    if (!ticker) return;
    setLoading(true);
    setError(null);
    try {
      setResult(await api.ask(ticker, prompt, assumptions));
    } catch (err) {
      setError(err instanceof Error ? err.message : "The analyst could not answer.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-3">
      <Panel title="Question">
        <div className="mb-3 flex flex-wrap gap-2">
          {PROMPTS.map((prompt) => <button key={prompt} className="border border-line px-2 py-1 text-left text-[12px] text-mist hover:border-gold hover:text-paper" onClick={() => { setQuestion(prompt); ask(undefined, prompt); }}>{prompt}</button>)}
        </div>
        <form className="flex gap-2" onSubmit={ask}>
          <input className="flex-1 border border-line bg-ink px-2 py-1.5 text-[13px]" value={question} onChange={(event) => setQuestion(event.target.value)} />
          <Button kind="gold" type="submit" disabled={loading}>{loading ? "Reading the file…" : "Ask"}</Button>
        </form>
        {error && <p className="mt-2 text-[12px] text-down">{error}</p>}
      </Panel>
      {result && (
        <>
          {result.narrative_error && <p className="text-[12px] text-gold">{result.narrative_error}</p>}
          <Panel title="Answer grounded in this file">
            <Claims claims={result.answer} />
          </Panel>
          {result.sections.map((section) => (
            <Panel key={section.id} title={section.title}><Claims claims={section.claims} /></Panel>
          ))}
          {result.narrative_sections && (
            <Panel title={`Language-model note · ${result.model || "model"} · interpretations are not facts`}>
              {result.narrative_sections.map((section) => (
                <div key={section.title} className="mb-3">
                  <h3 className="mb-1 text-[12px] uppercase tracking-[0.12em] text-mist">{section.title}</h3>
                  <Claims claims={section.claims} />
                </div>
              ))}
            </Panel>
          )}
        </>
      )}
    </div>
  );
}

function Claims({ claims }: { claims: Array<{ text: string; kind: string; sources?: string[] }> }) {
  return (
    <ul className="space-y-2">
      {claims.map((claim, index) => (
        <li key={index} className="text-[13px] leading-5">
          <Badge tone={claim.kind === "verified_fact" || claim.kind === "derived" ? "neutral" : claim.kind === "interpretation" ? "gold" : "down"}>{claim.kind.replaceAll("_", " ")}</Badge>
          <span className="ml-2">{claim.text}</span>
          {claim.sources && claim.sources.length > 0 && <div className="mt-1 text-[11px] text-mist">{claim.sources.join(" · ")}</div>}
        </li>
      ))}
    </ul>
  );
}
