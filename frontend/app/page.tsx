"use client";

import { Gate } from "@/components/gate";
import { PriceChart, TrendChart } from "@/components/charts";
import { Panel, Stat } from "@/components/ui";
import { useWorkspace } from "@/components/workspace";
import { displayScale, money, moneyUnit, pct, sharePrice, signed } from "@/lib/format";

export default function OverviewPage() {
  return <Gate><Dashboard /></Gate>;
}

function Dashboard() {
  const { analysis } = useWorkspace();
  if (!analysis) return null;
  const currency = analysis.currency;
  const profile = analysis.profile;
  const dcf = analysis.dcf || {};
  const latest = (key: string, statement = "income_statement") => {
    const values = analysis.statements.statements?.[statement]?.[key]?.values || [];
    return [...values].reverse().find((value) => value !== null && value !== undefined) ?? null;
  };
  const anchor = Math.max(Math.abs(profile.market_cap || 0), Math.abs(latest("revenue") || 0), Math.abs(latest("total_assets", "balance_sheet") || 0));
  const unit = moneyUnit(currency, anchor);
  const divisor = displayScale(currency, anchor).divisor;
  const upside = dcf.upside;
  const history = series(analysis, "income_statement", ["revenue", "ebitda", "net_income"], divisor);
  const cash = series(analysis, "cash_flow", ["free_cash_flow"], divisor);
  const debt = series(analysis, "balance_sheet", ["total_debt"], divisor);
  const margins = marginSeries(analysis);
  return (
    <div className="space-y-3">
      <div className="grid grid-cols-4 gap-2 xl:grid-cols-8">
        <Stat label="Market cap" value={money(profile.market_cap, currency, 1, anchor)} hint={unit} />
        <Stat label="Enterprise value" value={money(profile.enterprise_value, currency, 1, anchor)} hint={profile.enterprise_value == null ? "Unavailable" : unit} />
        <Stat label="Revenue" value={money(latest("revenue"), currency, 1, anchor)} hint={unit} />
        <Stat label="EBITDA" value={money(latest("ebitda"), currency, 1, anchor)} hint={unit} />
        <Stat label="Net income" value={signed(latest("net_income"), currency, anchor)} hint={unit} />
        <Stat label="Free cash flow" value={signed(latest("free_cash_flow", "cash_flow"), currency, anchor)} hint={unit} />
        <Stat label="Implied price" value={sharePrice(dcf.implied_share_price)} hint={dcf.status === "ok" ? "DCF, per share" : dcf.reason || "Blocked"} />
        <Stat label="Upside / downside" value={pct(upside)} tone={upside > 0 ? "up" : upside < 0 ? "down" : "flat"} hint="Versus last price" />
      </div>
      <div className="grid grid-cols-2 gap-3">
        <Panel title={`Revenue, EBITDA, net income · ${unit}`}><TrendChart data={history} bars={[{ key: "revenue", color: "#8eb4ff" }]} lines={[{ key: "ebitda", color: "#c6a36a" }, { key: "net_income", color: "#6fbfa8" }]} /></Panel>
        <Panel title="Share price"><PriceChart dates={analysis.price_history.dates || []} close={analysis.price_history.close || []} /></Panel>
        <Panel title={`Free cash flow · ${unit}`}><TrendChart data={cash} bars={[{ key: "free_cash_flow", color: "#6fbfa8" }]} /></Panel>
        <Panel title={`Total debt · ${unit}`}><TrendChart data={debt} bars={[{ key: "total_debt", color: "#d98986" }]} /></Panel>
        <Panel title="Margins"><TrendChart data={margins} lines={[{ key: "gross_margin", color: "#8eb4ff" }, { key: "ebitda_margin", color: "#c6a36a" }, { key: "net_margin", color: "#6fbfa8" }]} /></Panel>
        <Panel title="Valuation comparison">
          <ScenarioBars analysis={analysis} />
        </Panel>
      </div>
      {analysis.warnings?.length > 0 && (
        <Panel title="Data notes">
          <ul className="space-y-1 text-[12px] leading-5 text-mist">{analysis.warnings.slice(0, 6).map((warning) => <li key={warning}>{warning}</li>)}</ul>
        </Panel>
      )}
    </div>
  );
}

function series(analysis: any, statement: string, keys: string[], divisor: number) {
  const periods = analysis.statements.periods || [];
  return periods.map((period: any, index: number) => {
    const row: Record<string, string | number | null> = { label: period.fiscal_label };
    keys.forEach((key) => {
      const value = analysis.statements.statements?.[statement]?.[key]?.values?.[index];
      row[key] = value == null ? null : value / divisor;
    });
    return row;
  });
}

function marginSeries(analysis: any) {
  const byKey = Object.fromEntries((analysis.ratios?.ratios || []).map((item: any) => [item.key, item]));
  const periods = analysis.statements.periods || [];
  return periods.map((period: any, index: number) => ({
    label: period.fiscal_label,
    gross_margin: byKey.gross_margin?.series?.[index]?.value ?? null,
    ebitda_margin: byKey.ebitda_margin?.series?.[index]?.value ?? null,
    net_margin: byKey.net_margin?.series?.[index]?.value ?? null,
  }));
}

function ScenarioBars({ analysis }: { analysis: any }) {
  const cases = analysis.scenarios?.cases || [];
  if (!cases.length) return <div className="text-[12px] text-mist">Scenario valuations appear once the annual model runs.</div>;
  const data = cases.map((item: any) => ({ label: item.label, price: item.dcf?.implied_share_price }));
  return <TrendChart data={data} bars={[{ key: "price", color: "#c6a36a" }]} height={180} />;
}
