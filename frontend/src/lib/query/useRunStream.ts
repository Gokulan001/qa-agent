"use client";

import { useEffect, useState } from "react";

import { getUseMocks } from "@/config/dataSource";
import { apiFetch } from "@/lib/api/client";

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

interface StreamEvent {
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
}

export function useRunStream(runId: string, isRunning: boolean): RunStreamState {
  const [state, setState] = useState<RunStreamState>(INITIAL_STATE);

  useEffect(() => {
    if (!isRunning || getUseMocks()) return;

    const controller = new AbortController();

    const handle = (event: StreamEvent) => {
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
        controller.abort();
      }
    };

    // EventSource cannot send the API key header, so the stream is read with fetch instead.
    // The server sends "data: {json}" lines, with a blank line after each event.
    (async () => {
      try {
        const res = await apiFetch(`/runs/${runId}/stream`, {
          headers: { Accept: "text/event-stream" },
          signal: controller.signal,
        });
        if (!res.body) return;
        console.log("[SSE] Stream opened for run:", runId);

        const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
        let buffer = "";
        for (;;) {
          const { value, done } = await reader.read();
          if (done) break;
          buffer += value;
          let end = buffer.indexOf("\n\n");
          while (end !== -1) {
            const data = buffer
              .slice(0, end)
              .split("\n")
              .filter((line) => line.startsWith("data:"))
              .map((line) => line.slice(5).trimStart())
              .join("\n");
            buffer = buffer.slice(end + 2);
            if (data) handle(JSON.parse(data) as StreamEvent);
            end = buffer.indexOf("\n\n");
          }
        }
      } catch (error) {
        if (!controller.signal.aborted) console.warn("[SSE] Connection error:", error);
      }
    })();

    return () => {
      console.log("[SSE] Cleaning up stream for run:", runId);
      controller.abort();
      setState(INITIAL_STATE); // reset so next run starts clean
    };
  }, [runId, isRunning]);

  return state;
}
