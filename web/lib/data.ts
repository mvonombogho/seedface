import "server-only";
import { config } from "./config";
import type { RunMeta, RunResult, ScanResult } from "./types";

// Results live on the `seedface-data` branch of the repo, written by the GitHub workflows:
//   runs/<id>.json         full backtest result
//   runs-meta/<id>.json    small summary for the list of runs
//   signals/latest.json    newest daily scan; signals/history/<date>.json for older days
// Ids start with a UTC timestamp (YYYYMMDD-HHMMSS-...), so sorting names newest-first works.

export const ID_RE = /^[A-Za-z0-9-]{4,64}$/;
const DAY_RE = /^\d{4}-\d{2}-\d{2}$/;

const API = "https://api.github.com";

function ghHeaders(accept = "application/vnd.github+json"): HeadersInit {
  return {
    Accept: accept,
    Authorization: `Bearer ${config.githubToken}`,
    "X-GitHub-Api-Version": "2022-11-28",
    "User-Agent": "seedface-web",
  };
}

export class DataError extends Error {}

type CacheOpt = { cache?: RequestCache; next?: { revalidate?: number } };

async function gh(path: string, init: RequestInit & CacheOpt = {}, accept?: string): Promise<Response> {
  if (!config.githubToken) throw new DataError("SEEDFACE_GITHUB_TOKEN is not set.");
  return fetch(`${API}${path}`, { ...init, headers: { ...ghHeaders(accept), ...(init.headers ?? {}) } });
}

/** Read a JSON file from the data branch (or the local folder). null if it does not exist yet. */
async function readFile<T>(path: string, cache: CacheOpt): Promise<T | null> {
  if (config.localData) {
    const { readFile: rf } = await import("node:fs/promises");
    const { join, resolve } = await import("node:path");
    const root = resolve(config.localData);
    const full = resolve(join(root, path));
    if (!full.startsWith(root)) return null;
    try {
      return JSON.parse(await rf(full, "utf8")) as T;
    } catch {
      return null;
    }
  }
  const url = `/repos/${config.repo}/contents/${path}?ref=${encodeURIComponent(config.dataBranch)}`;
  const res = await gh(url, cache, "application/vnd.github.raw+json");
  if (res.status === 404) return null;
  if (!res.ok) throw new DataError(`GitHub said ${res.status} when reading ${path}.`);
  return (await res.json()) as T;
}

/** File names in a folder of the data branch, newest first. Empty if the folder does not exist yet. */
async function listDir(dir: string): Promise<string[]> {
  let names: string[] = [];
  if (config.localData) {
    const { readdir } = await import("node:fs/promises");
    const { join, resolve } = await import("node:path");
    try {
      names = await readdir(resolve(join(config.localData, dir)));
    } catch {
      return [];
    }
  } else {
    const url = `/repos/${config.repo}/contents/${dir}?ref=${encodeURIComponent(config.dataBranch)}`;
    const res = await gh(url, { next: { revalidate: 15 } });
    if (res.status === 404) return [];
    if (!res.ok) throw new DataError(`GitHub said ${res.status} when listing ${dir}.`);
    const items = (await res.json()) as { name: string; type: string }[];
    names = items.filter((i) => i.type === "file").map((i) => i.name);
  }
  return names.filter((n) => n.endsWith(".json")).sort().reverse();
}

export async function listRuns(limit = 30): Promise<RunMeta[]> {
  const ids = (await listDir("runs-meta")).map((n) => n.replace(/\.json$/, "")).filter((id) => ID_RE.test(id));
  const metas = await Promise.all(
    ids.slice(0, limit).map((id) => readFile<RunMeta>(`runs-meta/${id}.json`, { cache: "force-cache" })),
  );
  return metas.filter((m): m is RunMeta => !!m).map((m, i) => ({ ...m, id: m.id ?? ids[i] }));
}

export async function getRun(id: string): Promise<RunResult | null> {
  if (!ID_RE.test(id)) return null;
  // a result never changes once written, so it can be cached for good
  return readFile<RunResult>(`runs/${id}.json`, { cache: "force-cache" });
}

/** Whether a run's result exists yet (not cached, used while waiting for a run). */
export async function runExists(id: string): Promise<boolean> {
  if (!ID_RE.test(id)) return false;
  const m = await readFile<RunMeta>(`runs-meta/${id}.json`, { cache: "no-store" });
  return !!m;
}

export async function getSignals(day?: string): Promise<ScanResult | null> {
  if (day && DAY_RE.test(day)) return readFile<ScanResult>(`signals/history/${day}.json`, { cache: "force-cache" });
  return readFile<ScanResult>("signals/latest.json", { next: { revalidate: 300 } });
}

export async function listSignalDays(limit = 10): Promise<string[]> {
  return (await listDir("signals/history"))
    .map((n) => n.replace(/\.json$/, ""))
    .filter((d) => DAY_RE.test(d))
    .slice(0, limit);
}

// ---- starting runs on GitHub Actions ----

export type RunInputs = { mode: "compare" | "run" | "walkforward"; strategy: string; tickers: string; start: string };

export function newRequestId(now = new Date()): string {
  const p = (n: number) => String(n).padStart(2, "0");
  const stamp = `${now.getUTCFullYear()}${p(now.getUTCMonth() + 1)}${p(now.getUTCDate())}-${p(now.getUTCHours())}${p(now.getUTCMinutes())}${p(now.getUTCSeconds())}`;
  const rand = Array.from(crypto.getRandomValues(new Uint8Array(3)), (b) => b.toString(16).padStart(2, "0")).join("");
  return `${stamp}-${rand}`;
}

export async function startRun(inputs: RunInputs, requestId: string): Promise<void> {
  if (config.localData) throw new DataError("Runs can't be started in local mode (SEEDFACE_LOCAL_DATA is set).");
  const res = await gh(`/repos/${config.repo}/actions/workflows/${config.workflowFile}/dispatches`, {
    method: "POST",
    cache: "no-store",
    body: JSON.stringify({ ref: config.workflowRef, inputs: { ...inputs, request_id: requestId } }),
    headers: { "Content-Type": "application/json" },
  });
  if (res.status === 204 || res.status === 200) return;
  let detail = "";
  try {
    detail = ((await res.json()) as { message?: string }).message ?? "";
  } catch {}
  if (res.status === 401) throw new DataError("GitHub refused the token (401). It may have expired; make a new one.");
  if (res.status === 403 || res.status === 404)
    throw new DataError(
      `GitHub said ${res.status}${detail ? `: ${detail}` : ""}. Check the token has Actions: Read and write on ${config.repo}, and that the backtest workflow is on ${config.workflowRef}.`,
    );
  throw new DataError(`GitHub said ${res.status}${detail ? `: ${detail}` : ""}.`);
}

export type RunStatus = {
  state: "waiting" | "queued" | "running" | "done" | "failed";
  githubUrl: string | null;
  conclusion: string | null;
};

/** Find the Actions run for a request id (its name is "backtest <id>") and whether its result is published. */
export async function runStatus(id: string): Promise<RunStatus> {
  if (!ID_RE.test(id)) return { state: "failed", githubUrl: null, conclusion: "bad id" };
  if (await runExists(id)) return { state: "done", githubUrl: null, conclusion: "success" };
  if (config.localData) return { state: "waiting", githubUrl: null, conclusion: null };
  const res = await gh(
    `/repos/${config.repo}/actions/workflows/${config.workflowFile}/runs?event=workflow_dispatch&per_page=30`,
    { cache: "no-store" },
  );
  if (!res.ok) throw new DataError(`GitHub said ${res.status} when checking runs.`);
  const body = (await res.json()) as {
    workflow_runs: { display_title: string; status: string; conclusion: string | null; html_url: string }[];
  };
  const run = body.workflow_runs.find((r) => r.display_title === `backtest ${id}`);
  if (!run) return { state: "waiting", githubUrl: null, conclusion: null };
  if (run.status === "completed") {
    // finished: success means the result is a few seconds from showing up
    return run.conclusion === "success"
      ? { state: "running", githubUrl: run.html_url, conclusion: null }
      : { state: "failed", githubUrl: run.html_url, conclusion: run.conclusion };
  }
  return { state: run.status === "in_progress" ? "running" : "queued", githubUrl: run.html_url, conclusion: null };
}
