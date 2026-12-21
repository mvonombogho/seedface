"use server";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { authProblems, config } from "@/lib/config";
import { makeSession, passwordMatches, SESSION_COOKIE, SESSION_DAYS } from "@/lib/session";

export async function signIn(_prev: { error?: string } | undefined, form: FormData) {
  if (authProblems().length) return { error: "The app isn't set up yet. See the note above." };
  const guess = String(form.get("password") ?? "").slice(0, 200);
  const ok = await passwordMatches(guess, config.password, config.sessionSecret);
  if (!ok) {
    await new Promise((r) => setTimeout(r, 1200)); // slow down guessing
    return { error: "That password didn't match." };
  }
  (await cookies()).set(SESSION_COOKIE, await makeSession(config.sessionSecret), {
    httpOnly: true,
    secure: process.env.NODE_ENV === "production",
    sameSite: "lax",
    path: "/",
    maxAge: SESSION_DAYS * 86400,
  });
  redirect("/");
}
