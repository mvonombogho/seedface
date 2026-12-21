import { NextResponse } from "next/server";
import { isSignedIn } from "@/lib/auth";
import { ID_RE, runStatus } from "@/lib/data";

export const dynamic = "force-dynamic";

export async function GET(_req: Request, { params }: { params: Promise<{ id: string }> }) {
  if (!(await isSignedIn())) return NextResponse.json({ error: "Sign in first" }, { status: 401 });
  const { id } = await params;
  if (!ID_RE.test(id)) return NextResponse.json({ error: "Bad id" }, { status: 400 });
  try {
    return NextResponse.json(await runStatus(id), { headers: { "Cache-Control": "no-store" } });
  } catch (e) {
    return NextResponse.json({ error: (e as Error).message }, { status: 502 });
  }
}
