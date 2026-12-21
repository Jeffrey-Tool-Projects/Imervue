"""Hold a tool key to borrow that tool; let go to get the previous one back.

A tap on a tool key picks the tool as before. Holding the key for
:data:`HOLD_MS` or longer — say E while drawing with the brush — makes the
pick temporary: releasing the key returns to the tool that was active before.
Qt-free; the Tools menu feeds it key presses and releases.
"""
from __future__ import annotations

# A key held at least this long (milliseconds) is a borrow, not a pick.
HOLD_MS = 250


class SpringTool:
    """Remembers the tool to return to while a tool key is held."""

    def __init__(self) -> None:
        self._tool: str | None = None
        self._previous: str | None = None
        self._since = 0.0

    @property
    def armed(self) -> bool:
        """True while a tool picked from the keyboard may still be borrowed."""
        return self._tool is not None

    def picked(self, tool: str, previous: str, now_ms: float) -> None:
        """A tool key picked *tool* over *previous* at *now_ms*.

        The key's auto-repeat picks the same tool again; that keeps the
        first press's time and previous tool.
        """
        if tool == self._tool:
            return
        if tool == previous:
            self.clear()
            return
        self._tool, self._previous, self._since = tool, previous, float(now_ms)

    def released(self, tool: str | None, now_ms: float) -> str | None:
        """The key of *tool* went up: the tool to return to, or ``None`` to stay."""
        if self._tool is None or tool != self._tool:
            return None
        previous = self._previous
        held = float(now_ms) - self._since >= HOLD_MS
        self.clear()
        return previous if held else None

    def clear(self) -> None:
        """Forget the borrow (a tool picked another way, focus lost)."""
        self._tool = None
        self._previous = None
        self._since = 0.0
