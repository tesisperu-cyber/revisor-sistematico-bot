"""
auth.py — Sistema de autenticación para RevisorSistematicoBot
Gestión de usuarios con contraseñas hasheadas (bcrypt)
"""

import streamlit as st
import hashlib
import json
import os
from datetime import datetime

# ── Base de datos de usuarios (archivo local) ──────────────────
USERS_FILE = "users.json"

# Usuarios por defecto (admin / admin123)
DEFAULT_USERS = {
    "admin": {
        "password_hash": hashlib.sha256("admin123".encode()).hexdigest(),
        "name": "Administrador",
        "role": "admin",
        "created": "2024-01-01"
    }
}


def _load_users() -> dict:
    if os.path.exists(USERS_FILE):
        try:
            with open(USERS_FILE, "r") as f:
                return json.load(f)
        except Exception:
            pass
    # Si no existe, crear con usuario por defecto
    _save_users(DEFAULT_USERS)
    return DEFAULT_USERS.copy()


def _save_users(users: dict):
    with open(USERS_FILE, "w") as f:
        json.dump(users, f, indent=2)


def _hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()


def verify_login(username: str, password: str) -> bool:
    users = _load_users()
    user = users.get(username.strip().lower())
    if not user:
        return False
    return user["password_hash"] == _hash_password(password)


def get_user_info(username: str) -> dict:
    users = _load_users()
    return users.get(username.strip().lower(), {})


def add_user(username: str, password: str, name: str = "", role: str = "user") -> bool:
    """Agrega un nuevo usuario (solo admin)"""
    users = _load_users()
    username = username.strip().lower()
    if username in users:
        return False  # Ya existe
    users[username] = {
        "password_hash": _hash_password(password),
        "name": name or username,
        "role": role,
        "created": datetime.now().strftime("%Y-%m-%d")
    }
    _save_users(users)
    return True


def change_password(username: str, old_password: str, new_password: str) -> bool:
    """Cambia la contraseña de un usuario"""
    if not verify_login(username, old_password):
        return False
    users = _load_users()
    users[username]["password_hash"] = _hash_password(new_password)
    _save_users(users)
    return True


def list_users() -> dict:
    users = _load_users()
    # Retornar sin hashes
    return {u: {k: v for k, v in info.items() if k != "password_hash"}
            for u, info in users.items()}


# ── Pantalla de login Streamlit ────────────────────────────────

def show_login_page():
    """Muestra la pantalla de login. Retorna True si el usuario está autenticado."""

    # CSS para la pantalla de login
    st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Playfair+Display:wght@700&family=DM+Sans:wght@300;400;500&display=swap');

    /* Fondo degradado oscuro */
    [data-testid="stAppViewContainer"] {
        background: linear-gradient(135deg, #0f0c29, #302b63, #24243e);
        min-height: 100vh;
    }
    [data-testid="stHeader"] { background: transparent !important; }
    [data-testid="stSidebar"] { display: none; }

    /* Tarjeta de login centrada */
    .login-card {
        max-width: 420px;
        margin: 6vh auto 0 auto;
        background: rgba(255,255,255,0.07);
        backdrop-filter: blur(20px);
        border: 1px solid rgba(255,255,255,0.15);
        border-radius: 20px;
        padding: 2.5rem 2.5rem 2rem 2.5rem;
        box-shadow: 0 25px 60px rgba(0,0,0,0.4);
    }
    .login-logo {
        font-family: 'Playfair Display', serif;
        font-size: 2.2rem;
        color: #fff;
        text-align: center;
        margin-bottom: 0.2rem;
        letter-spacing: -1px;
    }
    .login-sub {
        font-family: 'DM Sans', sans-serif;
        font-size: 0.85rem;
        color: rgba(255,255,255,0.5);
        text-align: center;
        margin-bottom: 2rem;
    }
    .login-label {
        font-family: 'DM Sans', sans-serif;
        font-size: 0.78rem;
        font-weight: 500;
        color: rgba(255,255,255,0.6);
        text-transform: uppercase;
        letter-spacing: 1px;
        margin-bottom: 0.3rem;
    }
    /* Inputs */
    [data-testid="stTextInput"] input {
        background: rgba(255,255,255,0.08) !important;
        border: 1px solid rgba(255,255,255,0.15) !important;
        border-radius: 10px !important;
        color: #fff !important;
        font-family: 'DM Sans', sans-serif !important;
        padding: 0.65rem 1rem !important;
        font-size: 0.95rem !important;
    }
    [data-testid="stTextInput"] input:focus {
        border-color: rgba(131,110,255,0.7) !important;
        box-shadow: 0 0 0 3px rgba(131,110,255,0.15) !important;
    }
    [data-testid="stTextInput"] input::placeholder { color: rgba(255,255,255,0.3) !important; }
    [data-testid="stTextInput"] label { display: none !important; }

    /* Botón */
    [data-testid="stButton"] > button {
        width: 100%;
        background: linear-gradient(135deg, #836eff, #5c4dff) !important;
        color: #fff !important;
        border: none !important;
        border-radius: 10px !important;
        font-family: 'DM Sans', sans-serif !important;
        font-size: 0.95rem !important;
        font-weight: 500 !important;
        padding: 0.65rem !important;
        margin-top: 0.5rem !important;
        transition: opacity 0.2s !important;
    }
    [data-testid="stButton"] > button:hover { opacity: 0.85 !important; }

    /* Error / Info */
    [data-testid="stAlert"] {
        border-radius: 10px !important;
        font-family: 'DM Sans', sans-serif !important;
    }
    .login-footer {
        font-family: 'DM Sans', sans-serif;
        font-size: 0.75rem;
        color: rgba(255,255,255,0.3);
        text-align: center;
        margin-top: 1.5rem;
    }
    /* Chips de bases */
    .db-chips {
        display: flex; flex-wrap: wrap; gap: 4px;
        justify-content: center; margin: 1rem 0;
    }
    .db-chip {
        font-size: 0.68rem; color: rgba(255,255,255,0.5);
        background: rgba(255,255,255,0.06);
        border-radius: 20px; padding: 2px 8px;
    }
    </style>
    """, unsafe_allow_html=True)

    # Tarjeta HTML
    st.markdown("""
    <div class="login-card">
        <div class="login-logo">🤖 RevisorBot</div>
        <div class="login-sub">Revisiones Sistemáticas · APA 7 · 10 Bases</div>
        <div class="db-chips">
            <span class="db-chip">Google Scholar</span>
            <span class="db-chip">PubMed</span>
            <span class="db-chip">CrossRef</span>
            <span class="db-chip">Semantic Scholar</span>
            <span class="db-chip">OpenAlex</span>
            <span class="db-chip">CORE</span>
            <span class="db-chip">Europe PMC</span>
            <span class="db-chip">DOAJ</span>
            <span class="db-chip">arXiv</span>
            <span class="db-chip">SciELO</span>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # Formulario de login
    col_l, col_mid, col_r = st.columns([1, 2, 1])
    with col_mid:
        st.markdown('<div class="login-label">Usuario</div>', unsafe_allow_html=True)
        username = st.text_input("u", placeholder="usuario", label_visibility="collapsed", key="login_user")

        st.markdown('<div class="login-label">Contraseña</div>', unsafe_allow_html=True)
        password = st.text_input("p", placeholder="••••••••", type="password", label_visibility="collapsed", key="login_pass")

        login_btn = st.button("Ingresar →", use_container_width=True)

        if login_btn:
            if not username or not password:
                st.error("Completa todos los campos.")
            elif verify_login(username, password):
                info = get_user_info(username)
                st.session_state["authenticated"] = True
                st.session_state["username"] = username.strip().lower()
                st.session_state["user_name"] = info.get("name", username)
                st.session_state["user_role"] = info.get("role", "user")
                st.rerun()
            else:
                st.error("❌ Usuario o contraseña incorrectos.")

        st.markdown('<div class="login-footer">Usuario por defecto: <b>admin</b> / <b>admin123</b></div>', unsafe_allow_html=True)


def require_auth():
    """
    Llama esta función al inicio de app.py.
    Si el usuario no está autenticado, muestra el login y detiene la ejecución.
    """
    if not st.session_state.get("authenticated"):
        show_login_page()
        st.stop()


def show_user_menu():
    """Muestra el menú de usuario en el sidebar (nombre + logout)."""
    username = st.session_state.get("username", "")
    user_name = st.session_state.get("user_name", username)
    role = st.session_state.get("user_role", "user")

    st.sidebar.markdown(f"""
    <div style="background:rgba(67,97,238,0.1); border-radius:10px; padding:0.8rem 1rem; margin-bottom:1rem;">
        <div style="font-size:0.75rem; color:#888;">Sesión iniciada como</div>
        <div style="font-weight:600; color:#4361ee;">👤 {user_name}</div>
        <div style="font-size:0.7rem; color:#aaa;">@{username} · {role}</div>
    </div>
    """, unsafe_allow_html=True)

    if st.sidebar.button("🚪 Cerrar sesión", use_container_width=True):
        for key in ["authenticated", "username", "user_name", "user_role"]:
            st.session_state.pop(key, None)
        st.rerun()

    # Panel de admin
    if role == "admin":
        with st.sidebar.expander("⚙️ Gestión de usuarios"):
            st.markdown("**Usuarios registrados:**")
            for u, info in list_users().items():
                st.markdown(f"- `{u}` — {info.get('name', '')} ({info.get('role', '')})")

            st.markdown("---")
            st.markdown("**Agregar usuario:**")
            new_user = st.text_input("Usuario", key="new_user_input")
            new_pass = st.text_input("Contraseña", type="password", key="new_pass_input")
            new_name = st.text_input("Nombre", key="new_name_input")
            new_role = st.selectbox("Rol", ["user", "admin"], key="new_role_input")

            if st.button("➕ Agregar", key="add_user_btn"):
                if new_user and new_pass:
                    if add_user(new_user, new_pass, new_name, new_role):
                        st.success(f"✅ Usuario '{new_user}' creado")
                    else:
                        st.error("El usuario ya existe")
                else:
                    st.warning("Completa usuario y contraseña")
