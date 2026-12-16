"use client";

import { createContext, useContext, useEffect, useMemo, useRef, useState } from "react";
import { Analysis, CompanyHit, Project, User, api } from "@/lib/api";

type WorkspaceValue = {
  ticker: string | null;
  analysis: Analysis | null;
  loading: boolean;
  error: string | null;
  assumptions: Record<string, any> | null;
  user: User | null;
  projects: Project[];
  period: "annual" | "quarterly";
  currency: string;
  openTicker: (ticker: string) => void;
  refresh: () => void;
  setPeriod: (period: "annual" | "quarterly") => void;
  setCurrency: (currency: string) => void;
  editAssumptions: (next: Record<string, any>) => void;
  runComps: (peers: string[]) => void;
  saveStudy: () => Promise<void>;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string, name: string) => Promise<void>;
  logout: () => void;
  reloadProjects: () => Promise<void>;
};

const WorkspaceContext = createContext<WorkspaceValue | null>(null);

export function useWorkspace() {
  const value = useContext(WorkspaceContext);
  if (!value) throw new Error("Workspace is missing");
  return value;
}

export function WorkspaceProvider({ children }: { children: React.ReactNode }) {
  const [ticker, setTicker] = useState<string | null>(null);
  const [analysis, setAnalysis] = useState<Analysis | null>(null);
  const [assumptions, setAssumptions] = useState<Record<string, any> | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [user, setUser] = useState<User | null>(null);
  const [projects, setProjects] = useState<Project[]>([]);
  const [period, setPeriodState] = useState<"annual" | "quarterly">("annual");
  const [currency, setCurrencyState] = useState("native");
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const skipEdit = useRef(true);

  async function load(nextTicker: string, nextAssumptions?: Record<string, any> | null, extras: Record<string, unknown> = {}) {
    setLoading(true);
    setError(null);
    try {
      const display = currency === "native" ? null : currency;
      const result = await api.analysis(nextTicker, {
        assumptions: nextAssumptions || undefined,
        period_type: period,
        display_currency: display,
        ...extras,
      });
      setAnalysis(result);
      setTicker(result.ticker);
      if (!nextAssumptions) {
        skipEdit.current = true;
        setAssumptions(result.assumptions);
      }
      localStorage.setItem("valora_ticker", result.ticker);
    } catch (err) {
      setError(err instanceof Error ? err.message : "The analysis could not be loaded.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    const stored = localStorage.getItem("valora_ticker");
    if (stored) load(stored);
    api.me().then((result) => setUser(result.user)).catch(() => setUser(null));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (user) api.projects().then((result) => setProjects(result.projects)).catch(() => setProjects([]));
    else setProjects([]);
  }, [user]);

  useEffect(() => {
    if (skipEdit.current) {
      skipEdit.current = false;
      return;
    }
    if (!ticker || !assumptions) return;
    if (timer.current) clearTimeout(timer.current);
    timer.current = setTimeout(() => load(ticker, assumptions), 700);
    return () => {
      if (timer.current) clearTimeout(timer.current);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [assumptions]);

  const value = useMemo<WorkspaceValue>(() => ({
    ticker,
    analysis,
    loading,
    error,
    assumptions,
    user,
    projects,
    period,
    currency,
    openTicker: (next) => {
      skipEdit.current = true;
      setAssumptions(null);
      setAnalysis(null);
      load(next);
    },
    refresh: () => ticker && load(ticker, assumptions, { refresh: true }),
    setPeriod: (next) => {
      setPeriodState(next);
      if (ticker) load(ticker, null, { period_type: next });
    },
    setCurrency: (next) => {
      setCurrencyState(next);
      if (ticker) {
        const display = next === "native" ? null : next;
        load(ticker, assumptions, { display_currency: display });
      }
    },
    editAssumptions: (next) => setAssumptions(next),
    runComps: (peers) => {
      if (!ticker) return;
      const next = { ...(assumptions || {}), peers };
      setAssumptions(next);
      load(ticker, next, { include_comps: true, peers });
    },
    saveStudy: async () => {
      if (!ticker || !user) throw new Error("Sign in on Settings before saving a study.");
      const created = await api.createProject(ticker, `${analysis?.profile?.name || ticker} study`, assumptions);
      localStorage.setItem("valora_project_key", created.access_key);
      const listed = await api.projects();
      setProjects(listed.projects);
    },
    login: async (email, password) => {
      const result = await api.login(email, password);
      localStorage.setItem("valora_token", result.token);
      setUser(result.user);
    },
    register: async (email, password, name) => {
      const result = await api.register(email, password, name);
      localStorage.setItem("valora_token", result.token);
      setUser(result.user);
    },
    logout: () => {
      localStorage.removeItem("valora_token");
      setUser(null);
      setProjects([]);
    },
    reloadProjects: async () => {
      if (!user) return;
      const listed = await api.projects();
      setProjects(listed.projects);
    },
  }), [ticker, analysis, loading, error, assumptions, user, projects, period, currency]);

  return <WorkspaceContext.Provider value={value}>{children}</WorkspaceContext.Provider>;
}

export type { CompanyHit };
