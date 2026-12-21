import Link from "next/link";

export default function NotFound() {
  return (
    <div className="card">
      <h1>Not found</h1>
      <p className="muted">That result doesn&apos;t exist, or it hasn&apos;t been published yet.</p>
      <Link href="/results">Back to results</Link>
    </div>
  );
}
