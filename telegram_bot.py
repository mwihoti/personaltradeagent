import requests
import threading
import time
from datetime import datetime
from config import TELEGRAM_TOKEN, TELEGRAM_CHAT_ID, DASHBOARD_URL

_offset = 0
_handlers: dict = {}

BASE = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}"


def _send(message: str, reply_markup: dict | None = None):
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        return
    _send_to(TELEGRAM_CHAT_ID, message, reply_markup)


def _send_to(chat_id, message: str, reply_markup: dict | None = None):
    if not TELEGRAM_TOKEN:
        return
    payload = {
        'chat_id':    chat_id,
        'text':       message,
        'parse_mode': 'HTML',
    }
    if reply_markup:
        payload['reply_markup'] = reply_markup
    try:
        requests.post(f"{BASE}/sendMessage", json=payload, timeout=10)
    except Exception as e:
        print(f"Telegram send error: {e}")


def _webapp_keyboard() -> dict | None:
    """Inline keyboard with a Web App button — only if DASHBOARD_URL is configured."""
    if not DASHBOARD_URL:
        return None
    return {
        "inline_keyboard": [[{
            "text": "📊 Open Dashboard",
            "web_app": {"url": DASHBOARD_URL}
        }]]
    }


def set_menu_button():
    """
    Set a persistent 'Dashboard' button in the Telegram chat input bar.
    Requires DASHBOARD_URL to be set to a valid HTTPS URL.
    Call once on bot startup.
    """
    if not TELEGRAM_TOKEN or not DASHBOARD_URL:
        return
    try:
        resp = requests.post(
            f"{BASE}/setChatMenuButton",
            json={
                "menu_button": {
                    "type": "web_app",
                    "text": "📊 Dashboard",
                    "web_app": {"url": DASHBOARD_URL},
                }
            },
            timeout=10,
        )
        if resp.json().get("ok"):
            print(f"📊 Mini App menu button set → {DASHBOARD_URL}")
        else:
            print(f"Menu button warning: {resp.json().get('description')}")
    except Exception as e:
        print(f"set_menu_button error: {e}")


def register_handler(command: str, func):
    """Register a callback for a /command. func() must return a string."""
    _handlers[command.lstrip('/')] = func


def _poll_loop():
    global _offset
    while True:
        try:
            resp = requests.get(
                f"{BASE}/getUpdates",
                params={'offset': _offset, 'timeout': 30},
                timeout=35,
            )
            for update in resp.json().get('result', []):
                _offset = update['update_id'] + 1

                # Handle inline button callbacks (WebApp data)
                if 'web_app_data' in update.get('message', {}):
                    continue

                msg     = update.get('message', {})
                text    = msg.get('text', '').strip()
                chat_id = msg.get('chat', {}).get('id')
                if not text.startswith('/') or not chat_id:
                    continue

                cmd = text.split()[0][1:].split('@')[0].lower()

                if cmd == 'dashboard':
                    if DASHBOARD_URL:
                        _send_to(
                            chat_id,
                            "📊 <b>Trade Bot Dashboard</b>\nTap the button to open:",
                            _webapp_keyboard(),
                        )
                    else:
                        _send_to(chat_id, "⚠️ DASHBOARD_URL not set in .env — set it to your HTTPS dashboard URL.")
                elif cmd in _handlers:
                    try:
                        reply = _handlers[cmd]()
                        _send_to(chat_id, reply)
                    except Exception as e:
                        _send_to(chat_id, f"❌ Error: {e}")
                else:
                    _send_to(chat_id, "Unknown command. Try /help")
        except Exception:
            time.sleep(5)


def start_command_listener():
    if not TELEGRAM_TOKEN:
        return
    set_menu_button()
    t = threading.Thread(target=_poll_loop, daemon=True)
    t.start()
    print("📱 Telegram command listener started")


# ── Outbound notifications ────────────────────────────────────────────────────

def notify_bot_started(starting_balance: float):
    keyboard = _webapp_keyboard()
    _send(
        f"🤖 <b>AI Trade Bot Started — Phase 2</b>\n"
        f"💰 Balance: <b>${starting_balance:.2f}</b>\n"
        f"🕒 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
        f"Commands: /status /prices /analyze /macro /sentiment /dashboard /help",
        reply_markup=keyboard,
    )


def notify_trade_executed(action: str, symbol: str, price: float, quantity: float,
                          stop_loss: float, take_profit: float,
                          confidence: int, reasoning: str):
    emoji = "🟢" if action == "BUY" else "🔴"
    sl_tp = (f"\nSL: <b>${stop_loss:,.4f}</b> | TP: <b>${take_profit:,.4f}</b>"
             if action == "BUY" else "")
    _send(
        f"{emoji} <b>{action} {symbol}</b>\n"
        f"Price: <b>${price:,.4f}</b>\n"
        f"Qty: {quantity:.6f}"
        f"{sl_tp}\n"
        f"Confidence: {confidence}%\n"
        f"💬 {reasoning}",
        reply_markup=_webapp_keyboard(),
    )


def notify_stop_loss(symbol: str, price: float, pnl: float):
    _send(
        f"🛑 <b>STOP LOSS — {symbol}</b>\n"
        f"Exit: <b>${price:,.4f}</b>\n"
        f"PnL: <b>${pnl:.4f}</b>"
    )


def notify_take_profit(symbol: str, price: float, pnl: float):
    _send(
        f"🎯 <b>TAKE PROFIT — {symbol}</b>\n"
        f"Exit: <b>${price:,.4f}</b>\n"
        f"PnL: <b>+${pnl:.4f}</b>"
    )


def notify_market_alert(symbol: str, price: float, rsi: float, signal: str):
    _send(
        f"⚠️ <b>Market Alert — {symbol}</b>\n"
        f"Price: ${price:,.4f}\n"
        f"RSI: {rsi}\n"
        f"{signal}"
    )


def notify_error(error_msg: str):
    _send(
        f"❌ <b>Bot Error</b>\n"
        f"<code>{error_msg[:500]}</code>\n"
        f"🕒 {datetime.now().strftime('%H:%M:%S')}"
    )


def notify_daily_summary(cash: float, starting_balance: float,
                         total_trades: int, win_rate: float, trade_log: list):
    pnl     = cash - starting_balance
    pnl_pct = (pnl / starting_balance) * 100 if starting_balance else 0
    sign    = "+" if pnl >= 0 else ""
    recent  = trade_log[-3:] if trade_log else []

    recent_text = ""
    for t in recent:
        t_sign = "+" if t['pnl'] >= 0 else ""
        recent_text += f"\n  {t['action']} {t['symbol']}: {t_sign}${t['pnl']:.4f}"

    _send(
        f"📊 <b>Hourly Summary</b>\n"
        f"💰 Balance: <b>${cash:.4f}</b>\n"
        f"📈 PnL: <b>{sign}${pnl:.4f} ({sign}{pnl_pct:.2f}%)</b>\n"
        f"🎯 Trades: {total_trades} | Win Rate: {win_rate:.1f}%"
        + (f"\n\nRecent:{recent_text}" if recent_text else ""),
        reply_markup=_webapp_keyboard(),
    )
