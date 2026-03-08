from __future__ import annotations

import io
import os
import time
import zipfile
from pathlib import Path

import streamlit as st

from trading_logic import BotConfig, TradingBot

st.set_page_config(page_title="SwitcherBot", page_icon="🤖", layout="centered")


CSS = """
<style>
.stApp {
    background: radial-gradient(circle at top, #1a2942, #0b0d15 60%);
    color: #eef4ff;
}
.hero-card {
    border: 1px solid rgba(64,155,255,.28);
    border-radius: 24px;
    padding: 28px;
    background: rgba(12,16,28,.82);
    box-shadow: 0 12px 40px rgba(0,0,0,.35);
    text-align: center;
}
.title {
    font-size: 2.2rem;
    font-weight: 800;
    margin: .2rem 0;
}
.subtitle { color: #98a7c4; }
.run-pill {
    background: rgba(42, 212, 140, 0.18);
    color: #7cf7c4;
    border-radius: 999px;
    padding: 6px 14px;
    display: inline-block;
    font-weight: 700;
}
.log-box {
    background: rgba(255,255,255,.04);
    border: 1px solid rgba(255,255,255,.08);
    border-radius: 14px;
    padding: 12px;
    margin-top: 8px;
}
</style>
"""

st.markdown(CSS, unsafe_allow_html=True)

if "page" not in st.session_state:
    st.session_state.page = "login"
if "bot_running" not in st.session_state:
    st.session_state.bot_running = False
if "last_result" not in st.session_state:
    st.session_state.last_result = None
if "authenticated" not in st.session_state:
    st.session_state.authenticated = False


def goto(page: str):
    st.session_state.page = page
    st.rerun()


def get_login_creds() -> tuple[str, str]:
    default_user = os.getenv("SWITCHERBOT_USER", "admin")
    default_pass = os.getenv("SWITCHERBOT_PASS", "admin123")

    secret_user = getattr(st, "secrets", {}).get("auth_user", default_user)
    secret_pass = getattr(st, "secrets", {}).get("auth_pass", default_pass)
    return secret_user, secret_pass


def build_bot_config() -> BotConfig:
    return BotConfig(
        terminal_path=st.session_state.get("terminal_path", r"C:\Program Files\MetaTrader 5\terminal64.exe"),
        symbols=[s.strip() for s in st.session_state.get("symbols", "XAUUSD").split(",") if s.strip()],
        telegram_token=st.session_state.get("telegram_token", ""),
        telegram_chat_id=st.session_state.get("telegram_chat_id", ""),
        risk=float(st.session_state.get("risk", 0.1)),
    )


def build_source_zip() -> bytes:
    keep = ["app.py", "trading_logic.py", "requirements.txt", "README.md"]
    data = io.BytesIO()
    with zipfile.ZipFile(data, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for file_name in keep:
            p = Path(file_name)
            if p.exists():
                zf.writestr(file_name, p.read_text(encoding="utf-8"))
    return data.getvalue()


def login_page():
    st.markdown("<div class='hero-card'>", unsafe_allow_html=True)
    st.markdown("<div class='title'>🔐 SwitcherBot Login</div>", unsafe_allow_html=True)
    st.markdown("<p class='subtitle'>Sign in to access the bot dashboard.</p>", unsafe_allow_html=True)
    st.markdown("</div>", unsafe_allow_html=True)

    with st.form("login_form"):
        user = st.text_input("Username")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("LOGIN", use_container_width=True, type="primary")

    if submitted:
        expected_user, expected_pass = get_login_creds()
        if user == expected_user and password == expected_pass:
            st.session_state.authenticated = True
            goto("home")
        else:
            st.error("Invalid credentials.")

    st.caption("Default login: admin / admin123 (set SWITCHERBOT_USER and SWITCHERBOT_PASS to change).")


def home_page():
    st.markdown("<div class='hero-card'>", unsafe_allow_html=True)
    st.markdown("<div style='font-size:4rem'>🧠⚡</div>", unsafe_allow_html=True)
    st.markdown("<div class='title'>SwitcherBot</div>", unsafe_allow_html=True)
    st.markdown("<p class='subtitle'>Automated MT5 order-block execution</p>", unsafe_allow_html=True)
    st.markdown("</div>", unsafe_allow_html=True)

    st.write("")
    if st.button("START TRADING", use_container_width=True, type="primary"):
        goto("connect")

    st.write("")
    st.markdown("### Downloadable app package")
    st.download_button(
        "Download SwitcherBot Source (.zip)",
        data=build_source_zip(),
        file_name="SwitcherBot.zip",
        mime="application/zip",
        use_container_width=True,
    )

    if st.button("Logout", use_container_width=True):
        st.session_state.authenticated = False
        goto("login")


def connect_page():
    st.markdown("## CONNECT BROKER")
    st.text_input("Broker Server", key="broker_server", placeholder="e.g. FBS-Real 3")
    st.text_input("MT5 Login ID", key="login_id")
    st.text_input("MT5 Password", key="password", type="password")
    st.text_input("MT5 Terminal Path", key="terminal_path", value=r"C:\Program Files\MetaTrader 5\terminal64.exe")
    st.text_input("Symbols (comma-separated)", key="symbols", value="XAUUSD")
    st.text_input("Telegram Token", key="telegram_token")
    st.text_input("Telegram Chat ID", key="telegram_chat_id", placeholder="@codesynlabs")
    st.number_input("Risk per trade", key="risk", value=0.1, min_value=0.01, step=0.01)

    col1, col2 = st.columns(2)
    with col1:
        if st.button("← Back", use_container_width=True):
            goto("home")
    with col2:
        if st.button("CONTINUE", type="primary", use_container_width=True):
            goto("running")


def running_page():
    st.markdown("## BOT IS RUNNING")
    st.markdown("<span class='run-pill'>LIVE TRADING ACTIVE</span>", unsafe_allow_html=True)

    c1, c2 = st.columns(2)
    with c1:
        if st.button("Run One Scan", use_container_width=True, type="primary", disabled=st.session_state.bot_running):
            st.session_state.bot_running = True
            with st.spinner("Scanning markets and executing orders..."):
                bot = TradingBot(build_bot_config())
                st.session_state.last_result = bot.run_bot_once()
                time.sleep(0.3)
            st.session_state.bot_running = False
            st.rerun()
    with c2:
        if st.button("STOP BOT", use_container_width=True):
            st.session_state.bot_running = False

    result = st.session_state.last_result
    if result:
        st.markdown("### Latest Session")
        if result.get("ok"):
            st.markdown(
                f"<div class='log-box'>Started: {result['started_at']} | Account: {result['account']}<br>"
                f"Signals: {len(result['signals'])} | Executed: {', '.join(result['traded']) if result['traded'] else 'None'}</div>",
                unsafe_allow_html=True,
            )
            for sig in result["signals"]:
                st.markdown(
                    f"<div class='log-box'>{sig['direction']} {sig['symbol']} @ {sig['entry']} | "
                    f"SL {sig['sl']} | TP1 {sig['tp1']} | Lot {sig['lot']}</div>",
                    unsafe_allow_html=True,
                )
        else:
            st.error(result.get("error", "Unknown MT5 error"))

    if st.button("Back to Connect", use_container_width=True):
        goto("connect")


if not st.session_state.authenticated:
    login_page()
elif st.session_state.page == "home":
    home_page()
elif st.session_state.page == "connect":
    connect_page()
else:
    running_page()
