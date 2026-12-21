import Link from "next/link";
import Tabs from "@/components/Tabs";
import { requireAuth } from "@/lib/auth";
import { config } from "@/lib/config";
import { signOut } from "./actions";

export default async function MainLayout({ children }: { children: React.ReactNode }) {
  await requireAuth();
  return (
    <>
      <header className="topbar">
        <Link href="/" className="brand">
          Seed<span>face</span>
        </Link>
        <Tabs />
        <form action={signOut}>
          <button className="signout" type="submit">
            Sign out
          </button>
        </form>
      </header>
      <main className="wrap">
        {config.localData && (
          <div className="notice">
            <strong>Sample data.</strong> Made-up prices from {config.localData}, for trying the app on a computer. The
            live app on Vercel shows only real results from GitHub.
          </div>
        )}
        {children}
      </main>
    </>
  );
}
