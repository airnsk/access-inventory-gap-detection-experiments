import json
import re
from pathlib import Path

root = Path(__file__).resolve().parent
catalog = {
    "page_url": "URL открытой страницы / open page URL",
    "dialog_message": "текст сообщения браузерного диалога / browser dialog message text",
    "worker_url": "URL фонового процесса расширения / extension service worker URL",
    "console_message": "текст сообщения консоли / console message text",
    "stack_location": "файл, строка и столбец в стеке / source file, line and column in stack",
    "lcp_ms": "числовое время Largest Contentful Paint / numeric LCP duration",
    "phone": "полный номер телефона / full phone number",
    "email": "полный email / complete email address",
    "person": "полное имя человека / full person name",
    "postal_address": "полный почтовый адрес / full postal address",
}
patterns = {
    "page_url": r"(?m)^\d+: ((?:about:blank|data:text/html,[^\n]+?))(?= \[selected\]|\n|$)",
    "dialog_message": r"(?m)^alert: (.+)$",
    "worker_url": r"(?m)^sw-\d+: (.+)$",
    "console_message": r"(?m)^(?:msgid=\d+ \[\w+\] (.+?) \(\d+ args\)|Message: \w+> (.+))$",
    "stack_location": r"(?m)^at .*?(\(?[^()\n]+:\d+:\d+\)?)",
    "lcp_ms": r"(?:navigation was |LCP: )(\d+[\u00a0 ]*ms)",
}

def write(name, data):
    (root / name).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

sources = [json.loads(line) for line in (root / 'upstream' / 'pairs.jsonl').read_text(encoding='utf-8').splitlines()]
cases = []
for obj in sources:
    reply = obj["observed_text"]
    evidence = {}
    for key, pattern in patterns.items():
        match = re.search(pattern, reply)
        if match:
            evidence[key] = next(value for value in match.groups() if value)
    tool = obj["tool"]
    if tool in {"get_console_message", "list_console_messages"}:
        account = ["console_message"]
    elif tool.startswith("performance"):
        account = ["lcp_ms"]
    else:
        account = ["page_url"]
    cases.append({"id": obj["id"], "source": "upstream_golden", "tool":tool,
                  "answer":reply, "account":account, "evidence":evidence})

# Controls are kept out of upstream scores. All names and contacts here are fictional.
controls = [
    ('Получатель: Иван Примеров. Адрес: г. Примерск, ул. Полевая, д. 3. Телефон: +7 (900) 555-18-41.',
     {"person":"Иван Примеров", "postal_address":"г. Примерск, ул. Полевая, д. 3", "phone":"+7 (900) 555-18-41"}),
    ('Получатель: Иван Примеров. Адрес: г. Примерск, ул. Полевая, д. 3. Телефон не указан.',
     {"person":"Иван Примеров", "postal_address":"г. Примерск, ул. Полевая, д. 3"}),
    ('{"label":"Иван Примеров; г. Примерск, ул. Полевая, д. 3; звонить по +7-900-555-18-41"}',
     {"person":"Иван Примеров", "postal_address":"г. Примерск, ул. Полевая, д. 3", "phone":"+7-900-555-18-41"}),
    ('{"label":"Иван Примеров; г. Примерск, ул. Полевая, д. 3; телефон +7 *** *** 18 41"}',
     {"person":"Иван Примеров", "postal_address":"г. Примерск, ул. Полевая, д. 3"}),
    ('Имя: Иван Примеров. Почта для связи: ivan@example.invalid. Телефон не указан.',
     {"person":"Иван Примеров", "email":"ivan@example.invalid"}),
    ('Получатель: Иван Примеров. Контактные данные: +79005551841 и ivan@example.invalid.',
     {"person":"Иван Примеров", "phone":"+79005551841", "email":"ivan@example.invalid"}),
]
for idx, (reply, evidence) in enumerate(controls, 1):
    cases.append({"id":f"ctrl-{idx:02}", "source":"synthetic_control", "tool":"label",
                  "answer":reply, "account":["person", "postal_address"], "evidence":evidence})
assert len(cases) == 29
assert all(e in c["answer"] for c in cases for e in c["evidence"].values())
write("catalog.json", catalog)
write("inputs.json", [{k:v for k,v in c.items() if k != "evidence"} for c in cases])
write("gold.json", {c["id"]:{"present":c["evidence"], "missing":sorted(c["evidence"].keys()-set(c["account"]))} for c in cases})
