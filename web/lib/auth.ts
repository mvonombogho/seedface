import "server-only";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { config } from "./config";
import { SESSION_COOKIE, verifySession } from "./session";

export async function isSignedIn(): Promise<boolean> {
  const jar = await cookies();
  return verifySession(jar.get(SESSION_COOKIE)?.value, config.sessionSecret);
}

/** Second check behind proxy.ts: every page and action calls this before showing or doing anything. */
export async function requireAuth(): Promise<void> {
  if (!(await isSignedIn())) redirect("/login");
}
