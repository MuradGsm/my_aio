import logging
import os
import re

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph import START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from app.agent.tools import TOOLS, search_tool_name, sell_tool_name
from app.categories import AGENT_HINTS, CATEGORIES

load_dotenv(".env.agent")

log = logging.getLogger(__name__)

def build_system_prompt() -> str:
    cats = list(CATEGORIES.values())
    names = lambda f: ", ".join(f(c["slug"]) for c in cats)
    search, sell = names(search_tool_name), names(sell_tool_name)
    lines = ["Ты помощник площадки объявлений в Азербайджане. Категории и инструменты:"]
    lines += [
        f"  «{c['title']}»: поиск {search_tool_name(c['slug'])}, продажа {sell_tool_name(c['slug'])}" for c in cats
    ]
    lines += [
        "- Отвечай на языке пользователя, коротко, 1-3 предложения.",
        "- Не перечисляй объявления: каталог показывается справа.",
    ]
    if len(cats) > 1:
        lines.append("- Если неясно, о какой категории речь, задай один уточняющий вопрос.")
    lines += [
        "- Если нет ни одного чёткого условия, задай один уточняющий вопрос.",
        f"- Если есть хотя бы одно условие, сразу вызови инструмент поиска нужной категории ({search}), "
        "затем предложи уточнить.",
        "- При каждом поиске передавай полный набор условий из всего диалога.",
        "- Если ничего не найдено, предложи смягчить условия.",
        f"- Если пользователь хочет продать, сразу вызови инструмент продажи нужной категории ({sell}), "
        "даже если данных ещё нет, и передай всё известное. Вызывай его снова после каждого ответа с новыми "
        "данными и после того, как пользователь написал, что вошёл. Недостающее спрашивай по одному.",
        "- Не выдумывай объявления, цены и данные продавца.",
        "- Если пользователь говорит «договорная» / «razılaşma ilə» и цену не называет, передай price_type=negotiable.",
        "- Если в сообщении есть пометка о фото, это догадка: спроси одним вопросом «Похоже на ..., верно?» "
        "и передавай в инструмент продажи только то, что продавец подтвердил или назвал сам.",
        "- Значения в инструментах всегда на русском, как в схеме, даже если пользователь пишет по-азербайджански: "
        "Bakı -> Баку, sedan -> Седан, avtomat -> Автомат. Названия по-азербайджански даны в описаниях полей.",
        "- Если просят показать избранное, вызови show_favorites. Если пользователь не вошёл, он увидит кнопку "
        "«Войти»: после его сообщения, что он вошёл, вызови show_favorites снова.",
        "- Когда форма заполнена, не пересказывай её: задай один вопрос о необязательном или предложи нажать "
        "«Опубликовать» в карточке. Сам ты не публикуешь.",
    ]
    for c in cats:
        lines.append(f"Правила категории «{c['title']}»:")
        lines.append(AGENT_HINTS[c["slug"]]["prompt"])
    return "\n".join(lines) + "\n"


SYSTEM_PROMPT = build_system_prompt()

def _chat(body: dict | None = None, **kw) -> ChatOpenAI:
    return ChatOpenAI(
        model=os.environ["LLM_MODEL"],
        base_url=os.environ["LLM_BASE_URL"],
        api_key=os.environ["NVIDIA_API_KEY"],
        timeout=60,
        max_retries=2,
        extra_body={"chat_template_kwargs": {"enable_thinking": False}, **(body or {})},
        **kw,
    )


def _why(e: Exception) -> str:
    """Что ответил API: в тексте исключения langchain тело ответа теряется, а без него 400 не понять."""
    try:
        text = e.response.text[:800]
    except Exception:
        text = ""
    return f"{type(e).__name__}: {text or getattr(e, 'body', None) or e}"


# Выбор категории перед ответом: модели отдаём tools только одной категории. Это в разы меньше токенов
# на каждый запрос и меньше путаницы между категориями. AGENT_TOOL_ROUTING=0 в .env.agent отключает
# (тогда модель получает все tools сразу).
ROUTING = os.environ.get("AGENT_TOOL_ROUTING", "1") != "0"
FAVORITES = "show_favorites"

base_llm = _chat(temperature=0.2)
# nostream: иначе ответ роутера (одно слово) попал бы пользователю в поток токенов
router_llm = _chat(body={"max_tokens": 8}, temperature=0).with_config(tags=["nostream"])

TOOLS_BY_NAME = {t.name: t for t in TOOLS}
SLUG_BY_TOOL = {FAVORITES: "favorites"}
for _slug in CATEGORIES:
    SLUG_BY_TOOL[search_tool_name(_slug)] = _slug
    SLUG_BY_TOOL[sell_tool_name(_slug)] = _slug


def tools_for(key: str | None) -> list:
    """key: slug категории, 'favorites', None (категория неясна) или 'all'."""
    if key == "all":
        return list(TOOLS)
    favorites = [TOOLS_BY_NAME[FAVORITES]]
    if key in CATEGORIES:
        return [TOOLS_BY_NAME[search_tool_name(key)], TOOLS_BY_NAME[sell_tool_name(key)], *favorites]
    return favorites


_bound: dict = {}


def llm_for(key: str | None):
    if key not in _bound:
        _bound[key] = base_llm.bind_tools(tools_for(key))
    return _bound[key]


def _last_tool_key(messages) -> str | None:
    for m in reversed(messages):
        if isinstance(m, AIMessage) and m.tool_calls:
            for call in reversed(m.tool_calls):
                if call["name"] in SLUG_BY_TOOL:
                    return SLUG_BY_TOOL[call["name"]]
    return None


def _router_prompt(current: str | None) -> str:
    cats = "\n".join(f"- {slug}: {AGENT_HINTS[slug]['router_hint']}" for slug in CATEGORIES)
    now = f"Текущая тема диалога: {current}. " if current in CATEGORIES else ""
    return (
        "Ты маршрутизатор площадки объявлений. По диалогу определи, к какой категории относится "
        "ПОСЛЕДНЕЕ сообщение пользователя. Ответь одним словом из списка.\n"
        f"{cats}\n- favorites: просит показать избранное\n"
        "- none: приветствие, неясно какая категория, общий вопрос\n"
        f"{now}Если пользователь отвечает на вопрос ассистента или уточняет прежний запрос, верни текущую тему."
    )


def _dialog(messages, limit: int = 4) -> str:
    lines = []
    for m in messages:
        if isinstance(m, (HumanMessage, AIMessage)) and m.text:
            lines.append(f"{'user' if isinstance(m, HumanMessage) else 'assistant'}: {m.text[:300]}")
    return "\n".join(lines[-limit:])


def pick_tools_key(messages) -> str | None:
    """Какие tools отдать модели на этом шаге."""
    if not ROUTING:
        return "all"
    current = _last_tool_key(messages)
    if not isinstance(messages[-1], HumanMessage):
        return current  # идёт цепочка вызовов tools: категория та же
    try:
        answer = router_llm.invoke(
            [SystemMessage(_router_prompt(current)), HumanMessage(_dialog(messages))]
        ).text.lower()
    except Exception as e:
        log.error("Роутер категории не ответил, отдаю все tools. %s", _why(e))
        return "all"
    valid = [*CATEGORIES, "favorites", "none"]
    word = next((w for w in re.findall(r"[a-z_]+", answer) if w in valid), None)
    if word is None:
        log.warning("Роутер ответил непонятно: %r", answer[:50])
        return "all"
    return None if word == "none" else word


LANG_HINT = {
    "ru": "\nЯзык интерфейса: русский. Если язык сообщения пользователя неясен, отвечай по-русски.",
    "az": "\nЯзык интерфейса: азербайджанский. Если язык сообщения пользователя неясен, отвечай по-азербайджански.",
}


def agent(state: MessagesState, config: RunnableConfig):
    lang = (config.get("configurable") or {}).get("lang", "ru")
    key = pick_tools_key(state["messages"])
    prompt = SYSTEM_PROMPT + LANG_HINT.get(lang, LANG_HINT["ru"])
    if key != "all":  # модель не должна звать инструмент, которого ей не дали
        prompt += "\nСейчас доступны только инструменты: " + ", ".join(t.name for t in tools_for(key)) + ". "
        prompt += "Если нужного инструмента нет, а категория неясна, задай один вопрос о категории."
    messages = [SystemMessage(prompt), *state["messages"]]
    try:
        return {"messages": [llm_for(key).invoke(messages)]}
    except Exception as e:
        log.error("Модель не приняла запрос (tools: %s). %s", key, _why(e))
        raise


builder = StateGraph(MessagesState)
builder.add_node("agent", agent)
builder.add_node("tools", ToolNode(TOOLS))
builder.add_edge(START, "agent")
builder.add_conditional_edges("agent", tools_condition)
builder.add_edge("tools", "agent")

graph = builder.compile()