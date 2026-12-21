import Link from "next/link";
import Tabs from "@/components/Tabs";
import { requireAuth } from "@/lib/auth";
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
      <main className="wrap">{children}</main>
    </>
  );
}
