import { ApiKeyButton } from "./ApiKeyButton";
import { CommandTrigger } from "./CommandTrigger";
import { DataSourceToggle } from "./DataSourceToggle";
import { NewRunButton } from "./NewRunButton";

export function Topbar() {
  return (
    <header className="bg-charcoal-950/70 sticky top-0 z-30 flex h-14 items-center justify-between border-b border-white/5 px-5 backdrop-blur-xl md:px-8">
      <div className="text-sm font-semibold md:hidden">QA Agent</div>
      <div className="hidden md:block" />
      <div className="flex items-center gap-3">
        <CommandTrigger />
        <DataSourceToggle />
        <ApiKeyButton />
        <NewRunButton />
      </div>
    </header>
  );
}
