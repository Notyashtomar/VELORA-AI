export function displayScale(currency?: string | null, anchor?: number | null) {
  const size = Math.abs(Number(anchor) || 0);
  if ((currency || "").toUpperCase() === "INR" && size >= 1e7) return { divisor: 1e7, unit: "crore" };
  if (size >= 1e11) return { divisor: 1e9, unit: "billions" };
  if (size >= 1e6) return { divisor: 1e6, unit: "millions" };
  return { divisor: 1, unit: "units" };
}

export function money(value: number | null | undefined, currency?: string | null, digits = 1, anchor?: number | null) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "—";
  const { divisor } = displayScale(currency, anchor ?? value);
  const scaled = Number(value) / divisor;
  return scaled.toLocaleString("en-US", { maximumFractionDigits: digits, minimumFractionDigits: digits });
}

export function moneyUnit(currency?: string | null, anchor?: number | null) {
  return displayScale(currency, anchor).unit;
}

export function sharePrice(value: number | null | undefined) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "—";
  return Number(value).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

export function pct(value: number | null | undefined, digits = 1) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "—";
  return `${(Number(value) * 100).toFixed(digits)}%`;
}

export function multiple(value: number | null | undefined, digits = 1) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "—";
  return `${Number(value).toFixed(digits)}x`;
}

export function num(value: number | null | undefined, digits = 1) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "—";
  return Number(value).toLocaleString("en-US", { maximumFractionDigits: digits, minimumFractionDigits: 0 });
}

export function signed(value: number | null | undefined, currency?: string | null, anchor?: number | null) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "—";
  const text = money(Math.abs(Number(value)), currency, 1, anchor);
  return Number(value) < 0 ? `(${text})` : text;
}
