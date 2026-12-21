"use server";
import { redirect } from "next/navigation";
import { requireAuth } from "@/lib/auth";
import { newRequestId, startRun, type RunInputs } from "@/lib/data";
import { parseTickers, STRATEGIES } from "@/lib/strategies";

export type RunFormState = { error?: string };

export async function startTest(_prev: RunFormState | undefined, form: FormData): Promise<RunFormState> {
  await requireAuth();
  const mode = String(form.get("mode") ?? "compare") as RunInputs["mode"];
  if (!["compare", "run", "walkforward"].includes(mode)) return { error: "Pick what to run." };
  const strategy = String(form.get("strategy") ?? "rsi_bounce");
  if (!STRATEGIES.some((s) => s.name === strategy)) return { error: "Pick a strategy." };
  if (mode === "walkforward" && strategy === "buy_hold") return { error: "Buy and hold has no settings to tune; pick another." };
  let tickers: string[];
  try {
    tickers = parseTickers(String(form.get("tickers") ?? ""));
  } catch (e) {
    return { error: (e as Error).message };
  }
  const start = String(form.get("start") ?? "2005-01-01");
  if (!/^\d{4}-\d{2}-\d{2}$/.test(start) || start < "1990-01-01" || start > new Date().toISOString().slice(0, 10))
    return { error: "Pick a start date between 1990 and today." };

  const id = newRequestId();
  try {
    await startRun({ mode, strategy, tickers: tickers.join(" "), start }, id);
  } catch (e) {
    return { error: (e as Error).message };
  }
  redirect(`/run/${id}`);
}
