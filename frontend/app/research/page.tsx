"use client";

import { Gate } from "@/components/gate";
import { PriceChart } from "@/components/charts";
import { Badge, Panel, Stat } from "@/components/ui";
import { useWorkspace } from "@/components/workspace";
import { money, moneyUnit, sharePrice } from "@/lib/format";

export default function ResearchPage() {
  return <Gate><Research /></Gate>;
}

function Research() {
  const { analysis } = useWorkspace();
  if (!analysis) return null;
  const profile = analysis.profile;
  const currency = analysis.currency;
  const anchor = Math.max(Math.abs(profile.market_cap || 0), 0);
  const unit = moneyUnit(currency, anchor || profile.market_cap);
  const fields = [
    ["Industry", profile.industry],
    ["Sector", profile.sector],
    ["Exchange", profile.exchange],
    ["Country", profile.country],
    ["Financial year end", profile.fiscal_year_end || "Unavailable"],
    ["Currency", currency],
    ["Shares outstanding", profile.shares_outstanding ? Number(profile.shares_outstanding).toLocaleString("en-US") : "Unavailable"],
    ["Beta", profile.beta ?? "Unavailable"],
  ];
  return (
    <div className="space-y-3">
      <div className="grid grid-cols-4 gap-2">
        <Stat label="Market cap" value={money(profile.market_cap, currency, 1, anchor || profile.market_cap)} hint={unit} />
        <Stat label="Share price" value={sharePrice(profile.share_price)} hint={profile.provenance?.share_price?.source || profile.source} />
        <Stat label="Enterprise value" value={money(profile.enterprise_value, currency, 1, anchor || profile.enterprise_value)} hint={profile.enterprise_value == null ? "Unavailable from provider" : "Vendor"} />
        <Stat label="Data quality" value={`${analysis.quality?.grade || "—"} ${analysis.quality?.score ?? ""}`} hint={analysis.quality?.retrieved_at || analysis.statements.retrieved_at} />
      </div>
      <div className="grid grid-cols-[280px_1fr] gap-3">
        <Panel title="Company">
          <dl className="space-y-2 text-[13px]">
            {fields.map(([label, value]) => (
              <div key={label} className="flex justify-between gap-3 border-b border-line/70 py-1">
                <dt className="text-mist">{label}</dt>
                <dd className="text-right">{value || "Unavailable"}</dd>
              </div>
            ))}
          </dl>
          <div className="mt-3 flex gap-2">
            <Badge>Consolidated</Badge>
            <Badge tone="down">Standalone unavailable</Badge>
          </div>
          <p className="mt-3 text-[12px] leading-5 text-mist">{analysis.standalone?.reason}</p>
        </Panel>
        <Panel title="Price history">
          {analysis.price_history?.error ? <p className="text-[12px] text-down">{analysis.price_history.error}</p> : <PriceChart dates={analysis.price_history.dates || []} close={analysis.price_history.close || []} />}
          <p className="mt-2 text-[11px] text-mist">Source: {analysis.price_history.source || "unavailable"} · Retrieved {analysis.price_history.retrieved_at || "—"}</p>
        </Panel>
      </div>
      <Panel title="Provider description">
        <p className="text-[13px] leading-6 text-mist">{profile.description || "No business description was returned. None has been written to fill the gap."}</p>
      </Panel>
      <Panel title="Filing references">
        {analysis.filings?.available ? (
          <ul className="space-y-1 text-[12px]">
            {analysis.filings.filings?.map((filing: any) => (
              <li key={filing.accession || filing.url}><a className="text-gold hover:underline" href={filing.url} target="_blank" rel="noreferrer">{filing.form} · {filing.filed}</a></li>
            ))}
          </ul>
        ) : <p className="text-[12px] text-mist">{analysis.filings?.reason}</p>}
      </Panel>
    </div>
  );
}
