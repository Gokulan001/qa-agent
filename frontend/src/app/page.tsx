import { AgentActivityFeed } from "@/components/home/AgentActivityFeed";
import { MissionControl } from "@/components/home/MissionControl";
import { RecentRunsMonitor } from "@/components/home/RecentRunsMonitor";
import { StatTileGrid } from "@/components/home/StatTileGrid";

export default function Home() {
  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Control Center</h1>
        <p className="text-charcoal-400 mt-1 text-sm">Autonomous QA orchestration, live.</p>
      </div>

      <MissionControl />
      <StatTileGrid />

      <div className="grid gap-6 lg:grid-cols-5">
        <div className="lg:col-span-3">
          <RecentRunsMonitor />
        </div>
        <div className="lg:col-span-2">
          <AgentActivityFeed />
        </div>
      </div>
    </div>
  );
}
