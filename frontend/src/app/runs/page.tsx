import { RunsView } from "@/components/runs/RunsView";

export default function RunsPage() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Runs</h1>
        <p className="text-charcoal-400 mt-1 text-sm">Every QA run, newest first.</p>
      </div>
      <RunsView />
    </div>
  );
}
