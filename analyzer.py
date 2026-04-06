import os
import tempfile
from git import Repo
from git.exc import GitCommandError, InvalidGitRepositoryError, NoSuchPathError

EXCLUDE_DIRS = {".git", ".venv", "__pycache__", ".idea", ".github", ".vscode", "node_modules"}
MAX_FILE_SIZE = 50_000
MAX_TOTAL_CHARS = 100_000


def analyze_repo(repo_url):
    try:
        temp_dir = tempfile.mkdtemp()
        Repo.clone_from(repo_url, temp_dir)
    except (GitCommandError, InvalidGitRepositoryError, NoSuchPathError):
        return {
            "clone_error": True,
            "files": 0,
            "lines": 0,
            "python_files": 0,
            "folders": 0,
            "notebooks": 0,
            "data_files": 0,
            "has_readme": False,
            "has_requirements": False,
            "has_docker": False,
            "has_ci": False,
            "has_gitignore": False,
            "has_pre_commit": False,
            "test_files": 0,
            "todo": 0,
            "fixme": 0,
            "hack": 0,
            "readme": "",
            "code_snippets": {},
        }

    # Счётчики
    file_count = 0
    python_files = 0
    lines = 0
    folders = 0

    readme_content = ""
    tests = 0
    has_ci = False
    has_requirements = False
    has_docker = False
    has_gitignore = False
    has_pre_commit = False

    todo = 0
    fixme = 0
    hack = 0

    notebooks = 0
    data_files = 0

    # Код для LLM: { "путь": "содержимое" }
    code_snippets = {}
    total_chars = 0

    for root, dirs, files in os.walk(temp_dir):
        dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
        rel_root = os.path.relpath(root, temp_dir)
        folders += len(dirs)

        for f in files:
            if f.startswith("."):
                name_lower = f.lower()
                if ".gitignore" == name_lower:
                    has_gitignore = True
                if "pre-commit" in name_lower:
                    has_pre_commit = True
                continue

            file_count += 1
            path = os.path.join(root, f)
            name = f.lower()
            rel_path = os.path.join(rel_root, f).replace("\\", "/")

            if "readme" in name:
                try:
                    with open(path, "r", encoding="utf-8", errors="ignore") as fh:
                        readme_content = fh.read()[:3000]
                except Exception:
                    pass

            if f.endswith(".py"):
                python_files += 1
                try:
                    with open(path, "r", encoding="utf-8", errors="ignore") as fh:
                        content = fh.read()
                    lines += content.count("\n")
                    todo   += content.lower().count("todo")
                    fixme  += content.lower().count("fixme")
                    hack   += content.lower().count("hack")

                    # Отбираем файлы для LLM (не тесты, и не слишком большие)
                    if (total_chars < MAX_TOTAL_CHARS
                            and len(content) < MAX_FILE_SIZE
                            and "test" not in name):
                        snippet = content[:MAX_FILE_SIZE]
                        code_snippets[rel_path] = snippet
                        total_chars += len(snippet)
                except Exception:
                    pass

            # Тесты
            if "test" in name and f.endswith(".py"):
                tests += 1

            # CI
            if ".github" in root or "gitlab-ci" in name or "ci.yml" in name:
                has_ci = True

            # Зависимости
            if name in ("requirements.txt", "requirements-dev.txt",
                        "pyproject.toml", "setup.py", "setup.cfg", "pipfile"):
                has_requirements = True
            if "dockerfile" in name:
                has_docker = True

            # Ноутбуки и данные
            if f.endswith(".ipynb"):
                notebooks += 1
            if f.endswith((".csv", ".json", ".parquet", ".xlsx")):
                data_files += 1

    return {
        # Структурные метрики
        "files": file_count,
        "lines": lines,
        "python_files": python_files,
        "folders": folders,
        "notebooks": notebooks,
        "data_files": data_files,

        # Наличие ключевых файлов
        "has_readme": bool(readme_content),
        "has_requirements": has_requirements,
        "has_docker": has_docker,
        "has_ci": has_ci,
        "has_gitignore": has_gitignore,
        "has_pre_commit": has_pre_commit,

        # Тесты
        "test_files": tests,

        # Тех. долг
        "todo": todo,
        "fixme": fixme,
        "hack": hack,

        # Содержимое для LLM
        "readme": readme_content,
        "code_snippets": code_snippets,
    }
