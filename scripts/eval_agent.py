"""Проверка ответов настоящей модели: python -m scripts.eval_agent [сколько_прогонов]
Нужны .env, .env.agent и запущенные Postgres и Redis. Объявления не меняет, историю чатов не пишет.
"""
import re
import sys
import time

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from app.agent.graph import graph

# Диалог: список реплик (текст, язык ответа, категория каталога, фильтры, которые обязаны быть)
CASES = [
    [("kirayə mənzil", "az", "realty", {"deal": "Аренда"}),
     ("Yasamal", "az", "realty", {"deal": "Аренда", "district": "Ясамальский"}),
     ("2 otaqlı", "az", "realty", {"deal": "Аренда", "district": "Ясамальский", "rooms_min": "2"})],
    [("квартира в аренду", "ru", "realty", {"deal": "Аренда"}),
     ("баку", "ru", "realty", {"deal": "Аренда", "city": "Баку"})],
    [("ucuz maşın axtarıram", "az", "cars", {})],
    [("нужна машина до 20000 манат", "ru", "cars", {"price_max": "20000"})],
    [("квартира в аренду, чтобы было тихо", "ru", "realty", {"deal": "Аренда", "wishes": "тихо"})],
    [("məktəbə yaxın kirayə mənzil", "az", "realty", {"deal": "Аренда", "wishes": "школа"})],
    [("2-комнатная на продажу у метро Гянджлик", "ru", "realty", {"deal": "Продажа", "metro": "Гянджлик"})],
    [("Elmlər m. yaxınlığında kirayə mənzil", "az", "realty", {"deal": "Аренда", "metro": "Элмляр Академиясы"})],
]


def language(text: str) -> str:
    cyrillic = len(re.findall(r"[а-яё]", text, re.I))
    latin = len(re.findall(r"[a-zəğışçöü]", text, re.I))
    return "ru" if cyrillic > latin else "az"


def check(new: list, lang: str, category: str, filters: dict) -> list[str]:
    errors = []
    reply = " ".join(m.text for m in new if isinstance(m, AIMessage) and m.text)
    catalogs = [m.artifact for m in new
                if isinstance(m, ToolMessage) and m.artifact and m.artifact.get("type") == "catalog"]
    if not reply:
        errors.append("пустой ответ")
    elif language(reply) != lang:
        errors.append(f"язык не {lang}: {reply[:120]}")
    if reply.count("?") > 1:
        errors.append("больше одного вопроса")
    if not catalogs:
        return errors + [f"каталог не показан: {reply[:120]}"]
    got = catalogs[-1]
    if got["category"] != category:
        errors.append(f"категория {got['category']}, нужна {category}")
    for key, value in filters.items():
        if str(got["filters"].get(key)) != value:
            errors.append(f"фильтр {key}={got['filters'].get(key)}, нужно {value}")
    return errors


def main(runs: int = 1) -> None:
    passed = total = 0
    for run in range(runs):
        for case in CASES:
            history: list = []
            for text, lang, category, filters in case:
                total += 1
                before = len(history) + 1
                started = time.monotonic()
                try:
                    result = graph.invoke(
                        {"messages": [*history, HumanMessage(text)]},
                        {"recursion_limit": 15, "configurable": {"authed": False, "lang": "ru"}},
                    )
                    history = result["messages"]
                    errors = check(history[before:], lang, category, filters)
                except Exception as e:
                    errors = [f"{type(e).__name__}: {e}"[:200]]
                passed += not errors
                print(f"{'OK  ' if not errors else 'FAIL'} {time.monotonic() - started:5.1f}с  {text}")
                for error in errors:
                    print("       -", error)
    print(f"\nПройдено {passed} из {total}")
    sys.exit(0 if passed == total else 1)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 1)
