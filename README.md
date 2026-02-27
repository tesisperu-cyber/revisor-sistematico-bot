# 🤖 RevisorSistematicoBot v1

**Generador Automático de Revisiones Sistemáticas con formato APA 7**

[![Streamlit App](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://tu-app.streamlit.app)
![Python](https://img.shields.io/badge/Python-3.9%2B-blue)
![License](https://img.shields.io/badge/License-MIT-green)

---

## ✨ Características

- 🔍 **Búsqueda en 10 bases de datos académicas** (Open Access)
- 🌍 **Multi-idioma**: Español, Inglés y Portugués
- 📚 **Formato APA 7** completo (citas en texto + referencias)
- 📊 **4 niveles de cuartil**: Q1 (80 refs), Q2 (50), Q3 (35), Q4 (20)
- 📄 **Exportación a Word** (.docx) con formato académico
- 🤖 **LLM gratuito** via Groq (llama-3.3-70b-versatile)

## 🗄️ Bases de datos consultadas

| # | Base | Tipo |
|---|------|------|
| 1 | Google Scholar | General académico |
| 2 | PubMed (NIH) | Biomedicina |
| 3 | CrossRef | Multidisciplinar / DOIs |
| 4 | Semantic Scholar | IA / Multidisciplinar |
| 5 | OpenAlex | Multidisciplinar |
| 6 | CORE | Acceso Abierto |
| 7 | Europe PMC | Biomedicina EU |
| 8 | DOAJ | Revistas Open Access |
| 9 | arXiv | Preprints |
| 10 | SciELO | Latinoamérica / Portugal |

---

## 🚀 Uso rápido (Streamlit Cloud)

1. Abre la app en: **[tu-app.streamlit.app](https://tu-app.streamlit.app)**
2. Ingresa tu **Groq API Key** (gratis en [console.groq.com/keys](https://console.groq.com/keys))
3. Escribe tu **tema de investigación**
4. Selecciona los **cuartiles** a generar
5. Haz clic en **🚀 Generar** y descarga los archivos `.docx`

---

## 💻 Instalación local

```bash
# 1. Clonar el repositorio
git clone https://github.com/tu-usuario/revisor-sistematico-bot.git
cd revisor-sistematico-bot

# 2. Crear entorno virtual (recomendado)
python -m venv venv
source venv/bin/activate        # Linux/Mac
# venv\Scripts\activate         # Windows

# 3. Instalar dependencias
pip install -r requirements.txt

# 4. Ejecutar
streamlit run app.py
```

---

## 🔑 API Keys necesarias

| Servicio | Link | Precio |
|---------|------|--------|
| **Groq** (LLM) | [console.groq.com/keys](https://console.groq.com/keys) | **Gratis** |

Las 10 bases de datos académicas son de acceso libre y no requieren API key.

---

## 📁 Estructura del proyecto

```
revisor-sistematico-bot/
├── app.py              # Interfaz Streamlit
├── bot.py              # Lógica principal (búsqueda + generación)
├── requirements.txt    # Dependencias Python
├── .streamlit/
│   └── config.toml     # Configuración de Streamlit
└── README.md
```

---

## 🌐 Deploy en Streamlit Cloud

1. Haz fork de este repositorio en tu cuenta de GitHub
2. Ve a [share.streamlit.io](https://share.streamlit.io)
3. Conecta tu repositorio
4. En **Main file path** pon `app.py`
5. ¡Listo! La app se desplegará automáticamente

> **Nota:** La API key de Groq se ingresa directamente en la interfaz (no como secret), así que no necesitas configurar nada extra en Streamlit Cloud.

---

## 📊 Cuartiles disponibles

| Cuartil | Referencias | Secciones |
|---------|------------|-----------|
| **Q1** | 80 | Introducción, Marco Teórico, Metodología, Resultados, Discusión, Implicaciones, Conclusiones |
| **Q2** | 50 | Introducción, Revisión de Literatura, Metodología, Resultados, Discusión, Conclusiones |
| **Q3** | 35 | Introducción, Revisión de Literatura, Metodología, Resultados y Discusión, Conclusiones |
| **Q4** | 20 | Introducción, Revisión de Literatura, Análisis, Conclusiones |

---

## 📝 Licencia

MIT License — libre para uso personal y académico.

---

*Generado con RevisorSistematicoBot v1 · APA 7 · 10 Bases de Datos*
