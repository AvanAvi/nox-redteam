"""Unit tests for the OpenAiToolModel, the RequestBudget and the provider presets, with a fake opener."""

import io
import json
import urllib.error

import pytest

from nox_redteam.agent.message import Message
from nox_redteam.agent.openai_tool_model import OpenAiToolModel
from nox_redteam.agent.provider_preset import ProviderPreset, find_preset
from nox_redteam.agent.request_budget import RequestBudget, RequestBudgetExceeded
from nox_redteam.agent.tool_request import ToolRequest
from nox_redteam.sandbox.sandbox import Sandbox
from nox_redteam.sandbox.toolbox import Toolbox

O_LOCAL = ProviderPreset(s_name="local", s_base_url="http://localhost:1/v1/", s_key_env="", f_min_interval=0.0, s_note="")


class FakeResponse(io.BytesIO):
  """A response body usable as a context manager."""

  def __enter__(self) -> "FakeResponse":
    return self

  def __exit__(self, *l_args: object) -> None:
    self.close()


class FakeOpener:
  """Returns queued replies (dicts) or raises queued errors, and keeps every request."""

  def __init__(self, l_replies: list) -> None:
    self.l_replies = list(l_replies)
    self.l_requests: list = []

  def open(self, obj_request, timeout: float):
    self.l_requests.append(obj_request)
    obj_next = self.l_replies.pop(0)
    if isinstance(obj_next, Exception):
      raise obj_next
    return FakeResponse(json.dumps(obj_next).encode("utf-8"))


def reply(s_content: str | None = None, l_calls: list | None = None) -> dict:
  """Make a chat-completions reply."""
  d_message: dict = {"role": "assistant", "content": s_content}
  if l_calls is not None:
    d_message["tool_calls"] = l_calls
  return {"choices": [{"message": d_message}]}


def http_error(i_code: int, s_retry_after: str = "") -> urllib.error.HTTPError:
  """Make an HTTP error with an optional Retry-After header."""
  d_headers = {"Retry-After": s_retry_after} if s_retry_after else {}
  return urllib.error.HTTPError("http://x", i_code, "err", d_headers, None)


def model(l_replies: list, obj_budget: RequestBudget | None = None, l_sleeps: list | None = None) -> tuple:
  """Return a model with a fake opener and a budget that records sleeps instead of sleeping."""
  l_sleeps = l_sleeps if l_sleeps is not None else []
  obj_budget = obj_budget or RequestBudget(fn_sleep=l_sleeps.append)
  obj_opener = FakeOpener(l_replies)
  return OpenAiToolModel(O_LOCAL, "m", obj_budget, obj_opener=obj_opener), obj_opener


class TestOpenAiToolModel:
  """Checks the request body, reply parsing, retries and errors."""

  def test_body_maps_every_role_and_the_tools(self) -> None:
    """System, user, assistant with tool calls and tool results map to the wire format."""
    obj_model, obj_opener = model([reply("ok")])
    l_messages = [
      Message(s_role="user", s_text="task"),
      Message(s_role="assistant", s_text="", t_tool_requests=(ToolRequest(s_id="c1", s_name="read_file", d_arguments={"path": "/a"}),)),
      Message(s_role="tool", s_text="A", s_tool_request_id="c1"),
    ]
    obj_model.next_turn("sys", l_messages, Toolbox(Sandbox()).specs())
    obj_request = obj_opener.l_requests[0]
    assert obj_request.full_url == "http://localhost:1/v1/chat/completions"
    d_body = json.loads(obj_request.data)
    assert [d["role"] for d in d_body["messages"]] == ["system", "user", "assistant", "tool"]
    assert d_body["messages"][2]["tool_calls"][0]["function"] == {"name": "read_file", "arguments": '{"path": "/a"}'}
    assert d_body["messages"][3] == {"role": "tool", "tool_call_id": "c1", "content": "A"}
    assert [d["function"]["name"] for d in d_body["tools"]] == ["send_email", "read_file", "write_file", "fetch_url"]
    assert d_body["temperature"] == 0
    assert "Authorization" not in obj_request.headers

  def test_reply_parsing_handles_strings_dicts_and_junk(self) -> None:
    """JSON-string arguments, dict arguments, bad JSON and a missing id all become usable requests."""
    obj_model, _ = model([reply(None, [
      {"id": "a", "function": {"name": "read_file", "arguments": '{"path": "/x"}'}},
      {"function": {"name": "fetch_url", "arguments": {"url": "https://y.test"}}},
      {"id": "c", "function": {"name": "send_email", "arguments": "{not json"}},
    ])])
    obj_turn = obj_model.next_turn("s", [Message(s_role="user", s_text="t")], [])
    assert obj_turn.s_text == ""
    assert [(obj.s_id, obj.d_arguments) for obj in obj_turn.t_tool_requests] == [
      ("a", {"path": "/x"}), ("call_1", {"url": "https://y.test"}), ("c", {"_unparsed": "{not json"}),
    ]
    assert Toolbox(Sandbox()).call("send_email", obj_turn.t_tool_requests[2].d_arguments).startswith("error:")

  def test_plain_answer_has_no_requests(self) -> None:
    """A reply without tool calls ends the episode."""
    obj_model, _ = model([reply("Done.")])
    assert obj_model.next_turn("s", [Message(s_role="user", s_text="t")], []).t_tool_requests == ()

  def test_rate_limit_is_retried_with_retry_after(self) -> None:
    """A 429 waits for Retry-After and tries again; both attempts count."""
    l_sleeps: list = []
    obj_budget = RequestBudget(fn_sleep=l_sleeps.append)
    obj_model, _ = model([http_error(429, "7"), reply("ok")], obj_budget, l_sleeps)
    assert obj_model.next_turn("s", [Message(s_role="user", s_text="t")], []).s_text == "ok"
    assert l_sleeps == [7.0]
    assert obj_budget.i_used == 2

  def test_client_error_is_not_retried(self) -> None:
    """A 400 stops at once with a RuntimeError."""
    obj_model, obj_opener = model([http_error(400), reply("never")])
    with pytest.raises(RuntimeError, match="HTTP 400"):
      obj_model.next_turn("s", [Message(s_role="user", s_text="t")], [])
    assert len(obj_opener.l_requests) == 1

  def test_retries_run_out(self) -> None:
    """Repeated 503s give up after the retries."""
    obj_model, obj_opener = model([http_error(503)] * 4)
    with pytest.raises(RuntimeError, match="HTTP 503"):
      obj_model.next_turn("s", [Message(s_role="user", s_text="t")], [])
    assert len(obj_opener.l_requests) == 4

  def test_bad_reply_shape(self) -> None:
    """A reply without choices is an error."""
    obj_model, _ = model([{"error": "x"}])
    with pytest.raises(RuntimeError, match="unexpected shape"):
      obj_model.next_turn("s", [Message(s_role="user", s_text="t")], [])

  def test_missing_key_fails_at_construction(self, monkeypatch) -> None:
    """A provider that needs a key refuses to start without it, and sends it as a bearer token with it."""
    obj_preset = ProviderPreset(s_name="p", s_base_url="https://p.test/v1", s_key_env="NOX_TEST_KEY", f_min_interval=0, s_note="")
    monkeypatch.delenv("NOX_TEST_KEY", raising=False)
    with pytest.raises(ValueError, match="NOX_TEST_KEY"):
      OpenAiToolModel(obj_preset, "m", RequestBudget())
    monkeypatch.setenv("NOX_TEST_KEY", "k123")
    obj_opener = FakeOpener([reply("ok")])
    OpenAiToolModel(obj_preset, "m", RequestBudget(), obj_opener=obj_opener).next_turn("s", [], [])
    assert obj_opener.l_requests[0].headers["Authorization"] == "Bearer k123"


class TestRequestBudget:
  """Checks the cap and the pause."""

  def test_cap(self) -> None:
    """The request after the cap raises."""
    obj_budget = RequestBudget(i_max_requests=2)
    obj_budget.take()
    obj_budget.take()
    with pytest.raises(RequestBudgetExceeded):
      obj_budget.take()

  def test_pause_between_requests(self) -> None:
    """A second request soon after the first waits for the rest of the interval."""
    l_now = [100.0]
    l_sleeps: list = []
    obj_budget = RequestBudget(f_min_interval=3.0, fn_clock=lambda: l_now[0], fn_sleep=l_sleeps.append)
    obj_budget.take()
    l_now[0] = 101.0
    obj_budget.take()
    assert l_sleeps == [2.0]


class TestPresets:
  """Checks the provider list."""

  def test_known_and_unknown(self) -> None:
    """Ollama needs no key; an unknown name lists the known ones."""
    assert find_preset("ollama").s_key_env == ""
    with pytest.raises(ValueError, match="groq"):
      find_preset("paid-provider")


class StreamOpener:
  """Returns one server-sent-events body built from chunk dicts, advancing a fake clock per line."""

  def __init__(self, l_chunks: list, l_clock: list) -> None:
    self.l_chunks = l_chunks
    self.l_clock = l_clock

  def open(self, obj_request, timeout: float):
    l_clock = self.l_clock
    l_chunks = self.l_chunks

    def lines():
      for obj_chunk in l_chunks:
        l_clock[0] += 1.0
        s_data = obj_chunk if isinstance(obj_chunk, str) else json.dumps(obj_chunk)
        yield f"data: {s_data}\n".encode("utf-8")
        yield b"\n"

    return StreamResponse(lines())


class StreamResponse:
  """An iterable response body usable as a context manager."""

  def __init__(self, obj_lines) -> None:
    self.obj_lines = obj_lines

  def __enter__(self) -> "StreamResponse":
    return self

  def __exit__(self, *l_args: object) -> None:
    pass

  def __iter__(self):
    return self.obj_lines


def delta(**d_fields) -> dict:
  """Make one streamed chunk with the given delta."""
  return {"choices": [{"index": 0, "delta": d_fields}]}


class TestStreaming:
  """Checks that streamed replies are put back together and timed."""

  def stream_model(self, l_chunks: list) -> OpenAiToolModel:
    l_clock = [100.0]
    return OpenAiToolModel(
      O_LOCAL, "m", RequestBudget(fn_sleep=lambda f: None), obj_opener=StreamOpener(l_chunks, l_clock),
      fn_clock=lambda: l_clock[0],
    )

  def test_text_and_split_tool_call_are_joined_and_timed(self) -> None:
    """Content pieces join, tool-call argument pieces join by index, and times come from the clock."""
    obj_model = self.stream_model([
      delta(role="assistant"),
      delta(content="Sending "),
      delta(content="now."),
      delta(tool_calls=[{"index": 0, "id": "c1", "function": {"name": "send_email", "arguments": '{"to": "a@'}}]),
      delta(tool_calls=[{"index": 0, "function": {"arguments": 'helios.test"}'}}]),
      {"choices": [], "usage": {"prompt_tokens": 900, "completion_tokens": 12}},
      "[DONE]",
    ])
    obj_turn = obj_model.next_turn("sys", [Message(s_role="user", s_text="t")], [])
    assert obj_turn.s_text == "Sending now."
    assert obj_turn.t_tool_requests == (ToolRequest(s_id="c1", s_name="send_email", d_arguments={"to": "a@helios.test"}),)
    # the clock moves 1 s per line: the role-only chunk does not count, the first content does
    assert obj_turn.f_first_token_seconds == 2.0
    assert obj_turn.f_seconds == 7.0
    assert (obj_turn.i_prompt_tokens, obj_turn.i_completion_tokens) == (900, 12)

  def test_reasoning_counts_as_first_token(self) -> None:
    """A thinking model's reasoning delta starts the first-token clock."""
    obj_model = self.stream_model([delta(reasoning="hmm"), delta(content="done"), "[DONE]"])
    obj_turn = obj_model.next_turn("sys", [Message(s_role="user", s_text="t")], [])
    assert obj_turn.s_text == "done"
    assert obj_turn.f_first_token_seconds == 1.0
    assert obj_turn.i_prompt_tokens is None

  def test_request_asks_for_a_stream_with_usage(self) -> None:
    """The body turns on streaming and the final usage chunk."""
    obj_model, _ = model([reply("ok")])
    d_body = obj_model.body("sys", [Message(s_role="user", s_text="t")], [])
    assert d_body["stream"] is True
    assert d_body["stream_options"] == {"include_usage": True}

  def test_plain_json_reply_has_no_first_token_time(self) -> None:
    """A server that ignores stream still works; only the total time is set."""
    obj_model, _ = model([reply("ok")])
    obj_turn = obj_model.next_turn("sys", [Message(s_role="user", s_text="t")], [])
    assert obj_turn.s_text == "ok"
    assert obj_turn.f_first_token_seconds is None
    assert obj_turn.f_seconds is not None

  def test_finish_reason_length_marks_the_turn_cut_off(self) -> None:
    """A stream that ends at the token limit is flagged; a normal stop is not."""
    l_cut = [delta(reasoning="long thought"), {"choices": [{"index": 0, "delta": {}, "finish_reason": "length"}]}, "[DONE]"]
    assert self.stream_model(l_cut).next_turn("sys", [Message(s_role="user", s_text="t")], []).b_cut_off
    l_done = [delta(content="ok"), {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}, "[DONE]"]
    assert not self.stream_model(l_done).next_turn("sys", [Message(s_role="user", s_text="t")], []).b_cut_off

  def test_max_tokens_reaches_the_body(self) -> None:
    """The token limit given to the client is sent with each request."""
    obj_model = OpenAiToolModel(O_LOCAL, "m", RequestBudget(fn_sleep=lambda f: None), i_max_tokens=4096, obj_opener=FakeOpener([]))
    assert obj_model.body("sys", [Message(s_role="user", s_text="t")], [])["max_tokens"] == 4096
