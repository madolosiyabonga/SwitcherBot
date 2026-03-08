# SwitcherBot

Three-page Streamlit UI for the provided MT5 order-block trading bot.

## Run

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Pages

- **Start Trading** splash page
- **Connect Broker** form for MT5 + Telegram settings
- **Bot Is Running** page to run scans and review latest signals/trades

## Trading Logic

The trading strategy from the provided script is preserved in `trading_logic.py`:

- order-block detection
- dual timeframe analysis (M5/M15)
- risk-based lot sizing
- MT5 market order execution with SL/TP
- Telegram signal and execution notifications
