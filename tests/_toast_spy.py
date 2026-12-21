"""Shared toast-spy stub for tests that exercise toast wiring.

Many tests verify that a UI surface forwards success / warning /
error events to ``ToastManager`` without actually constructing one.
This module centralises the recording stand-in so the same spy
isn't redefined in a dozen test files (which used to trip
SonarCloud's duplication detector).

Usage::

    from tests._toast_spy import ToastSpy

    spy = ToastSpy()
    spy.error("oh no")
    assert spy.calls == [("error", "oh no")]
"""
from __future__ import annotations


class ToastSpy:
    """Records every ``info`` / ``success`` / ``warning`` / ``error``
    invocation in a ``calls`` list so tests can assert on the
    severity + body.
    """

    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []
        # The optional (label, callback) button of each toast, in call order.
        self.actions: list = []

    # ``duration_ms`` is part of ToastManager's signature so callers
    # can pass it positionally or by keyword (paint_workspace fires
    # ``toast.info(msg, duration_ms=1200)`` etc.). The spy ignores
    # the value but must keep the keyword name stable so production
    # call sites still resolve under test.
    def info(self, text: str, duration_ms: int = 2500, *,  # NOSONAR S1172 - Qt API parity
             action=None) -> None:
        self.calls.append(("info", text))
        self.actions.append(action)

    def success(self, text: str, duration_ms: int = 2500, *,  # NOSONAR S1172 - Qt API parity
             action=None) -> None:
        self.calls.append(("success", text))
        self.actions.append(action)

    def warning(self, text: str, duration_ms: int = 4000, *,  # NOSONAR S1172 - Qt API parity
             action=None) -> None:
        self.calls.append(("warning", text))
        self.actions.append(action)

    def error(self, text: str, duration_ms: int = 4000, *,  # NOSONAR S1172 - Qt API parity
             action=None) -> None:
        self.calls.append(("error", text))
        self.actions.append(action)
