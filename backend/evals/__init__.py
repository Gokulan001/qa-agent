"""Eval harness bootstrap. Runs before anything else in `evals` is imported.

1. TRACING OFF BY DEFAULT. The app's .env enables LangSmith tracing (LANGCHAIN_TRACING_V2=true) and the
   app/judge modules call load_dotenv(), so a live eval run would otherwise upload every eval prompt and
   model output to LangSmith. That is an external-service side effect; opt in explicitly with EVAL_TRACING=1.
   (load_dotenv() never overrides variables that are already set, so setting them here wins.)
2. OFFLINE TIER NEEDS NO KEY. app/llm.py builds a ChatAnthropic client at import time and fails without an
   API key, which broke collection on a fresh clone. Load .env first (so a real key always wins), then fall back
   to a dummy key; any live call with the dummy key fails loudly as an `error` run, never as a model failure.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

if os.getenv("EVAL_TRACING") != "1":
    for _var in ("LANGCHAIN_TRACING_V2", "LANGSMITH_TRACING", "LANGCHAIN_TRACING"):
        os.environ[_var] = "false"

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
os.environ.setdefault("ANTHROPIC_API_KEY", "offline-dummy-key-evals-only")
