"""Core trading logic for SwitcherBot.

This module keeps the trading workflow from the provided script while making
configuration injectable from the UI layer.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

import MetaTrader5 as mt5
import pandas as pd
import requests


@dataclass
class BotConfig:
    terminal_path: str = r"C:\Program Files\MetaTrader 5\terminal64.exe"
    symbols: list[str] = field(default_factory=lambda: ["XAUUSD"])
    candles: int = 1500
    risk: float = 0.02 * 5
    sl_buffer: float = 0.5
    entry_tolerance: float = 2.0
    telegram_token: str = ""
    telegram_chat_id: str = ""
    pair_config: dict[str, dict[str, float]] = field(
        default_factory=lambda: {
            "XAUUSD": {"max_sl": 6.0, "max_tp": 12.0},
            "USDJPY": {"max_sl": 0.40, "max_tp": 0.80},
            "GBPUSD": {"max_sl": 0.0050, "max_tp": 0.0100},
            "DE40": {"max_sl": 20.0, "max_tp": 40.0},
        }
    )
    magic_number: int = 714088
    slippage_points: int = 50


class TradingBot:
    def __init__(self, config: Optional[BotConfig] = None):
        self.config = config or BotConfig()

    def send_telegram(self, message: str) -> None:
        if not self.config.telegram_token or not self.config.telegram_chat_id:
            return
        try:
            url = f"https://api.telegram.org/bot{self.config.telegram_token}/sendMessage"
            data = {"chat_id": self.config.telegram_chat_id, "text": message}
            requests.post(url, data=data, timeout=5)
        except Exception as exc:  # network/telegram errors should not stop bot
            print(f"Telegram error: {exc}")

    def fetch_data(self, symbol: str, tf: int) -> Optional[pd.DataFrame]:
        rates = mt5.copy_rates_from_pos(symbol, tf, 0, self.config.candles)
        if rates is None or len(rates) == 0:
            return None
        df = pd.DataFrame(rates)
        df["time"] = pd.to_datetime(df["time"], unit="s")
        return df

    @staticmethod
    def find_order_blocks(df: pd.DataFrame, direction: str) -> list[tuple[float, float]]:
        """Bullish OB = last bearish before strong bullish impulse.
        Bearish OB = last bullish before strong bearish impulse.
        """
        obs: list[tuple[float, float]] = []
        bodies = (df["close"] - df["open"]).abs()
        mean_body = bodies.mean()

        for i in range(2, len(df) - 1):
            c = df.iloc[i]

            if direction == "BUY" and c["close"] < c["open"]:
                nxt = df.iloc[i + 1]
                if (
                    nxt["close"] > nxt["high"] - 0.2 * (nxt["high"] - nxt["low"])
                    and (nxt["close"] - c["low"]) > 1.5 * mean_body
                ):
                    obs.append((float(min(c["open"], c["close"])), float(max(c["open"], c["close"]))))

            elif direction == "SELL" and c["close"] > c["open"]:
                nxt = df.iloc[i + 1]
                if (
                    nxt["close"] < nxt["low"] + 0.2 * (nxt["high"] - nxt["low"])
                    and (c["high"] - nxt["close"]) > 1.5 * mean_body
                ):
                    obs.append((float(min(c["open"], c["close"])), float(max(c["open"], c["close"]))))

        return obs[-3:]

    def trade_setup(self, symbol: str, direction: str, df: pd.DataFrame) -> Optional[dict]:
        obs = self.find_order_blocks(df, direction)
        if not obs:
            return None

        price_now = float(df["close"].iloc[-1])
        last_candle = df.iloc[-1]

        for low, high in reversed(obs):
            if low - self.config.entry_tolerance <= price_now <= high + self.config.entry_tolerance:
                if direction == "BUY" and last_candle["close"] > last_candle["open"]:
                    entry_price = price_now
                    sl_price = low - self.config.sl_buffer
                    if sl_price >= entry_price:
                        sl_price = entry_price - self.config.sl_buffer
                elif direction == "SELL" and last_candle["close"] < last_candle["open"]:
                    entry_price = price_now
                    sl_price = high + self.config.sl_buffer
                    if sl_price <= entry_price:
                        sl_price = entry_price + self.config.sl_buffer
                else:
                    continue

                risk_dist = abs(entry_price - sl_price)
                if risk_dist <= 0:
                    continue

                cfg = self.config.pair_config.get(symbol, {})
                max_sl = cfg.get("max_sl")
                max_tp = cfg.get("max_tp")

                if max_sl and risk_dist > max_sl:
                    continue

                rrs = [1.2, 1.6, 2.0]
                if direction == "BUY":
                    tps = [entry_price + min(risk_dist * rr, max_tp or 9999) for rr in rrs]
                else:
                    tps = [entry_price - min(risk_dist * rr, max_tp or 9999) for rr in rrs]

                info = mt5.symbol_info(symbol)
                if not info:
                    return None
                digits = info.digits

                entry_price = round(entry_price, digits)
                sl_price = round(sl_price, digits)
                tps = [round(tp, digits) for tp in tps]
                lot = max(0.01, round(self.config.risk / risk_dist, 2))

                return {
                    "symbol": symbol,
                    "direction": direction,
                    "entry": entry_price,
                    "sl": sl_price,
                    "tp1": tps[0],
                    "tp2": tps[1],
                    "tp3": tps[2],
                    "lot": lot,
                }
        return None

    def analyze(self, symbol: str) -> Optional[dict]:
        setups = []
        for tf in [mt5.TIMEFRAME_M5, mt5.TIMEFRAME_M15]:
            df = self.fetch_data(symbol, tf)
            if df is None or len(df) < 50:
                continue

            buy_setup = self.trade_setup(symbol, "BUY", df)
            sell_setup = self.trade_setup(symbol, "SELL", df)

            if buy_setup:
                setups.append(buy_setup)
            if sell_setup:
                setups.append(sell_setup)

        return setups[-1] if setups else None

    @staticmethod
    def get_min_stop(info) -> float:
        return (getattr(info, "trade_stops_level", 0) or 0) * info.point

    @staticmethod
    def ensure_symbol(symbol: str):
        info = mt5.symbol_info(symbol)
        if info is None or not info.visible:
            if not mt5.symbol_select(symbol, True):
                return None
            info = mt5.symbol_info(symbol)
        return info

    def place_order(self, setup: dict) -> bool:
        symbol = setup["symbol"]
        direction = setup["direction"]
        lot = float(setup["lot"])
        sl = float(setup["sl"])
        tp = float(setup["tp1"])

        info = self.ensure_symbol(symbol)
        if info is None:
            return False

        digits = info.digits
        min_stop = self.get_min_stop(info)
        tick = mt5.symbol_info_tick(symbol)
        if tick is None:
            return False

        if direction == "BUY":
            order_type = mt5.ORDER_TYPE_BUY
            price = tick.ask
        else:
            order_type = mt5.ORDER_TYPE_SELL
            price = tick.bid

        price = round(price, digits)
        sl = round(sl, digits)
        tp = round(tp, digits)

        if min_stop > 0 and (abs(price - sl) < min_stop or abs(price - tp) < min_stop):
            self.send_telegram(f"🚫 {symbol} SL/TP too close. Price={price}, SL={sl}, TP={tp}")
            return False

        base_req = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": lot,
            "type": order_type,
            "price": price,
            "sl": sl,
            "tp": tp,
            "deviation": self.config.slippage_points,
            "magic": self.config.magic_number,
            "comment": "AutoBot_OB",
            "type_time": mt5.ORDER_TIME_GTC,
        }

        for fill in (mt5.ORDER_FILLING_FOK, mt5.ORDER_FILLING_IOC):
            req = dict(base_req)
            req["type_filling"] = fill
            result = mt5.order_send(req)
            if result and result.retcode == mt5.TRADE_RETCODE_DONE:
                self.send_telegram(f"✅ Trade placed: {direction} {symbol} {lot} @ {price} (Order #{result.order})")
                return True

        self.send_telegram(f"❌ Failed to execute {direction} on {symbol}")
        return False

    def run_bot_once(self) -> dict:
        if not mt5.initialize(path=self.config.terminal_path):
            return {"ok": False, "error": f"MT5 init failed: {mt5.last_error()}"}

        acct = mt5.account_info()
        acct_id = acct.login if acct else "Unknown"

        traded: list[str] = []
        signals: list[dict] = []

        for symbol in self.config.symbols:
            signal = self.analyze(symbol)
            if signal:
                signals.append(signal)
                msg = (
                    f"📡 Signal: {signal['direction']} {signal['symbol']}\n"
                    f"Entry(ref): {signal['entry']} | SL: {signal['sl']}\n"
                    f"TP1: {signal['tp1']} | TP2: {signal['tp2']} | TP3: {signal['tp3']}\n"
                    f"Lot: {signal['lot']}"
                )
                self.send_telegram(msg)
                if self.place_order(signal):
                    traded.append(symbol)

        mt5.shutdown()
        return {
            "ok": True,
            "started_at": datetime.now().strftime("%H:%M:%S"),
            "account": acct_id,
            "signals": signals,
            "traded": traded,
        }
