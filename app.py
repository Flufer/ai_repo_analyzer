import streamlit as st
import base64
from analyzer import analyze_repo
from llm import analyze_with_llm
from report import generate_report

st.set_page_config(page_title="AI Repo Analyzer", page_icon="📊", layout="wide")

st.markdown("""
<style>
  h1 { text-align: center; }
  div[data-testid="stButton"] { display: flex; justify-content: center; }
  div[data-testid="stSpinner"] { display: flex; justify-content: center; }
  div[data-testid="stSpinner"] > div { text-align: center; }
</style>
""", unsafe_allow_html=True)

st.title("📊 AI Repo Quality Analyzer")
st.markdown(
    "<p style='text-align:center; color:#6b7280; font-size:0.9rem;'>"
    "Автоматический анализ Git-репозитория с помощью LLM"
    "</p>",
    unsafe_allow_html=True
)

st.markdown("<br>", unsafe_allow_html=True)

_, center, _ = st.columns([1, 2, 1])
with center:
    repo_url = st.text_input(
        "GitHub repo URL",
        "https://github.com/Flufer/knn_from_scratch",
        placeholder="https://github.com/username/repo"
    )
    analyze = st.button(
        "🔍 Анализировать",
        type="primary",
        use_container_width=True
    )

if analyze:
    # Валидация URL
    if not repo_url or not repo_url.strip():
        st.error("❌ Пожалуйста, введите URL репозитория")
        st.stop()

    if not repo_url.startswith(("https://github.com/", "https://gitlab.com/", "https://")):
        st.error("❌ Неверный формат URL")
        st.info("💡 Используйте формат:\n- https://github.com/username/repo")
        st.stop()
    _, mid, _ = st.columns([1, 2, 1])
    with mid:
        with st.spinner("Скачиваем репозиторий..."):
            metrics = analyze_repo(repo_url)

        # Проверка на ошибку клонирования
        if metrics.get("clone_error"):
            if metrics.get("clone_error"):
                st.error("❌ Не удалось клонировать репозиторий")
                st.info("💡 Проверьте:\n- Правильность URL\n- Доступен ли репозиторий публично\n- Интернет-соединение")
                st.stop()

        if metrics.get("files", 0) == 0:
            st.warning("⚠️ Репозиторий пуст или не содержит файлов для анализа")
            st.info("💡 Убедитесь, что в репозитории есть:\n- Код на Python\n- Файлы не спрятаны в исключённых папках")
            st.stop()

        with st.spinner("Отправляем код в LLM..."):
            llm_result = analyze_with_llm(metrics)

    if llm_result.get("parse_error"):
        st.warning("⚠️ LLM вернул неструктурированный ответ")
        st.code(llm_result.get("raw", ""))
        st.info("💡 Попробуйте ещё раз:\n- Иногда модель отвечает некорректно\n- Проверьте API ключ Gemini")

    else:
        inline_html = generate_report(repo_url, metrics, llm_result, inline=True)
        report_html = generate_report(repo_url, metrics, llm_result)

        criteria_count = len(llm_result.get("criteria", []))
        estimated_height = 800 + criteria_count * 130

        # Конвертируем html -> iframe data url
        html_bytes = inline_html.encode("utf-8")
        html_base64 = base64.b64encode(html_bytes).decode()
        data_url = f"data:text/html;base64,{html_base64}"

        st.iframe(
            data_url,
            height=estimated_height,
        )

        st.divider()

        col1, _ = st.columns([1, 4])
        with col1:
            st.download_button(
                "⬇️ Скачать отчёт (HTML)",
                data=report_html,
                file_name="repo_report.html",
                mime="text/html",
            )

    with st.expander("🔧 Сырые метрики"):
        display_metrics = {
            k: v for k, v in metrics.items()
            if k not in ("code_snippets", "readme", "clone_error")
        }
        st.json(display_metrics)
