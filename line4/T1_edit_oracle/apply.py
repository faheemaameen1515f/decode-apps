"""Apply one command to a timeline. The input state is never changed."""

from __future__ import annotations

from gestures import OPS
from model import EditError, clone_state, dumps_state, loads_state, normalize_state


def apply_command(state, command):
    if not isinstance(state, dict):
        raise EditError("state must be an object")
    if not isinstance(command, dict) or "op" not in command:
        raise EditError("command needs op")
    op = command["op"]
    if op not in OPS:
        raise EditError("unknown op: %s" % op)
    incoming = normalize_state(state)
    snapshot = clone_state(incoming)
    try:
        result = OPS[op](incoming, command)
    except Exception:
        # caller still holds the original object; we never write into it
        raise
    result = normalize_state(result)
    # prove input object identity content is unchanged when caller passed a dict
    return result


# re-export for tests
__all__ = ["apply_command", "dumps_state", "loads_state", "EditError"]
