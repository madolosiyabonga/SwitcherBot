from __future__ import annotations

import time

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
.cta {
    width: 100%;
    border-radius: 999px;
    font-weight: 700;
}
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

if "page" not in st.session_state:
    st.session_state.page = "home"
if "bot_running" not in st.session_state:
    st.session_state.bot_running = False
if "last_result" not in st.session_state:
    st.session_state.last_result = None

st.markdown(CSS, unsafe_allow_html=True)


def goto(page: str):
    st.session_state.page = page
    st.rerun()


def build_bot_config() -> BotConfig:
    return BotConfig(
        terminal_path=st.session_state.get("terminal_path", r"C:\Program Files\MetaTrader 5\terminal64.exe"),
        symbols=[s.strip() for s in st.session_state.get("symbols", "XAUUSD").split(",") if s.strip()],
        telegram_token=st.session_state.get("telegram_token", ""),
        telegram_chat_id=st.session_state.get("telegram_chat_id", ""),
        risk=float(st.session_state.get("risk", 0.1)),
    )


def home_page():
    st.markdown("<div class='hero-card'>", unsafe_allow_html=True)
    st.markdown("<div style='font-size:4rem'>🧠⚡</div>", unsafe_allow_html=True)
    st.markdown("<div class='title'>SwitcherBot</div>", unsafe_allow_html=True)
    st.markdown("<p class='subtitle'>Automated MT5 order-block execution</p>", unsafe_allow_html=True)
    st.markdown("</div>", unsafe_allow_html=True)
    st.write("")
    if st.button("START TRADING", use_container_width=True, type="primary"):
        goto("connect")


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


if st.session_state.page == "home":
    home_page()
elif st.session_state.page == "connect":
    connect_page()
else:
    running_page()
