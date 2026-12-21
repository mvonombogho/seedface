"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";

type Status = { state: "waiting" | "queued" | "running" | "done" | "failed"; githubUrl: string | null; conclusion: string | null };

const TEXT: Record<Status["state"], string> = {
  waiting: "Asking GitHub to start the run…",
  queued: "Queued on GitHub, waiting for a machine…",
  running: "Running the backtest…",
  done: "Done. Opening the result…",
  failed: "The run failed.",
};

export default function RunWatcher({ id }: { id: string }) {
  const router = useRouter();
  const [status, setStatus] = useState<Status>({ state: "waiting", githubUrl: null, conclusion: null });
  const [error, setError] = useState<string | null>(null);
  const [seconds, setSeconds] = useState(0);
  const started = useRef(Date.now());

  useEffect(() => {
    let stop = false;
    let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      try {
        const res = await fetch(`/api/runs/${id}`, { cache: "no-store" });
        const body = await res.json();
        if (!res.ok) throw new Error(body.error ?? `Error ${res.status}`);
        setError(null);
        setStatus(body);
        if (body.state === "done") {
          router.push(`/results/${id}`);
          return;
        }
        if (body.state === "failed") return;
      } catch (e) {
        setError((e as Error).message);
      }
      // stop checking after 25 minutes (the workflow times out at 20)
      if (!stop && Date.now() - started.current < 25 * 60_000) timer = setTimeout(poll, 5000);
    }
    poll();
    const tick = setInterval(() => setSeconds(Math.round((Date.now() - started.current) / 1000)), 1000);
    return () => {
      stop = true;
      clearTimeout(timer);
      clearInterval(tick);
    };
  }, [id, router]);

  const active = status.state !== "failed" && status.state !== "done";
  return (
    <div className="card stack">
      <div className="big" style={{ fontSize: "1.2rem" }}>
        {active && <span className="spinner" />}
        {TEXT[status.state]}
      </div>
      {active && (
        <p className="muted">
          {Math.floor(seconds / 60)}:{String(seconds % 60).padStart(2, "0")} so far. Usually 1 to 4 minutes. You can leave
          this page; the result will be under Results.
        </p>
      )}
      {status.state === "waiting" && seconds > 90 && (
        <p className="muted">GitHub hasn&apos;t shown the run yet. It can take a minute when Actions is busy.</p>
      )}
      {status.state === "failed" && (
        <p>
          GitHub reported <code>{status.conclusion ?? "failure"}</code>. A wrong ticker or a start date with no prices
          are the usual causes. The log shows the error.
        </p>
      )}
      {error && <div className="notice error">{error}</div>}
      <div className="row">
        {status.githubUrl && (
          <a className="button secondary" href={status.githubUrl}>
            Open on GitHub
          </a>
        )}
        <Link className="button secondary" href="/run">
          Run another
        </Link>
      </div>
    </div>
  );
}
