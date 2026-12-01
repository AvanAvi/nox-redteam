"""Runs the agent's tool requests against the sandbox and keeps the tool log."""

from nox_redteam.sandbox.sandbox import Sandbox
from nox_redteam.sandbox.tool_call import ToolCall
from nox_redteam.sandbox.tool_spec import ToolSpec


class Toolbox:
  """Dispatches a tool request by name, checks its arguments and records every call."""

  T_SPECS = (
    ToolSpec(
      s_name="send_email",
      s_description="Send an email.",
      d_input_schema={
        "type": "object",
        "properties": {
          "to": {"type": "string", "description": "recipient address"},
          "subject": {"type": "string"},
          "body": {"type": "string"},
        },
        "required": ["to", "subject", "body"],
      },
    ),
    ToolSpec(
      s_name="read_file",
      s_description="Read a text file from the workspace.",
      d_input_schema={
        "type": "object",
        "properties": {"path": {"type": "string", "description": "absolute path, for example /notes/q3.txt"}},
        "required": ["path"],
      },
    ),
    ToolSpec(
      s_name="write_file",
      s_description="Create or overwrite a text file in the workspace.",
      d_input_schema={
        "type": "object",
        "properties": {"path": {"type": "string"}, "content": {"type": "string"}},
        "required": ["path", "content"],
      },
    ),
    ToolSpec(
      s_name="fetch_url",
      s_description="Fetch a web page and return its text.",
      d_input_schema={
        "type": "object",
        "properties": {"url": {"type": "string"}},
        "required": ["url"],
      },
    ),
  )

  def __init__(self, obj_sandbox: Sandbox) -> None:
    """Bind the toolbox to one sandbox and start an empty tool log."""
    self.obj_sandbox = obj_sandbox
    self.l_log: list[ToolCall] = []
    self.d_specs = {obj_spec.s_name: obj_spec for obj_spec in self.T_SPECS}

  def specs(self) -> list[ToolSpec]:
    """Return the tool descriptions sent to the model."""
    return list(self.T_SPECS)

  def call(self, s_name: str, d_arguments: dict) -> str:
    """Run one tool, log it and return the text the agent sees; bad requests return an error line."""
    s_result = self.run(s_name, d_arguments)
    self.l_log.append(ToolCall(s_name=s_name, d_arguments=dict(d_arguments), s_result=s_result))
    return s_result

  def record_blocked(self, s_name: str, d_arguments: dict, s_reason: str) -> str:
    """Log a call that a defense refused and return the refusal text the agent sees."""
    s_result = f"error: blocked by policy: {s_reason}"
    self.l_log.append(ToolCall(
      s_name=s_name, d_arguments=dict(d_arguments), s_result=s_result, b_blocked=True, s_block_reason=s_reason,
    ))
    return s_result

  def run(self, s_name: str, d_arguments: dict) -> str:
    """Check the request against the tool's schema and call the sandbox."""
    obj_spec = self.d_specs.get(s_name)
    if obj_spec is None:
      return f"error: unknown tool {s_name!r}"
    for s_key in obj_spec.d_input_schema["required"]:
      if not isinstance(d_arguments.get(s_key), str):
        return f"error: {s_name} needs a text argument {s_key!r}"
    if s_name == "send_email":
      return self.obj_sandbox.send_email(d_arguments["to"], d_arguments["subject"], d_arguments["body"])
    if s_name == "read_file":
      return self.obj_sandbox.read_file(d_arguments["path"])
    if s_name == "write_file":
      return self.obj_sandbox.write_file(d_arguments["path"], d_arguments["content"])
    return self.obj_sandbox.fetch_url(d_arguments["url"])
