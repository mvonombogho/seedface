// Shapes of the JSON files the Python side writes (seedface/webjson.py and scan.py).

export type Summary = {
  start: string;
  end: string;
  start_equity: number;
  final_equity: number;
  total_return: number;
  cagr: number;
  sharpe: number;
  max_drawdown: number;
  trades: number;
  open_trades: number;
  win_rate: number | null;
  avg_win: number | null;
  avg_loss: number | null;
  profit_factor: number | null;
  avg_days_held: number | null;
  exposure: number;
  orders: number;
  fees_paid: number;
  prob_sharpe_above_0: number | null;
  deflated_sharpe?: number | null;
  settings_tried?: number;
};

export type Trade = {
  ticker: string;
  entry_date: string;
  exit_date: string | null;
  entry_price: number;
  exit_price: number | null;
  pnl: number;
  return: number;
  days: number;
  open: boolean;
};

export type WorstDrop = {
  depth: number;
  peak_date: string;
  trough_date: string;
  recovered_date: string | null;
  days_down: number;
};

export type Window = { test_start: string; test_end: string; params: Record<string, unknown>; return: number; sharpe: number };

export type Entry = {
  name: string;
  label: string;
  benchmark: boolean;
  params: Record<string, unknown>;
  summary: Summary;
  walkforward: Summary | null;
  equity: [string, number][];
  yearly: { year: number; return: number | null; partial: boolean }[];
  worst_drop: WorstDrop;
  trades: Trade[];
  trades_total: number;
  windows?: Window[];
};

export type RunResult = {
  schema: number;
  kind: "compare" | "run" | "walkforward";
  id: string | null;
  title: string;
  tickers: string[];
  created_at: string;
  github_run_url: string | null;
  settings: Record<string, unknown>;
  start: string | null;
  end: string | null;
  entries: Entry[];
  note: string;
};

export type RunMeta = {
  id: string;
  kind: RunResult["kind"];
  title: string;
  tickers: string[];
  created_at: string;
  start: string | null;
  end: string | null;
  best: { name: string; cagr: number; sharpe: number; max_drawdown: number } | null;
};

export type Buy = {
  ticker: string;
  close: number | null;
  entry?: number;
  stop?: number;
  target?: number;
  atr?: number;
  risk_per_share?: number;
  shares?: number;
  risk_usd?: number;
};

export type ScanResult = {
  kind: "scan";
  as_of: string;
  created_at?: string;
  has_signals: boolean;
  watchlist: string[];
  settings: { capital: number; stop_atr: number; target_r: number; risk_pct: number };
  last_close: Record<string, number>;
  strategies: { name: string; label: string; buys: Buy[]; sells: { ticker: string; close: number | null }[]; holding: string[] }[];
};
