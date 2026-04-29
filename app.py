"""
RevisorSistematicoBot v1 - Interfaz Streamlit
Generador Automático de Revisiones Sistemáticas APA 7
"""

import streamlit as st
import os
import tempfile
import zipfile
import io
from datetime import datetime

from bot import (
    LLMClient,
    MultiSourceSearchAgent,
    WriterAgentAPA7,
    APA7Formatter,
    save_to_docx_apa7,
)
from auth import require_auth, show_user_menu

# ── Configuración de página ────────────────────────────────────
st.set_page_config(
    page_title="RevisorSistematicoBot",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── AUTENTICACIÓN (bloquea la app si no hay sesión activa) ─────
require_auth()

# ── Estilos ────────────────────────────────────────────────────
st.markdown("""
<style>
    .main-title { font-size: 2.2rem; font-weight: 700; color: #1a1a2e; text-align: center; }
    .subtitle   { font-size: 1rem; color: #555; text-align: center; margin-bottom: 1.5rem; }
    .stat-box   { background: #f0f4ff; border-radius: 10px; padding: 1rem; text-align: center; }
    .stat-num   { font-size: 2rem; font-weight: 700; color: #4361ee; }
    .stat-label { font-size: 0.85rem; color: #666; }
    .badge      { display: inline-block; padding: 0.2rem 0.7rem; border-radius: 20px;
                  background: #e8f4fd; color: #2980b9; font-size: 0.8rem; margin: 0.1rem; }
    .source-ok  { color: #27ae60; }
    .source-fail { color: #e74c3c; }
</style>
""", unsafe_allow_html=True)

# ── Header ─────────────────────────────────────────────────────
st.markdown('<div class="main-title">🤖 RevisorSistematicoBot</div>', unsafe_allow_html=True)
st.markdown('<div class="subtitle">Generador Automático de Revisiones Sistemáticas · Formato APA 7 · 10 Bases de Datos</div>', unsafe_allow_html=True)

# ── Sidebar ─────────────────────────────────────────────────────
with st.sidebar:
    # Menú de usuario (nombre + logout + gestión admin)
    show_user_menu()
    st.markdown("---")
    st.header("⚙️ Configuración")

    #groq_api_key = st.text_input(
       # "🔑 Groq API Key",
       # type="password",
       # placeholder="gsk_...",
        #help="Obtén tu clave gratis en https://console.groq.com/keys"
    )

    st.markdown("---")
    st.subheader("📊 Cuartiles a generar")
    gen_q1 = st.checkbox("Q1 — 80 referencias, 7 secciones", value=True)
    gen_q2 = st.checkbox("Q2 — 50 referencias, 6 secciones", value=False)
    gen_q3 = st.checkbox("Q3 — 35 referencias, 5 secciones", value=False)
    gen_q4 = st.checkbox("Q4 — 20 referencias, 4 secciones", value=False)

    st.markdown("---")
    st.subheader("🗄️ Bases de datos")
    bases = [
        "Google Scholar", "PubMed", "CrossRef", "Semantic Scholar",
        "OpenAlex", "CORE", "Europe PMC", "DOAJ", "arXiv", "SciELO"
    ]
    for base in bases:
        st.markdown(f'<span class="badge">✅ {base}</span>', unsafe_allow_html=True)

    st.markdown("---")
    st.caption("**Modelo LLM:** llama-3.3-70b-versatile (Groq)")
    st.caption("**Formato:** APA 7 · ES/EN/PT")

# ── Contenido principal ─────────────────────────────────────────
col1, col2, col3, col4 = st.columns(4)
with col1:
    st.markdown('<div class="stat-box"><div class="stat-num">10</div><div class="stat-label">Bases de datos</div></div>', unsafe_allow_html=True)
with col2:
    st.markdown('<div class="stat-box"><div class="stat-num">Q1–Q4</div><div class="stat-label">Cuartiles</div></div>', unsafe_allow_html=True)
with col3:
    st.markdown('<div class="stat-box"><div class="stat-num">APA 7</div><div class="stat-label">Formato</div></div>', unsafe_allow_html=True)
with col4:
    st.markdown('<div class="stat-box"><div class="stat-num">3</div><div class="stat-label">Idiomas</div></div>', unsafe_allow_html=True)

st.markdown("---")

# ── Formulario ─────────────────────────────────────────────────
st.subheader("🔍 Tema de investigación")
topic = st.text_input(
    "",
    placeholder="Ej: microplásticos en agua potable, cambio climático y salud pública...",
    label_visibility="collapsed"
)

cuartiles_sel = []
if gen_q1: cuartiles_sel.append("Q1")
if gen_q2: cuartiles_sel.append("Q2")
if gen_q3: cuartiles_sel.append("Q3")
if gen_q4: cuartiles_sel.append("Q4")

# ── Validaciones y botón ────────────────────────────────────────
can_run = bool(topic.strip()) and bool(groq_api_key.strip()) and bool(cuartiles_sel)

if not groq_api_key:
    st.info("👈 Ingresa tu **Groq API Key** en el panel lateral para comenzar. (Gratis en https://console.groq.com/keys)")
if not cuartiles_sel:
    st.warning("Selecciona al menos un cuartil en el panel lateral.")

run_btn = st.button("🚀 Generar Revisión Sistemática", disabled=not can_run, type="primary", use_container_width=True)

# ── Ejecución ──────────────────────────────────────────────────
if run_btn and can_run:
    st.markdown("---")
    progress_bar = st.progress(0)
    status_text = st.empty()

    try:
        # ── FASE 1: Búsqueda ───────────────────────────────────
        st.markdown("### 🌐 Fase 1: Búsqueda en 10 bases de datos")
        search_placeholder = st.empty()

        llm_client = LLMClient(api_key=groq_api_key)
        search_agent = MultiSourceSearchAgent()

        # ── TRADUCCIÓN TRILINGÜE ───────────────────────────────
        st.markdown("### 🌐 Paso 0: Traducción automática del tema")
        trans_ph = st.empty()
        trans_ph.info("🔄 Traduciendo tu tema al inglés y al portugués...")

        topics_by_lang = MultiSourceSearchAgent.translate_topic(topic, llm_client)

        trans_ph.empty()
        col_t1, col_t2, col_t3 = st.columns(3)
        with col_t1:
            st.markdown(f"""
            <div style="background:#fff3e0;border-radius:10px;padding:0.8rem 1rem;">
            <div style="font-size:0.75rem;color:#888;">🇪🇸 Español (original)</div>
            <div style="font-weight:600;color:#e65100;">{topics_by_lang['es']}</div>
            </div>""", unsafe_allow_html=True)
        with col_t2:
            st.markdown(f"""
            <div style="background:#e3f2fd;border-radius:10px;padding:0.8rem 1rem;">
            <div style="font-size:0.75rem;color:#888;">🇬🇧 English (translated)</div>
            <div style="font-weight:600;color:#1565c0;">{topics_by_lang['en']}</div>
            </div>""", unsafe_allow_html=True)
        with col_t3:
            st.markdown(f"""
            <div style="background:#e8f5e9;border-radius:10px;padding:0.8rem 1rem;">
            <div style="font-size:0.75rem;color:#888;">🇧🇷 Português (traduzido)</div>
            <div style="font-weight:600;color:#2e7d32;">{topics_by_lang['pt']}</div>
            </div>""", unsafe_allow_html=True)

        st.markdown("")

        # ── BÚSQUEDA TRILINGÜE ─────────────────────────────────
        def update_search(msg, pct):
            search_placeholder.info(msg)
            progress_bar.progress(pct * 0.4)

        search_results = search_agent.search_all(
            topic,
            progress_callback=update_search,
            topics_by_lang=topics_by_lang
        )
        papers = search_results['all_papers']

        # Mostrar resultados de búsqueda
        search_placeholder.empty()
        col_a, col_b = st.columns(2)
        with col_a:
            st.success(f"✅ **{search_results['total']} artículos únicos** encontrados en 3 idiomas")
            for source, count in search_results['by_source'].items():
                icon = "✅" if count > 0 else "❌"
                st.markdown(f"{icon} {source}: **{count}**")
        with col_b:
            st.markdown("**Por idioma:**")
            st.markdown(f"🇬🇧 Inglés: **{search_results['by_language'].get('en', 0)}**")
            st.markdown(f"🇪🇸 Español: **{search_results['by_language'].get('es', 0)}**")
            st.markdown(f"🇧🇷 Portugués: **{search_results['by_language'].get('pt', 0)}**")
            st.markdown(f"🌐 Multi: **{search_results['by_language'].get('multi', 0)}**")

        if len(papers) < 10:
            st.warning("⚠️ Pocos resultados. Intenta con un tema más específico.")

        # ── FASE 2: Generación ─────────────────────────────────
        st.markdown("---")
        st.markdown("### ✍️ Fase 2: Generación de artículos")

        writer_agent = WriterAgentAPA7(llm_client)
        articles = {}
        output_files = []
        tmpdir = tempfile.mkdtemp()

        total_steps = len(cuartiles_sel)
        for idx, quartile in enumerate(cuartiles_sel):
            st.markdown(f"#### 📝 Generando artículo **{quartile}**")
            q_progress = st.empty()

            def update_write(msg, q=quartile, idx=idx):
                q_progress.info(msg)
                progress_bar.progress(0.4 + ((idx + 0.5) / total_steps) * 0.55)

            articles[quartile] = writer_agent.write_article(
                topic, papers, quartile,
                progress_callback=update_write,
                topics_by_lang=topics_by_lang
            )

            # Guardar DOCX
            docx_path = save_to_docx_apa7(articles[quartile], topic, quartile, output_dir=tmpdir)
            output_files.append(('docx', quartile, docx_path))

            q_progress.success(f"✅ {quartile} completado — {articles[quartile]['metadata']['refs']} referencias")
            st.markdown(f"**Título:** _{articles[quartile]['title']}_")

        # ── FASE 3: Empaquetado ────────────────────────────────
        progress_bar.progress(0.98)
        status_text.info("📦 Empaquetando archivos...")

        zip_buffer = io.BytesIO()
        with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
            for _, quartile, path in output_files:
                zf.write(path, os.path.basename(path))

            # Resumen TXT
            summary_lines = [
                "=" * 70,
                "REVISORSISTEMATICOBOT v1 - RESUMEN",
                f"Tema: {topic}",
                f"Fecha: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
                f"Total artículos: {search_results['total']}",
                "",
                "Por fuente:",
                *[f"  {'✅' if c > 0 else '❌'} {s}: {c}" for s, c in search_results['by_source'].items()],
                "",
                "Artículos generados:",
                *[f"  {q}: {articles[q]['title']} ({articles[q]['metadata']['refs']} refs)" for q in cuartiles_sel],
                "=" * 70,
            ]
            zf.writestr("RESUMEN.txt", "\n".join(summary_lines))

        zip_buffer.seek(0)
        progress_bar.progress(1.0)
        status_text.success("🎉 ¡Generación completada!")

        # ── Descarga ───────────────────────────────────────────
        st.markdown("---")
        st.markdown("### 📥 Descargar archivos")

        clean_topic = topic[:20].replace(' ', '_')
        st.download_button(
            label=f"⬇️ Descargar todos los archivos (.zip)",
            data=zip_buffer,
            file_name=f"RevisorSistematico_{clean_topic}.zip",
            mime="application/zip",
            type="primary",
            use_container_width=True,
        )

        # Descarga individual
        st.markdown("**O descargar individualmente:**")
        for _, quartile, path in output_files:
            with open(path, "rb") as f:
                st.download_button(
                    label=f"📄 {quartile} — {articles[quartile]['title'][:50]}...",
                    data=f.read(),
                    file_name=os.path.basename(path),
                    mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )

        # Preview de referencias
        st.markdown("---")
        st.markdown("### 📚 Vista previa de referencias (primer artículo)")
        first_q = cuartiles_sel[0]
        with st.expander(f"Referencias {first_q} — {len(articles[first_q]['references'])} en total"):
            for ref in articles[first_q]['references'][:10]:
                st.markdown(f"- {ref}")
            if len(articles[first_q]['references']) > 10:
                st.caption(f"... y {len(articles[first_q]['references']) - 10} referencias más en el archivo .docx")

    except Exception as e:
        st.error(f"❌ Error durante la generación: {e}")
        st.exception(e)

# ── Footer ──────────────────────────────────────────────────────
st.markdown("---")
st.caption("🤖 RevisorSistematicoBot v1 · APA 7 · 10 Bases de Datos · ES/EN/PT")
