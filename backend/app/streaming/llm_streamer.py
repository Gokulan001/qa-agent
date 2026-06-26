# =============================================================================
# LLM THINKING STREAM — KEPT FOR FUTURE REFERENCE, NOT IN USE
#
# Status: commented out
# Reason: Anthropic API returns 400 when thinking + forced tool_choice are
#         combined ("Thinking may not be enabled when tool_choice forces tool use").
#         The LangChain wrapper silently drops tool_choice to avoid this, making
#         tool calls unreliable. The raw SDK hits the 400 directly.
#
# How to re-enable when API supports it:
# 1. Uncomment this file
# 2. In planner.py, failure_analyzer.py, reporter.py — uncomment the
#    stream_and_invoke blocks and remove the direct invoke() calls
# 3. Change node functions back to `async def`
# =============================================================================

# import json
# import os
# from datetime import datetime
#
# import anthropic
# from langchain_core.messages import BaseMessage
#
# from app.streaming.event_bus import publish
#
#
# def _to_anthropic_messages(messages: list[BaseMessage]) -> tuple[str, list[dict]]:
#     system = ""
#     formatted = []
#     for msg in messages:
#         name = msg.__class__.__name__
#         if name == "SystemMessage":
#             system = msg.content
#         elif name == "HumanMessage":
#             formatted.append({"role": "user", "content": msg.content})
#         elif name == "AIMessage":
#             formatted.append({"role": "assistant", "content": msg.content})
#     return system, formatted
#
#
# async def stream_and_invoke(
#     run_id: str,
#     node_name: str,
#     messages: list[BaseMessage],
#     schema_class,
#     system_prompt: str | None = None,
# ) -> tuple:
#     """
#     Single Anthropic API call using the raw SDK.
#     Streams thinking tokens live, collects tool_use input_json_delta fragments,
#     returns (parsed Pydantic object, full thinking text).
#
#     NOTE: Requires Anthropic to support thinking + forced tool_choice together.
#     Currently blocked by API limitation (400 error).
#     """
#     client = anthropic.AsyncAnthropic(
#         api_key=os.getenv("ANTHROPIC_API_KEY"),
#         base_url=os.getenv("ANTHROPIC_BASE_URL"),
#     )
#
#     system, anthropic_messages = _to_anthropic_messages(messages)
#     schema_json = schema_class.model_json_schema()
#     tool_input_parts: list[str] = []
#     thinking_text = ""
#
#     print(f"[Thinking] Starting stream for node: {node_name}")
#
#     async with client.messages.stream(
#         model=os.getenv("LLM_MODEL", "claude-haiku-4-5"),
#         max_tokens=8000,
#         temperature=1,
#         thinking={"type": "enabled", "budget_tokens": 3000},
#         tools=[{
#             "name": schema_class.__name__,
#             "description": schema_class.__doc__ or "",
#             "input_schema": schema_json,
#         }],
#         tool_choice={"type": "tool", "name": schema_class.__name__},
#         system=system,
#         messages=anthropic_messages,
#     ) as stream:
#         async for event in stream:
#             if event.type == "content_block_delta":
#                 delta = event.delta
#                 if delta.type == "thinking_delta":
#                     token = delta.thinking
#                     if token:
#                         thinking_text += token
#                         publish(run_id, {"type": "llm_token", "node": node_name, "token": token})
#                 elif delta.type == "input_json_delta":
#                     tool_input_parts.append(delta.partial_json)
#
#     full_json = "".join(tool_input_parts)
#     tool_input = json.loads(full_json)
#     for ts_field in ("generated_at", "created_at"):
#         if ts_field not in tool_input:
#             tool_input[ts_field] = datetime.now()
#     return schema_class(**tool_input), thinking_text
