"use client";

import { useSyncExternalStore } from "react";

import { getUseMocks, subscribeDataSource } from "@/config/dataSource";
import { env } from "@/config/env";

/** Whether the dashboard shows mock data right now. Follows the Mock/Live toggle, unlike the build-time `env.useMocks`. */
export function useUseMocks(): boolean {
  return useSyncExternalStore(subscribeDataSource, getUseMocks, () => env.useMocks);
}
