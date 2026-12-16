export class ApiError extends Error {}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = typeof window !== "undefined" ? localStorage.getItem("valora_token") : null;
  const headers = new Headers(options.headers);
  if (options.body && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
  if (token) headers.set("Authorization", `Bearer ${token}`);
  const projectKey = typeof window !== "undefined" ? localStorage.getItem("valora_project_key") : null;
  if (projectKey) headers.set("X-Project-Key", projectKey);
  const response = await fetch(path, { ...options, headers });
  if (!response.ok) {
    let detail = "The data service did not finish. Wait a minute and try again. No figures were filled in.";
    try {
      const body = await response.json();
      if (typeof body.detail === "string") detail = body.detail;
    } catch {
      /* response was not JSON */
    }
    throw new ApiError(typeof detail === "string" ? detail : "Request failed");
  }
  const type = response.headers.get("content-type") || "";
  if (type.includes("application/json")) return response.json();
  return response as T;
}

export const api = {
  universe: () => request<{ companies: CompanyHit[] }>("/api/companies/universe"),
  search: (q: string) => request<{ results: CompanyHit[] }>(`/api/companies/search?q=${encodeURIComponent(q)}`),
  system: () => request<SystemStatus>("/api/system"),
  formulas: () => request<{ formulas: Record<string, string> }>("/api/formulas"),
  analysis: (ticker: string, body: Record<string, unknown>) =>
    request<Analysis>(`/api/analysis/${encodeURIComponent(ticker)}`, { method: "POST", body: JSON.stringify(body) }),
  ask: (ticker: string, question: string, assumptions: unknown) =>
    request<Research>(`/api/analysis/${encodeURIComponent(ticker)}/ask`, {
      method: "POST",
      body: JSON.stringify({ question, assumptions }),
    }),
  login: (email: string, password: string) =>
    request<{ token: string; user: User }>("/api/auth/login", { method: "POST", body: JSON.stringify({ email, password }) }),
  register: (email: string, password: string, name: string) =>
    request<{ token: string; user: User }>("/api/auth/register", { method: "POST", body: JSON.stringify({ email, password, name }) }),
  me: () => request<{ user: User | null }>("/api/auth/me"),
  projects: () => request<{ projects: Project[] }>("/api/projects"),
  createProject: (ticker: string, name: string, assumptions: unknown) =>
    request<{ project: Project; access_key: string }>("/api/projects", {
      method: "POST",
      body: JSON.stringify({ ticker, name, assumptions }),
    }),
  updateProject: (id: string, assumptions: unknown) =>
    request<{ project: Project }>(`/api/projects/${id}`, { method: "PUT", body: JSON.stringify({ assumptions }) }),
  versions: (id: string) => request<{ versions: Version[] }>(`/api/projects/${id}/versions`),
  audit: (id: string) => request<{ events: AuditEvent[] }>(`/api/projects/${id}/audit`),
};

export async function downloadExport(ticker: string, format: "xlsx" | "pdf" | "csv", assumptions: unknown) {
  const token = localStorage.getItem("valora_token");
  const response = await fetch(`/api/analysis/${encodeURIComponent(ticker)}/export/${format}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify({ assumptions }),
  });
  if (!response.ok) {
    let detail = "Export failed";
    try {
      detail = (await response.json()).detail || detail;
    } catch {
      /* ignore */
    }
    throw new ApiError(detail);
  }
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `valora-${ticker}.${format === "csv" ? "zip" : format}`;
  link.click();
  URL.revokeObjectURL(url);
}

export type CompanyHit = { ticker: string; name: string; exchange?: string; country?: string; currency_hint?: string; source?: string };
export type User = { id: string; email: string; name: string };
export type Project = { id: string; name: string; ticker: string; assumptions: Record<string, unknown> | null; updated_at: string };
export type Version = { id: string; label: string; created_at: string; summary: Record<string, number | string | null> | null };
export type AuditEvent = { id: string; action: string; created_at: string; detail: Record<string, unknown> | null };
export type SystemStatus = {
  environment: string;
  database: string;
  data_provider_setting: string;
  credentials: Record<string, boolean>;
  statement_basis: string;
  standalone_statements: boolean;
  standalone_reason: string;
  disclaimer: string;
};

export type SeriesPoint = { period_end?: string; fiscal_label?: string; value: number | null; status?: string; reason?: string | null };
export type Ratio = {
  key: string;
  label: string;
  category: string;
  formula: string;
  unit: string;
  applicability: string;
  reason?: string | null;
  latest: number | null;
  latest_period_end?: string;
  series: SeriesPoint[];
};
export type StatementLine = { label: string; source_field?: string | null; kind: string; values: Array<number | null> };
export type Analysis = {
  status: string;
  ticker: string;
  generated_at: string;
  currency?: string;
  native_currency?: string;
  fx?: { rate: number; note: string; source: string; retrieved_at: string } | null;
  basis?: string;
  standalone?: { available: boolean; reason: string };
  company_type: string;
  demonstration: boolean;
  profile: Record<string, any>;
  price_history: { dates: string[]; close: number[]; source?: string; retrieved_at?: string; error?: string };
  statements: {
    provider?: string;
    retrieved_at?: string;
    currency?: string;
    basis?: string;
    periods: Array<{ period_end: string; fiscal_label: string; fiscal_year?: number }>;
    statements: Record<string, Record<string, StatementLine>>;
    notes?: string[];
  };
  quality: Record<string, any>;
  ratios: { ratios: Ratio[]; industry_benchmark: { available: boolean; reason: string } };
  assumptions: Record<string, any>;
  assumption_provenance: Record<string, string>;
  assumption_statistics: Record<string, any>;
  model: Record<string, any>;
  wacc: Record<string, any>;
  dcf: Record<string, any>;
  scenarios: { cases: Array<Record<string, any>>; note?: string };
  sensitivity: { status: string; reason?: string; matrices: Record<string, any> };
  comps: Record<string, any> | null;
  segments: { available: boolean; reason?: string };
  filings: { available: boolean; reason?: string; filings?: Array<Record<string, string>> };
  peer_suggestions: string[];
  warnings: string[];
  sources: Array<Record<string, string>>;
  disclaimer: string;
};
export type Research = {
  mode: string;
  question?: string;
  answer: Array<{ text: string; kind: string; sources: string[] }>;
  sections: Array<{ id: string; title: string; claims: Array<{ text: string; kind: string; sources: string[] }> }>;
  narrative_sections: Research["sections"] | null;
  narrative_error?: string | null;
  model?: string;
  disclaimer?: string;
};
