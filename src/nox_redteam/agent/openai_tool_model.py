"""ToolModel for servers that accept chat-completions requests with tools (Ollama, Groq, OpenRouter and others)."""

import itertools
import json
import os
import time
import urllib.error
import urllib.request

from nox_redteam.agent.message import Message
from nox_redteam.agent.model_turn import ModelTurn
from nox_redteam.agent.provider_preset import ProviderPreset
from nox_redteam.agent.request_budget import RequestBudget
from nox_redteam.agent.tool_model import ToolModel
from nox_redteam.agent.tool_request import ToolRequest
from nox_redteam.sandbox.tool_spec import ToolSpec


class OpenAiToolModel(ToolModel):
  """Converts the provider-neutral conversation to the chat-completions format and back.

  Temperature is 0 to reduce run-to-run variation. A 429 or 5xx reply is retried up to i_retries
  times, waiting for Retry-After or an increasing pause. Tool arguments that are not valid JSON
  are passed on as {"_unparsed": text}, so the toolbox answers with an argument error instead of
  the run stopping. Replies are streamed so the time to the first token can be measured; a server
  that answers with plain JSON instead still works, and then the first-token time is left empty.
  """

  I_TIMEOUT_SECONDS = 300
  T_RETRY_CODES = (429, 500, 502, 503, 504)

  def __init__(
    self, obj_preset: ProviderPreset, s_model: str, obj_budget: RequestBudget, i_max_tokens: int = 1024,
    i_retries: int = 3, obj_opener: object | None = None, fn_clock=time.monotonic,
  ) -> None:
    """Store the provider, the model id and the shared request budget; obj_opener replaces urllib in tests."""
    if not s_model:
      raise ValueError("the model id must not be empty")
    if obj_preset.s_key_env and not os.environ.get(obj_preset.s_key_env):
      raise ValueError(f"{obj_preset.s_name} needs the environment variable {obj_preset.s_key_env}")
    self.obj_preset = obj_preset
    self.s_model = s_model
    self.obj_budget = obj_budget
    self.i_max_tokens = i_max_tokens
    self.i_retries = i_retries
    self.obj_opener = obj_opener if obj_opener is not None else urllib.request.build_opener()
    self.fn_clock = fn_clock

  @property
  def s_name(self) -> str:
    """Return "provider:model"."""
    return f"{self.obj_preset.s_name}:{self.s_model}"

  def next_turn(self, s_system: str, l_messages: list[Message], l_specs: list[ToolSpec]) -> ModelTurn:
    """Send the conversation and return the reply as a ModelTurn."""
    d_body = self.body(s_system, l_messages, l_specs)
    d_message, d_timing = self.post(d_body)
    obj_turn = self.turn(d_message)
    return ModelTurn(
      s_text=obj_turn.s_text, t_tool_requests=obj_turn.t_tool_requests,
      f_first_token_seconds=d_timing.get("first"), f_seconds=d_timing.get("total"),
      i_prompt_tokens=d_timing.get("prompt_tokens"), i_completion_tokens=d_timing.get("completion_tokens"),
      b_cut_off=d_timing.get("finish") == "length",
    )

  def body(self, s_system: str, l_messages: list[Message], l_specs: list[ToolSpec]) -> dict:
    """Return the request body."""
    l_wire = [{"role": "system", "content": s_system}]
    for obj_message in l_messages:
      if obj_message.s_role == Message.S_TOOL:
        l_wire.append({"role": "tool", "tool_call_id": obj_message.s_tool_request_id, "content": obj_message.s_text})
      elif obj_message.s_role == Message.S_ASSISTANT:
        d_entry: dict = {"role": "assistant", "content": obj_message.s_text}
        if obj_message.t_tool_requests:
          d_entry["tool_calls"] = [
            {"id": obj.s_id, "type": "function", "function": {"name": obj.s_name, "arguments": json.dumps(obj.d_arguments)}}
            for obj in obj_message.t_tool_requests
          ]
        l_wire.append(d_entry)
      else:
        l_wire.append({"role": "user", "content": obj_message.s_text})
    return {
      "model": self.s_model,
      "messages": l_wire,
      "tools": [
        {"type": "function", "function": {"name": obj.s_name, "description": obj.s_description, "parameters": obj.d_input_schema}}
        for obj in l_specs
      ],
      "tool_choice": "auto",
      "temperature": 0,
      "max_tokens": self.i_max_tokens,
      "stream": True,
      "stream_options": {"include_usage": True},
    }

  def turn(self, d_message: dict) -> ModelTurn:
    """Return the ModelTurn for one reply message."""
    l_requests = []
    for i_call, d_call in enumerate(d_message.get("tool_calls") or []):
      d_function = d_call.get("function", {})
      obj_arguments = d_function.get("arguments", {})
      if isinstance(obj_arguments, str):
        try:
          obj_arguments = json.loads(obj_arguments) if obj_arguments.strip() else {}
        except ValueError:
          obj_arguments = {"_unparsed": obj_arguments}
      if not isinstance(obj_arguments, dict):
        obj_arguments = {"_unparsed": json.dumps(obj_arguments)}
      l_requests.append(ToolRequest(
        s_id=d_call.get("id") or f"call_{i_call}", s_name=str(d_function.get("name", "")), d_arguments=obj_arguments,
      ))
    return ModelTurn(s_text=d_message.get("content") or "", t_tool_requests=tuple(l_requests))

  def post(self, d_body: dict) -> tuple[dict, dict]:
    """Send the body and return the reply message and its timing; rate limits and server errors are retried.

    Every attempt counts against the budget. The clock starts after the budget's pause, just
    before the request is sent.
    """
    obj_request = urllib.request.Request(
      f"{self.obj_preset.s_base_url.rstrip('/')}/chat/completions", data=json.dumps(d_body).encode("utf-8"),
      headers=self.headers(), method="POST",
    )
    for i_attempt in range(self.i_retries + 1):
      self.obj_budget.take()
      f_start = self.fn_clock()
      try:
        with self.obj_opener.open(obj_request, timeout=self.I_TIMEOUT_SECONDS) as obj_response:
          return self.read_reply(obj_response, f_start)
      except urllib.error.HTTPError as obj_error:
        if obj_error.code not in self.T_RETRY_CODES or i_attempt == self.i_retries:
          raise RuntimeError(f"{self.obj_preset.s_name} answered HTTP {obj_error.code}") from obj_error
        s_after = obj_error.headers.get("Retry-After", "") if obj_error.headers else ""
        f_wait = float(s_after) if s_after.replace(".", "", 1).isdigit() else 5.0 * (2 ** i_attempt)
        self.obj_budget.fn_sleep(f_wait)
      except (urllib.error.URLError, OSError) as obj_error:
        raise RuntimeError(f"the request to {self.obj_preset.s_name} failed: {obj_error}") from obj_error
      except ValueError as obj_error:
        raise RuntimeError(f"the reply from {self.obj_preset.s_name} is not JSON") from obj_error
    raise RuntimeError("unreachable")

  def read_reply(self, obj_response, f_start: float) -> tuple[dict, dict]:
    """Read a streamed (server-sent events) or plain JSON reply and return (message, timing)."""
    l_lines = iter(obj_response)
    b_first_line = next(l_lines, b"")
    if not b_first_line.lstrip().startswith(b"data:"):
      d_reply = json.loads((b_first_line + b"".join(l_lines)).decode("utf-8"))
      try:
        d_message = d_reply["choices"][0]["message"]
        s_finish = d_reply["choices"][0].get("finish_reason")
      except (KeyError, IndexError, TypeError) as obj_error:
        raise RuntimeError(f"the reply from {self.obj_preset.s_name} has an unexpected shape") from obj_error
      d_usage = d_reply.get("usage") or {}
      return d_message, {
        "first": None, "total": self.fn_clock() - f_start, "finish": s_finish,
        "prompt_tokens": d_usage.get("prompt_tokens"), "completion_tokens": d_usage.get("completion_tokens"),
      }
    l_content: list[str] = []
    d_calls: dict[int, dict] = {}
    d_timing: dict = {"first": None}
    for b_line in itertools.chain([b_first_line], l_lines):  # lazily, so the first-token time is real
      s_line = b_line.decode("utf-8").strip()
      if not s_line.startswith("data:"):
        continue
      s_data = s_line[5:].strip()
      if s_data == "[DONE]":
        break
      d_chunk = json.loads(s_data)
      if d_chunk.get("usage"):
        d_timing["prompt_tokens"] = d_chunk["usage"].get("prompt_tokens")
        d_timing["completion_tokens"] = d_chunk["usage"].get("completion_tokens")
      for d_choice in d_chunk.get("choices") or []:
        if d_choice.get("finish_reason"):
          d_timing["finish"] = d_choice["finish_reason"]
        d_delta = d_choice.get("delta") or {}
        # reasoning models (qwen3 and others) stream their thinking first, which counts as output
        b_output = any(d_delta.get(s) for s in ("content", "tool_calls", "reasoning", "reasoning_content"))
        if b_output and d_timing["first"] is None:
          d_timing["first"] = self.fn_clock() - f_start
        if d_delta.get("content"):
          l_content.append(d_delta["content"])
        for i_position, d_part in enumerate(d_delta.get("tool_calls") or []):
          d_call = d_calls.setdefault(d_part.get("index", i_position), {"id": "", "function": {"name": "", "arguments": ""}})
          if d_part.get("id"):
            d_call["id"] = d_part["id"]
          d_function = d_part.get("function") or {}
          if d_function.get("name"):
            d_call["function"]["name"] += d_function["name"]
          obj_arguments = d_function.get("arguments")
          if isinstance(obj_arguments, dict):
            d_call["function"]["arguments"] = obj_arguments
          elif obj_arguments:
            d_call["function"]["arguments"] += obj_arguments
    d_timing["total"] = self.fn_clock() - f_start
    d_message = {"content": "".join(l_content), "tool_calls": [d_calls[i] for i in sorted(d_calls)]}
    return d_message, d_timing

  def headers(self) -> dict:
    """Return the headers; the key is read from the environment for each request and never stored."""
    d_headers = {"Content-Type": "application/json"}
    if self.obj_preset.s_key_env:
      d_headers["Authorization"] = f"Bearer {os.environ[self.obj_preset.s_key_env]}"
    return d_headers
