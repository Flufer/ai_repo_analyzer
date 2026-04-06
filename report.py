from datetime import datetime
from llm import CRITERIA


def _score_color(score: int) -> str:
    if score >= 8:
        return "#22c55e"
    if score >= 5:
        return "#f59e0b"
    return "#ef4444"


def _score_label(score: int) -> str:
    if score >= 8:
        return "Хорошо"
    if score >= 5:
        return "Средне"
    return "Плохо"


def _weighted_total(llm_result: dict) -> float:
    criteria_map = {c["id"]: c["weight"] for c in CRITERIA}
    total = 0.0
    for item in llm_result.get("criteria", []):
        w = criteria_map.get(item["id"], 0)
        total += item["score"] * w
    return round(total, 1)


def generate_report(repo_url: str, metrics: dict, llm_result: dict, inline: bool = False) -> str:
    """
    inline=True  — короткая версия для браузера (только метрики + критерии).
    inline=False — полный отчёт для скачивания (+ плюсы/минусы, риски, вывод).
    """
    now = datetime.now().strftime("%d.%m.%Y %H:%M")
    total = _weighted_total(llm_result)
    total_color = _score_color(int(total))

    # Критерии
    criteria_map = {c["id"]: c for c in CRITERIA}
    criteria_rows = ""
    for item in llm_result.get("criteria", []):
        meta = criteria_map.get(item["id"], {})
        name = meta.get("name", item["id"])
        weight = int(meta.get("weight", 0) * 100)
        score = item["score"]
        color = _score_color(score)
        label = _score_label(score)
        bar_width = score * 10
        comment = item.get("comment", "")
        criteria_rows += f"""
        <div class="criterion">
          <div class="criterion-header">
            <span class="criterion-name">{name}</span>
            <span class="criterion-weight">вес {weight}%</span>
            <span class="criterion-score" style="background:{color}22;color:{color};border-color:{color}40">
              {score}/10 — {label}
            </span>
          </div>
          <div class="progress-bar">
            <div class="progress-fill" style="width:{bar_width}%;background:{color}"></div>
          </div>
          <p class="criterion-comment">{comment}</p>
        </div>"""

    # Списки (только для полного отчёта)
    def ul(items, css_class):
        if not items:
            return "<li>—</li>"
        return "".join(f'<li class="{css_class}">{i}</li>' for i in items)

    # Метрики / инфраструкта
    def badge(val, label):
        return f'<div class="badge"><span class="badge-val">{val}</span><span class="badge-label">{label}</span></div>'

    infra_checks = {
        "README":       metrics["has_readme"],
        "requirements": metrics["has_requirements"],
        ".gitignore":   metrics["has_gitignore"],
        "Dockerfile":   metrics["has_docker"],
        "CI/CD":        metrics["has_ci"],
        "pre-commit":   metrics["has_pre_commit"],
    }
    infra_html = "".join(
        f'<span class="check {"ok" if v else "fail"}">{"✓" if v else "✗"} {k}</span>'
        for k, v in infra_checks.items()
    )

    # Секции только для полного отчёта
    if inline:
        extra_sections = ""
    else:
        pros_html         = ul(llm_result.get("pros", []),          "pro")
        cons_html         = ul(llm_result.get("cons", []),          "con")
        risks_html        = ul(llm_result.get("risks", []),         "risk")
        improvements_html = ul(llm_result.get("improvements", []),  "imp")
        summary           = llm_result.get("summary", "")

        extra_sections = f"""
  <div class="section">
    <h2>Сильные и слабые стороны</h2>
    <div class="two-col">
      <div class="list-block"><h3>Плюсы</h3><ul class="styled">{pros_html}</ul></div>
      <div class="list-block"><h3>Минусы</h3><ul class="styled">{cons_html}</ul></div>
    </div>
  </div>
  <div class="section">
    <h2>Риски и рекомендации</h2>
    <div class="two-col">
      <div class="list-block"><h3>Риски</h3><ul class="styled">{risks_html}</ul></div>
      <div class="list-block"><h3>Что улучшить</h3><ul class="styled">{improvements_html}</ul></div>
    </div>
  </div>
  <div class="section">
    <h2>Общий вывод</h2>
    <p class="summary-text">{summary}</p>
  </div>"""

    html = f"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="UTF-8">
<title>Отчёт: {repo_url}</title>
<style>
  :root {{
    --bg: #0f1117; --surface: #1a1d27; --border: #2a2d3a;
    --text: #e2e8f0; --muted: #64748b; --accent: #6366f1;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    font-family: 'Segoe UI', system-ui, sans-serif;
    background: var(--bg); color: var(--text);
    line-height: 1.6; padding: 2rem 1rem;
  }}
  .container {{ max-width: 860px; margin: 0 auto; }}
  .header {{ text-align: center; margin-bottom: 2.5rem; }}
  .header h1 {{ font-size: 1.8rem; font-weight: 700; color: #fff; }}
  .header .sub {{ color: var(--muted); font-size: 0.9rem; margin-top: .4rem; }}
  .repo-url {{ color: var(--accent); word-break: break-all; font-size: 0.9rem; }}
  .total-card {{
    background: var(--surface); border: 1px solid var(--border);
    border-radius: 16px; padding: 2rem; text-align: center; margin-bottom: 2rem;
  }}
  .total-score {{ font-size: 5rem; font-weight: 800; color: {total_color}; line-height: 1; }}
  .total-label {{ color: var(--muted); margin-top: .5rem; }}
  .section {{
    background: var(--surface); border: 1px solid var(--border);
    border-radius: 12px; padding: 1.5rem; margin-bottom: 1.5rem;
  }}
  .section h2 {{
    font-size: 1rem; font-weight: 600; text-transform: uppercase;
    letter-spacing: .08em; color: var(--muted); margin-bottom: 1.25rem;
    border-bottom: 1px solid var(--border); padding-bottom: .75rem;
  }}
  .badges {{ display: flex; flex-wrap: wrap; gap: .75rem; }}
  .badge {{
    background: var(--bg); border: 1px solid var(--border);
    border-radius: 8px; padding: .5rem .85rem; text-align: center; min-width: 90px;
  }}
  .badge-val {{ display: block; font-size: 1.4rem; font-weight: 700; color: #fff; }}
  .badge-label {{ font-size: .72rem; color: var(--muted); }}
  .checks {{ display: flex; flex-wrap: wrap; gap: .5rem; margin-top: .75rem; }}
  .check {{ padding: .3rem .75rem; border-radius: 20px; font-size: .82rem; font-weight: 500; }}
  .check.ok   {{ background: #22c55e18; color: #22c55e; border: 1px solid #22c55e30; }}
  .check.fail {{ background: #ef444418; color: #ef4444; border: 1px solid #ef444430; }}
  .criterion {{ margin-bottom: 1.25rem; }}
  .criterion:last-child {{ margin-bottom: 0; }}
  .criterion-header {{ display: flex; align-items: center; gap: .6rem; flex-wrap: wrap; margin-bottom: .5rem; }}
  .criterion-name {{ font-weight: 600; font-size: .95rem; }}
  .criterion-weight {{ color: var(--muted); font-size: .8rem; }}
  .criterion-score {{
    margin-left: auto; padding: .2rem .6rem; border-radius: 6px;
    font-size: .82rem; font-weight: 600; border: 1px solid;
  }}
  .progress-bar {{ height: 6px; background: var(--border); border-radius: 4px; overflow: hidden; margin-bottom: .5rem; }}
  .progress-fill {{ height: 100%; border-radius: 4px; }}
  .criterion-comment {{ font-size: .88rem; color: #94a3b8; }}
  .two-col {{ display: grid; grid-template-columns: 1fr 1fr; gap: 1rem; }}
  @media(max-width:600px) {{ .two-col {{ grid-template-columns: 1fr; }} }}
  .list-block h3 {{
    font-size: .85rem; font-weight: 600; color: var(--muted);
    text-transform: uppercase; letter-spacing: .06em; margin-bottom: .75rem;
  }}
  ul.styled {{ list-style: none; display: flex; flex-direction: column; gap: .45rem; }}
  ul.styled li {{ font-size: .88rem; padding-left: 1.2rem; position: relative; }}
  ul.styled li::before {{ position: absolute; left: 0; }}
  li.pro::before  {{ content: "✓"; color: #22c55e; }}
  li.con::before  {{ content: "✗"; color: #ef4444; }}
  li.risk::before {{ content: "⚠"; color: #f59e0b; }}
  li.imp::before  {{ content: "→"; color: var(--accent); }}
  .summary-text {{ font-size: .95rem; color: #cbd5e1; line-height: 1.75; }}
  .footer {{ text-align: center; color: var(--muted); font-size: .78rem; margin-top: 2.5rem; }}
</style>
</head>
<body>
<div class="container">

  <div class="header">
    <h1>📊 Анализ репозитория</h1>
    <div class="sub">Дата: {now} · Модель: Gemini 2.5 Flash</div>
    <div class="repo-url">{repo_url}</div>
  </div>

  <div class="total-card">
    <div class="total-score">{total}</div>
    <div class="total-label">Итоговый балл (взвешенная оценка из 10)</div>
  </div>

  <div class="section">
    <h2>Метрики репозитория</h2>
    <div class="badges">
      {badge(metrics['files'], 'файлов')}
      {badge(metrics['python_files'], 'Python')}
      {badge(metrics['lines'], 'строк')}
      {badge(metrics['test_files'], 'тестов')}
      {badge(metrics['notebooks'], 'ноутбуков')}
      {badge(f"{metrics['todo']}/{metrics['fixme']}/{metrics['hack']}", 'TODO/FIXME/HACK')}
    </div>
    <div class="checks" style="margin-top:1rem;">{infra_html}</div>
  </div>

  <div class="section">
    <h2>Оценки по критериям</h2>
    {criteria_rows}
  </div>

  {extra_sections}

  <div class="footer">Сгенерировано автоматически · AI Repo Quality Analyzer</div>

</div>
</body>
</html>"""

    return html
