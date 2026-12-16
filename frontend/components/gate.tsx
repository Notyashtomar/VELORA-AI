"use client";

import { ReactNode } from "react";
import { useWorkspace } from "./workspace";
import { EmptyState, Notice } from "./ui";

export function Gate({ children }: { children: ReactNode }) {
  const { analysis, loading, error, openTicker } = useWorkspace();
  if (!analysis && loading) return <Notice tone="info">Retrieving market data and statements. This can take a few seconds. Nothing is filled in while the request is in flight.</Notice>;
  if (!analysis && error) return <div className="space-y-3"><Notice tone="bad">{error}</Notice><EmptyState onDemo={() => openTicker("DEMO")} onPick={openTicker} /></div>;
  if (!analysis) return <EmptyState onDemo={() => openTicker("DEMO")} onPick={openTicker} />;
  return (
    <div className="space-y-3">
      {analysis.demonstration && <Notice>Demonstration dataset. Northwind Industrial is fictional. Do not treat these figures as a filing or a market price from an exchange.</Notice>}
      {analysis.company_type === "bank" && <Notice>This company is classified as a bank. Industrial margins, turnover and unlevered FCFF are shown only as a mechanical calculation and are not the standard bank valuation framework.</Notice>}
      {analysis.fx && <Notice tone="info">{analysis.fx.note} Source: {analysis.fx.source}. Retrieved {analysis.fx.retrieved_at}.</Notice>}
      {error && <Notice tone="bad">{error}</Notice>}
      {children}
    </div>
  );
}
