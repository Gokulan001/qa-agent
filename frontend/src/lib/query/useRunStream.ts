"use client";

import { useEffect, useState } from "react";
import { env } from "@/config/env";

export interface RunStreamState {
  currentNode: string | null;
  completedNodes: string[];
  currentStep: number | null;
  currentAction: string | null;
  totalSteps: number | null;
  thinkingText: string;
}

const INITIAL_STATE: RunStreamState = {
  currentNode: null,
  completedNodes: [],
  currentStep: null,
  currentAction: null,
  totalSteps: null,
  thinkingText: "",
};

export function useRunStream(runId: string, isRunning: boolean): RunStreamState {
  const [state, setState] = useState<RunStreamState>(INITIAL_STATE);

  useEffect(() => {
    if (!isRunning || env.useMocks) return;

    const url = `${env.apiBaseUrl}/runs/${runId}/stream`;
    console.log("[SSE] Opening stream:", url);
    const source = new EventSource(url);

    source.addEventListener("message", (e) => {
      const event = JSON.parse(e.data) as {
        type: string;
        node?: string;
        step?: string;
        action?: string;
        status?: string;
        total_steps?: number;
        token?: string;
        strategy?: string;
        failure_type?: string;
        attempt?: number;
        total?: number;
      };
      console.log("[SSE received]", event.type, event);

      if (event.type === "node_started") {
        setState((prev) => ({
          ...prev,
          currentNode: event.node ?? null,
          totalSteps: event.total_steps ?? prev.totalSteps,
          thinkingText: "",           // clear thinking for new node
          currentStep: null,
          currentAction: null,
        }));
      } else if (event.type === "node_finished") {
        setState((prev) => ({
          ...prev,
          currentNode: prev.currentNode === event.node ? null : prev.currentNode,
          completedNodes: event.node
            ? [...prev.completedNodes, event.node]
            : prev.completedNodes,
        }));
      } else if (event.type === "step_started") {
        const stepNum = event.step
          ? parseInt(event.step.replace(/^step_0*/, ""), 10)
          : null;
        setState((prev) => ({
          ...prev,
          currentStep: stepNum,
          currentAction: event.action ?? null,
        }));
      } else if (event.type === "step_finished") {
        setState((prev) => ({ ...prev, currentAction: null }));
      } else if (event.type === "recovery_attempt") {
        setState((prev) => ({
          ...prev,
          currentAction: `↻ recovery: ${event.strategy?.replace(/_/g, " ") ?? "retrying"}`,
        }));
      } else if (event.type === "llm_token") {
        setState((prev) => ({ ...prev, thinkingText: prev.thinkingText + (event.token ?? "") }));
      } else if (event.type === "done") {
        console.log("[SSE] Stream done — closing connection");
        setState(INITIAL_STATE);
        source.close();
      }
    });

    source.addEventListener("error", (e) => {
      console.warn("[SSE] Connection error:", e);
    });

    return () => {
      console.log("[SSE] Cleaning up stream for run:", runId);
      source.close();
      setState(INITIAL_STATE); // reset so next run starts clean
    };
  }, [runId, isRunning]);

  return state;
}
