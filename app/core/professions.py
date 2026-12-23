"""Профессии на русском и азербайджанском: запрос на одном языке находит объявления на другом.

Русские формы записаны основами («водител» найдёт «водитель», «водителя»). Азербайджанские буквы в запросе
можно не набирать: muhasib = mühasib. Новая профессия: ещё одна строка в GROUPS.
"""
GROUPS: list[tuple[str, ...]] = [
    ("бухгалтер", "mühasib"), ("водител", "шофер", "шофёр", "sürücü"), ("курьер", "kuryer"),
    ("продавец", "продавц", "satıcı"), ("кассир", "kassir"), ("официант", "ofisiant"), ("повар", "aşpaz"),
    ("бармен", "barmen"), ("охран", "mühafizəçi"), ("уборщи", "xadimə", "təmizlikçi"), ("нян", "dayə"),
    ("учител", "преподавател", "müəllim"), ("врач", "həkim"), ("медсестр", "медбрат", "tibb bacısı"),
    ("фармацевт", "əczaçı"), ("юрист", "hüquqşünas"), ("программист", "разработчик", "proqramçı"),
    ("дизайнер", "dizayner"), ("менеджер", "menecer"), ("секретар", "katibə"), ("оператор", "operator"),
    ("электрик", "elektrik"), ("сантехник", "santexnik"), ("сварщи", "qaynaqçı"), ("строител", "inşaatçı"),
    ("маляр", "rəngsaz"), ("грузчи", "yükdaşıyan", "fəhlə"), ("парикмахер", "bərbər"), ("швея", "dərzi"),
    ("переводчи", "tərcüməçi"), ("инженер", "mühəndis"),
    # услуги
    ("репетитор", "repetitor"), ("эвакуатор", "evakuator"), ("маникюр", "manikür"), ("массаж", "masaj"),
    ("ремонт", "təmir"), ("уборк", "təmizlik"), ("переезд", "köçürmə"), ("грузоперевоз", "yük daşıma", "yükdaşıma"),
    ("фотограф", "fotoqraf"), ("ветеринар", "baytar"), ("кондиционер", "kondisioner"), ("такси", "taksi"),
]
_FOLD = str.maketrans("əğışçöüё", "egiscoue")
_ENDING = 3  # столько букв окончания допускается после основы


def _fold(text: str) -> str:
    return text.lower().replace("i̇", "i").translate(_FOLD)


def split_query(q: str) -> list[tuple[str, ...]]:
    """Запрос по частям: у каждой список вариантов, любой из которых подходит. Профессия из двух слов это одна часть."""
    words, out, i = q.split(), [], 0
    while i < len(words):
        for size in (2, 1):
            chunk = words[i:i + size]
            if len(chunk) < size:
                continue
            typed = _fold(" ".join(chunk))
            group = next((g for g in GROUPS for form in g
                          if typed.startswith(_fold(form)) and len(typed) - len(_fold(form)) <= _ENDING), None)
            if group:
                out.append((*group, " ".join(chunk)) if typed in map(_fold, group) else group)
                i += size
                break
        else:
            out.append((words[i],))
            i += 1
    return out
