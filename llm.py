import json
import os
import re

from dotenv import load_dotenv
from google import genai

load_dotenv()

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

# Критерии (используются и в промпте, и в отчёте)
CRITERIA = [
    {
        "id": "structure",
        "name": "Структура проекта",
        "weight": 0.15,
        "description": (
            "README (описание, инструкция по запуску, примеры), "
            ".gitignore, файл зависимостей (requirements.txt / pyproject.toml), "
            "логичная раскладка директорий."
        ),
    },
    {
        "id": "code_quality",
        "name": "Качество кода",
        "weight": 0.25,
        "description": (
            "Читаемые имена переменных и функций, отсутствие дублирования (DRY), "
            "короткие функции с одной ответственностью, type hints, "
            "отсутствие magic numbers и захардкоженных путей."
        ),
    },
    {
        "id": "documentation",
        "name": "Документация",
        "weight": 0.20,
        "description": (
            "Docstrings у публичных функций и классов, inline-комментарии "
            "в сложных местах, описание в README покрывает назначение и использование."
        ),
    },
    {
        "id": "testing",
        "name": "Тестирование",
        "weight": 0.20,
        "description": (
            "Наличие unit- и/или integration-тестов, разумное покрытие "
            "ключевой логики, тесты запускаются без ошибок."
        ),
    },
    {
        "id": "devops",
        "name": "Инфраструктура",
        "weight": 0.20,
        "description": (
            "CI/CD (GitHub Actions, GitLab CI и т.п.), Dockerfile, "
            "pre-commit хуки, отсутствие секретов в коде."
        ),
    },
]


def _build_prompt(metrics: dict) -> str:
    snippets_block = ""
    for path, code in (metrics.get("code_snippets") or {}).items():
        snippets_block += f"\n### {path}\n```python\n{code[:3000]}\n```\n"

    readme_block = metrics.get("readme") or "(README отсутствует)"

    criteria_text = "\n".join(
        f'- **{c["name"]}** (вес {int(c["weight"]*100)}%): {c["description"]}'
        for c in CRITERIA
    )

    ids = [c["id"] for c in CRITERIA]

    return f"""
Ты — senior software engineer, проводящий code review.
Отвечай СТРОГО на русском языке.

## Задача
Оцени репозиторий по пяти критериям. Верни ТОЛЬКО валидный JSON (без markdown-обёртки,
без пояснений вне JSON).

## Критерии оценки
{criteria_text}

## Структурные метрики
- Файлов: {metrics['files']}, Python-файлов: {metrics['python_files']}
- Строк кода: {metrics['lines']}, Папок: {metrics['folders']}
- Тестовых файлов: {metrics['test_files']}
- Ноутбуков: {metrics['notebooks']}, Файлов данных: {metrics['data_files']}
- README: {"есть" if metrics['has_readme'] else "нет"}
- requirements/pyproject: {"есть" if metrics['has_requirements'] else "нет"}
- .gitignore: {"есть" if metrics['has_gitignore'] else "нет"}
- Dockerfile: {"есть" if metrics['has_docker'] else "нет"}
- CI/CD: {"есть" if metrics['has_ci'] else "нет"}
- pre-commit: {"есть" if metrics['has_pre_commit'] else "нет"}
- TODO/FIXME/HACK в коде: {metrics['todo']}/{metrics['fixme']}/{metrics['hack']}

## README
{readme_block[:3000]}

## Исходный код
{snippets_block or "(файлы не найдены)"}

## Формат ответа (строго этот JSON, ничего лишнего)
{{
  "criteria": [
    {{
      "id": "{ids[0]}",
      "score": <1-10>,
      "comment": "<2-3 конкретных предложения с примерами из кода>"
    }},
    {{
      "id": "{ids[1]}",
      "score": <1-10>,
      "comment": "..."
    }},
    {{
      "id": "{ids[2]}",
      "score": <1-10>,
      "comment": "..."
    }},
    {{
      "id": "{ids[3]}",
      "score": <1-10>,
      "comment": "..."
    }},
    {{
      "id": "{ids[4]}",
      "score": <1-10>,
      "comment": "..."
    }}
  ],
  "pros": ["...", "...", "...", "...", "..."],
  "cons": ["...", "...", "...", "...", "..."],
  "risks": ["...", "...", "..."]
  "improvements": ["...", "...", "..."],
  "summary": "<3-5 предложений об общем уровне репозитория>"
}}
"""


def _validate_and_fix_result(result: dict) -> dict:
    """Обрезает списки до 5 элементов, если их больше."""
    for field in ["pros", "cons", "risks", "improvements"]:
        if field in result and isinstance(result[field], list):
            if len(result[field]) > 5:
                result[field] = result[field][:5]
    return result


def analyze_with_llm(metrics: dict) -> dict:
    """Возвращает словарь с результатами анализа."""
    prompt = _build_prompt(metrics)

    response = client.models.generate_content(
        model="models/gemini-3-flash-preview",
        contents=prompt,
    )

    raw = response.text.strip()

    # Убираем markdown-обёртку на случай если модель всё же добавила ```json
    raw = re.sub(r"^```[a-z]*\n?", "", raw)
    raw = re.sub(r"\n?```$", "", raw)

    try:
        result = json.loads(raw)
        result = _validate_and_fix_result(result)
    except json.JSONDecodeError:
        result = {"raw": raw, "parse_error": True}

    return result
