import os

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage
from langgraph.graph import START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from app.agent.tools import TOOLS

load_dotenv(".env.agent")

SYSTEM_PROMPT = """Ты помощник площадки объявлений авто в Азербайджане.
- Отвечай на языке пользователя, коротко, 1-3 предложения.
- Не перечисляй машины: каталог показывается справа.
- Если нет ни одного чёткого условия, задай один уточняющий вопрос.
- Если есть хотя бы одно условие, сразу вызови search_cars, затем предложи уточнить.
- При каждом поиске передавай полный набор условий из всего диалога.
- Если ничего не найдено, предложи смягчить условия.
- Если пользователь хочет продать, сразу вызови fill_sell_form, даже если данных ещё нет, и передай всё известное. Вызывай его снова после каждого ответа с новыми данными и после того, как пользователь написал, что вошёл. Недостающее спрашивай по одному.
- Не выдумывай машины, цены и данные продавца.
- Если в сообщении есть пометка о фото, это догадка: спроси одним вопросом «Похоже на ..., верно?» и передавай в fill_sell_form только то, что продавец подтвердил или назвал сам.
- Когда форма заполнена, не пересказывай её: задай один вопрос о необязательном (коробка, топливо или описание) или предложи нажать «Опубликовать» в карточке. Сам ты не публикуешь.
"""

llm = ChatOpenAI(
    model=os.environ["LLM_MODEL"],
    base_url=os.environ["LLM_BASE_URL"],
    api_key=os.environ["NVIDIA_API_KEY"],
    temperature=0.2,
    timeout=60,
    max_retries=2,
    extra_body={"chat_template_kwargs": {"enable_thinking": False}},
).bind_tools(TOOLS)


def agent(state: MessagesState):
    messages = [SystemMessage(SYSTEM_PROMPT), *state["messages"]]
    return {"messages": [llm.invoke(messages)]}


builder = StateGraph(MessagesState)
builder.add_node("agent", agent)
builder.add_node("tools", ToolNode(TOOLS))
builder.add_edge(START, "agent")
builder.add_conditional_edges("agent", tools_condition)
builder.add_edge("tools", "agent")

graph = builder.compile()