import { BarChart3, LayoutDashboard, ListChecks } from "lucide-react";
import type { LucideIcon } from "lucide-react";

export interface NavItem {
  label: string;
  href: string;
  icon: LucideIcon;
}

export const NAV: NavItem[] = [
  { label: "Control Center", href: "/", icon: LayoutDashboard },
  { label: "Runs", href: "/runs", icon: ListChecks },
  { label: "Analytics", href: "/analytics", icon: BarChart3 },
];
