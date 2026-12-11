# -*- coding: utf-8 -*-
from angela_public.tools import ToolBox, take_tool_call


def test_tool_time():
    assert ":" in ToolBox().run("time")


def test_take_tool_call():
    clean, name, arg = take_tool_call("Сейчас гляну. [TOOL:time]")
    assert name == "time"
    assert clean == "Сейчас гляну."


def test_remember_tool(tmp_path):
    from angela_public.rag import RagStore
    tb = ToolBox(RagStore(tmp_path))
    assert tb.run("remember", "ночной город") == "запомнила"
    assert "ночной" in tb.run("search", "город")
