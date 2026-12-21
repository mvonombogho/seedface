import { notFound } from "next/navigation";
import { ID_RE } from "@/lib/data";
import RunWatcher from "./RunWatcher";

export default async function RunStatusPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  if (!ID_RE.test(id)) notFound();
  return (
    <>
      <h1>Test started</h1>
      <p className="muted">Request {id}</p>
      <RunWatcher id={id} />
    </>
  );
}
