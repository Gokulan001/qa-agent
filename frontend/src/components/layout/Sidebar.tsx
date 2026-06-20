"use client";

import { Bot } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";

import { NAV } from "@/config/nav";
import { cn } from "@/lib/utils";

function isActive(pathname: string, href: string): boolean {
  if (href === "/") return pathname === "/";
  return pathname === href || pathname.startsWith(`${href}/`);
}

export function Sidebar() {
  const pathname = usePathname();

  return (
    <aside className="hidden w-60 shrink-0 flex-col border-r border-white/5 px-3 py-5 md:flex">
      <Link href="/" className="flex items-center gap-2.5 px-2">
        <div className="from-brand-500 to-violet-500 flex size-8 items-center justify-center rounded-lg bg-gradient-to-br shadow-lg">
          <Bot className="size-4 text-white" />
        </div>
        <div className="leading-tight">
          <div className="text-sm font-semibold tracking-tight">QA Agent</div>
          <div className="text-charcoal-500 font-mono text-[10px] uppercase tracking-wider">
            Control Center
          </div>
        </div>
      </Link>

      <nav className="mt-7 flex flex-col gap-1">
        {NAV.map((item) => {
          const active = isActive(pathname, item.href);
          return (
            <Link
              key={item.href}
              href={item.href}
              className={cn(
                "group relative flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition-colors",
                active
                  ? "text-foreground bg-white/[0.05]"
                  : "text-charcoal-400 hover:text-foreground hover:bg-white/[0.03]",
              )}
            >
              {active ? (
                <span className="from-brand-500 to-violet-500 absolute left-0 top-1/2 h-5 w-0.5 -translate-y-1/2 rounded-full bg-gradient-to-b" />
              ) : null}
              <item.icon className={cn("size-4", active && "text-brand-400")} />
              {item.label}
            </Link>
          );
        })}
      </nav>

      <div className="text-charcoal-600 mt-auto px-2 font-mono text-[10px]">
        autonomous qa orchestration
      </div>
    </aside>
  );
}
