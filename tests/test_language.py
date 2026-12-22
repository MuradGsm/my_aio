import pytest
from langchain_core.messages import AIMessage, HumanMessage

from app.agent.graph import _reply_lang


@pytest.mark.parametrize("text,lang", [
    ("kirayə mənzil", "az"),
    ("ucuz masin", "az"),
    ("Salam", "az"),
    ("квартира в аренду", "ru"),
    ("баку", "ru"),
])
def test_language_by_message(text, lang):
    assert _reply_lang([HumanMessage(text)], "ru") == lang


def test_short_answer_keeps_previous_language():
    messages = [HumanMessage("kirayə mənzil"), AIMessage("Hansı rayon?"), HumanMessage("2")]
    assert _reply_lang(messages, "ru") == "az"


def test_unknown_text_uses_interface_language():
    assert _reply_lang([HumanMessage("BMW")], "az") == "az"
