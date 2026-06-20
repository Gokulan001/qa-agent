import {
  ClipboardList,
  FileText,
  type LucideIcon,
  Play,
  RefreshCw,
  Search,
  ShieldCheck,
} from "lucide-react";

export type StageKind =
  | "planner"
  | "executor"
  | "validation"
  | "recovery"
  | "analysis"
  | "reporter";

export const STAGE_META: Record<StageKind, { label: string; icon: LucideIcon }> = {
  planner: { label: "Planner", icon: ClipboardList },
  executor: { label: "Executor", icon: Play },
  validation: { label: "Validation", icon: ShieldCheck },
  recovery: { label: "Recovery", icon: RefreshCw },
  analysis: { label: "Failure Analysis", icon: Search },
  reporter: { label: "Reporter", icon: FileText },
};
