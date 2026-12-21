import { SetupNotice } from "@/components/ui";
import RunForm from "./RunForm";

export default function RunPage() {
  return (
    <>
      <h1>Run a test</h1>
      <p className="muted">Uses Yahoo daily prices, $1 per order and 0.05% slippage, filling at the next day&apos;s open.</p>
      <SetupNotice />
      <div className="card">
        <RunForm />
      </div>
    </>
  );
}
