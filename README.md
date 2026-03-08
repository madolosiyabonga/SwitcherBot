# SwitcherBot

Secure Streamlit dashboard for the MT5 order-block trading bot, with login, broker setup, and live-run pages.

## Run

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Login

The app opens on a login page.

- Default username: `admin`
- Default password: `admin123`

Override credentials with environment variables:

```bash
export SWITCHERBOT_USER="your_user"
export SWITCHERBOT_PASS="your_pass"
```

## Pages

- **Login**: secure entry to the dashboard
- **Start Trading**: splash page + downloadable source package (`SwitcherBot.zip`)
- **Connect Broker**: MT5 + Telegram settings
- **Bot Is Running**: run a scan and review latest signals/trades

## Trading Logic

The trading strategy from your provided script is preserved in `trading_logic.py`:

- order-block detection
- dual timeframe analysis (M5/M15)
- risk-based lot sizing
- MT5 market order execution with SL/TP
- Telegram signal and execution notifications
