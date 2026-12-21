import { redirect } from "next/navigation";
import { isSignedIn } from "@/lib/auth";
import { authProblems } from "@/lib/config";
import LoginForm from "./LoginForm";

export const dynamic = "force-dynamic";

export default async function LoginPage() {
  if (await isSignedIn()) redirect("/");
  const problems = authProblems();
  return (
    <main className="wrap">
      <div className="login card">
        <h1>
          Seed<span style={{ color: "var(--accent)" }}>face</span>
        </h1>
        <p className="muted">Private backtests and daily signals.</p>
        {problems.length > 0 && (
          <div className="notice">
            <strong>Setup needed.</strong> Add these in Vercel, then redeploy:
            <ul>
              {problems.map((p) => (
                <li key={p}>{p}</li>
              ))}
            </ul>
          </div>
        )}
        <LoginForm />
      </div>
    </main>
  );
}
