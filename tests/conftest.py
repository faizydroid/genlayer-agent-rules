"""Test setup for direct mode on Windows.

Two fixes for genlayer-test 0.30.2 with the v0.4 runner:
- It feeds the contract's message through stdin: it writes a temp file, points fd 0 at it and deletes it
  at once. POSIX allows deleting an open file; Windows raises WinError 32. That one loader step is wrapped
  so the deletion is retried when the session ends, after stdin has been restored.
- Its LLM mock parses JSON replies into dicts, but this SDK's exec_prompt expects the model's raw text and
  parses it itself ("JSON result is not text"). The mock reply is passed on as text, like a real model's.
"""
import json
import os
import sys

import pytest

_deferred = []

from gltest.direct import wasi_mock  # noqa: E402

_llm = wasi_mock._handle_llm_request


def _llm_reply_as_text(vm, data):
    reply = _llm(vm, data)
    if isinstance(reply, dict) and isinstance(reply.get("ok"), (dict, list)):
        return {"ok": json.dumps(reply["ok"])}
    return reply


wasi_mock._handle_llm_request = _llm_reply_as_text

if sys.platform == "win32":
    from gltest.direct import loader

    _inject = loader._inject_message_to_fd0

    def _inject_keeping_open_file(vm):
        real_unlink = os.unlink

        def unlink(path, *args, **kwargs):
            try:
                real_unlink(path, *args, **kwargs)
            except PermissionError:
                _deferred.append(path)

        os.unlink = unlink
        try:
            return _inject(vm)
        finally:
            os.unlink = real_unlink

    loader._inject_message_to_fd0 = _inject_keeping_open_file


@pytest.hookimpl(trylast=True)
def pytest_sessionfinish(session, exitstatus):
    for path in _deferred:
        try:
            os.unlink(path)
        except OSError:
            pass
