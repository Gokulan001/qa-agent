"use client";

import { useQueryClient } from "@tanstack/react-query";
import { KeyRound } from "lucide-react";
import { useState, useSyncExternalStore } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { getApiKey, setApiKey, subscribeApiKey } from "@/config/apiKey";
import { useUseMocks } from "@/hooks/useUseMocks";
import { cn } from "@/lib/utils";

/** Lets the user enter the backend's API key. Only shown in Live mode; mock data needs no key. */
export function ApiKeyButton() {
  const qc = useQueryClient();
  const useMocks = useUseMocks();
  const hasKey = useSyncExternalStore(subscribeApiKey, () => getApiKey() !== null, () => false);
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState("");

  if (useMocks) return null;

  const save = (value: string | null) => {
    setApiKey(value);
    setDraft("");
    setOpen(false);
    void qc.invalidateQueries();
    toast.success(value ? "API key saved in this browser" : "API key removed");
  };

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <button
          type="button"
          aria-label="API key"
          title={hasKey ? "API key set" : "API key needed"}
          className={cn(
            "relative flex size-7 items-center justify-center rounded-lg bg-white/[0.03] ring-1 ring-white/5 transition-colors hover:text-foreground",
            hasKey ? "text-pass" : "text-fail",
          )}
        >
          <KeyRound className="size-3.5" />
        </button>
      </DialogTrigger>
      <DialogContent className="glass-strong border-white/10 sm:max-w-md">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (draft.trim()) save(draft.trim());
          }}
          className="space-y-4"
        >
          <DialogHeader>
            <DialogTitle>API key</DialogTitle>
            <DialogDescription>
              The live backend only answers requests that carry its key. It is kept in this browser only and sent in a
              request header.
            </DialogDescription>
          </DialogHeader>
          <Input
            type="password"
            autoComplete="off"
            placeholder={hasKey ? "A key is saved. Enter a new one to replace it." : "Paste the key"}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
          />
          <DialogFooter>
            {hasKey ? (
              <Button type="button" variant="ghost" onClick={() => save(null)}>
                Remove key
              </Button>
            ) : null}
            <Button type="submit" disabled={!draft.trim()}>
              Save
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
