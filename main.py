import time
from colorama import Fore, Style, init
from datetime import datetime

from config import (CHECK_INTERVAL, PAPER_TRADING, STARTING_BALANCE,
                    SYMBOLS, TIMEFRAMES, SENTIMENT_TTL, MACRO_TTL)
from data import get_market_data, has_signal
from agent import AITradeAgent
from risk import calculate_position_size, calculate_targets, is_safe_to_trade
from executor import (execute_paper_trade, check_stop_loss_take_profit,
                      print_portfolio_summary, load_portfolio)
from telegram_bot import (notify_bot_started, notify_error,
                           notify_market_alert, notify_daily_summary,
                           register_handler, start_command_listener)
from sentiment import get_sentiment
from macro import get_macro_context

init()


def run_bot():
    print(f"{Fore.CYAN}")
    print("=" * 60)
    print("🤖 AI TRADE BOT — PHASE 2")
    print(f"Mode:       {'📝 PAPER TRADING' if PAPER_TRADING else '💰 LIVE TRADING'}")
    print(f"Symbols:    {', '.join(SYMBOLS)}")
    print(f"Timeframes: {', '.join(TIMEFRAMES)}")
    print(f"Interval:   {CHECK_INTERVAL}s")
    print("=" * 60)
    print(f"{Style.RESET_ALL}")

    agent = AITradeAgent()
    last_summary_hour = -1

    # ── Caches for rate-limited external data ────────────────────────────────
    sentiment_cache: dict[str, dict] = {}  # {symbol: {data, ts}}
    macro_cache: dict = {"data": None, "ts": 0.0}

    def _get_macro() -> dict:
        now = time.time()
        if macro_cache["data"] is None or now - macro_cache["ts"] > MACRO_TTL:
            print(f"  📡 Fetching macro data (Fear & Greed, on-chain)...")
            macro_cache["data"] = get_macro_context()
            macro_cache["ts"]   = now
        return macro_cache["data"]

    def _get_sentiment(symbol: str) -> dict:
        now = time.time()
        cached = sentiment_cache.get(symbol)
        if cached is None or now - cached["ts"] > SENTIMENT_TTL:
            print(f"  📰 Fetching sentiment for {symbol}...")
            sentiment_cache[symbol] = {"data": get_sentiment(symbol), "ts": now}
        return sentiment_cache[symbol]["data"]

    # ── Telegram command handlers ─────────────────────────────────────────────
    def cmd_help():
        return (
            "🤖 <b>Trade Bot Commands</b>\n\n"
            "/status — portfolio & open positions\n"
            "/prices — live prices for all symbols\n"
            "/analyze — force market scan now\n"
            "/macro — Fear & Greed + on-chain data\n"
            "/sentiment — latest sentiment scores\n"
            "/dashboard — open web dashboard\n"
            "/help — this message"
        )

    def cmd_status():
        portfolio = load_portfolio()
        pnl     = portfolio['cash'] - portfolio.get('starting_balance', STARTING_BALANCE)
        pnl_pct = (pnl / portfolio.get('starting_balance', STARTING_BALANCE)) * 100
        sign    = "+" if pnl >= 0 else ""
        lines   = [
            f"📊 <b>Portfolio</b>",
            f"💰 Cash: <b>${portfolio['cash']:.4f}</b>",
            f"📈 PnL: <b>{sign}${pnl:.4f} ({sign}{pnl_pct:.2f}%)</b>",
            f"🎯 Trades: {portfolio['total_trades']} | "
            f"Win Rate: {(portfolio['winning_trades']/portfolio['total_trades']*100):.1f}%"
            if portfolio['total_trades'] > 0 else "🎯 Trades: 0",
        ]
        if portfolio['positions']:
            lines.append("\n<b>Open Positions:</b>")
            for sym, pos in portfolio['positions'].items():
                lines.append(f"  {sym}: {pos['quantity']:.6f} @ ${pos['entry_price']:,.4f}")
        return "\n".join(lines)

    def cmd_prices():
        lines = ["💹 <b>Live Prices</b>"]
        for symbol in SYMBOLS:
            try:
                md = get_market_data(symbol, [TIMEFRAMES[-1]])
                if md:
                    primary = list(md['timeframes'].values())[0]
                    lines.append(
                        f"  <b>{symbol}</b>: ${md['price']:,.4f} | "
                        f"RSI: {primary['rsi']} | 24h: {md['change_24h']}%"
                    )
            except Exception as e:
                lines.append(f"  {symbol}: error ({e})")
        return "\n".join(lines)

    def cmd_analyze():
        lines = [f"🧠 <b>Live Analysis</b> — {', '.join(TIMEFRAMES)}"]
        macro = _get_macro()
        for symbol in SYMBOLS:
            try:
                md = get_market_data(symbol, TIMEFRAMES)
                if not md:
                    continue
                md["sentiment"] = _get_sentiment(symbol)
                md["macro"]     = macro
                sessions = ', '.join(md['sessions'])
                primary  = list(md['timeframes'].values())[0]
                decision = agent.decide(md)
                emoji    = "🟢" if decision['action'] == 'BUY' else \
                           "🔴" if decision['action'] == 'SELL' else "⚪"
                lines.append(
                    f"\n{emoji} <b>{symbol}</b> ${md['price']:,.4f}\n"
                    f"   RSI: {primary['rsi']} | {decision['action']} "
                    f"{decision['confidence']}% | {decision['risk_level']}\n"
                    f"   {decision['reasoning'][:120]}"
                )
            except Exception as e:
                lines.append(f"\n  {symbol}: error ({e})")
        fg = macro.get("fear_greed", {})
        lines.insert(1, f"😱 Fear & Greed: {fg.get('value', 50)} ({fg.get('classification', 'Neutral')})\n")
        return "\n".join(lines)

    def cmd_macro():
        macro = _get_macro()
        fg      = macro.get("fear_greed", {})
        onchain = macro.get("onchain", {})
        lines = [
            "🌍 <b>Macro Context</b>",
            f"😱 Fear & Greed: <b>{fg.get('value', 50)}</b> — {fg.get('classification', 'Neutral')}",
        ]
        if onchain:
            lines += [
                f"⛏️ Hash Rate: {onchain.get('hash_rate_eh', 0)} EH/s",
                f"📦 Mempool: {onchain.get('mempool_size', 0):,} tx",
                f"🔗 24h Tx: {onchain.get('tx_24h', 0):,}",
            ]
        return "\n".join(lines)

    def cmd_sentiment():
        lines = ["📰 <b>Sentiment Scores</b>"]
        for symbol in SYMBOLS:
            s     = _get_sentiment(symbol)
            score = s.get("score", 0)
            sign  = "+" if score >= 0 else ""
            lines.append(
                f"  <b>{symbol}</b>: {sign}{score}/100 | {s.get('urgency','LOW')} | {s.get('summary','')[:80]}"
            )
        return "\n".join(lines)

    register_handler('help',      cmd_help)
    register_handler('status',    cmd_status)
    register_handler('prices',    cmd_prices)
    register_handler('analyze',   cmd_analyze)
    register_handler('macro',     cmd_macro)
    register_handler('sentiment', cmd_sentiment)
    start_command_listener()
    # ─────────────────────────────────────────────────────────────────────────

    notify_bot_started(STARTING_BALANCE)

    while True:
        try:
            timestamp = datetime.now().strftime("%H:%M:%S")
            print(f"\n⏰ [{timestamp}] Scanning {len(SYMBOLS)} symbols...")

            # Fetch macro once per cycle (cached internally)
            macro = _get_macro()
            fg    = macro.get("fear_greed", {})
            print(f"  😱 Fear & Greed: {fg.get('value', 50)} ({fg.get('classification', 'Neutral')})")

            for symbol in SYMBOLS:
                try:
                    market_data = get_market_data(symbol, TIMEFRAMES)
                    if not market_data:
                        continue

                    primary  = market_data['timeframes'].get(TIMEFRAMES[0], {})
                    rsi      = primary.get('rsi', 0)
                    sessions = ', '.join(market_data['sessions'])

                    fr     = market_data.get('funding_rate', {})
                    fr_val = fr.get('rate', 0.0)
                    fr_sign = '+' if fr_val >= 0 else ''
                    print(f"\n  💹 {symbol}: ${market_data['price']:,.4f} | "
                          f"RSI({TIMEFRAMES[0]}): {rsi} | "
                          f"24h: {market_data['change_24h']}% | "
                          f"Funding: {fr_sign}{fr_val}% [{fr.get('bias','NEUTRAL')}] | "
                          f"{sessions}")

                    # Inject macro + sentiment into market_data before AI call
                    market_data["macro"]     = macro
                    market_data["sentiment"] = _get_sentiment(symbol)

                    sentiment = market_data["sentiment"]
                    s_score   = sentiment.get("score", 0)
                    s_sign    = "+" if s_score >= 0 else ""
                    print(f"  📰 Sentiment: {s_sign}{s_score}/100 | {sentiment.get('urgency','LOW')}")

                    # Check stop-loss / take-profit on open positions
                    check_stop_loss_take_profit(market_data['price'], symbol)

                    # RSI extreme alerts (1h timeframe if available)
                    rsi_1h = market_data['timeframes'].get('1h', primary).get('rsi', rsi)
                    if rsi_1h < 30:
                        notify_market_alert(symbol, market_data['price'], rsi_1h,
                                            "🔥 OVERSOLD — Potential buy opportunity")
                    elif rsi_1h > 70:
                        notify_market_alert(symbol, market_data['price'], rsi_1h,
                                            "❄️ OVERBOUGHT — Potential sell signal")

                    # Skip AI call if no interesting signal (saves Groq tokens)
                    if not has_signal(market_data):
                        print(f"  ⏩ No signal on any timeframe — skipping")
                        continue

                    print(f"  🧠 Signal detected — asking AI...")
                    decision = agent.decide(market_data)

                    action_color = Fore.GREEN if decision['action'] == 'BUY' else \
                                   Fore.RED   if decision['action'] == 'SELL' else Fore.BLUE
                    print(f"  🤖 {action_color}{decision['action']}{Style.RESET_ALL} "
                          f"| {decision['confidence']}% | {decision['risk_level']}")
                    print(f"     {decision['reasoning']}")

                    portfolio = load_portfolio()
                    safe, reason = is_safe_to_trade(portfolio['cash'], decision)

                    if not safe:
                        print(f"  {Fore.YELLOW}⏸️  {reason}{Style.RESET_ALL}")
                    elif decision['action'] != 'HOLD':
                        position_size = calculate_position_size(
                            portfolio['cash'], decision['confidence'], decision['risk_level'])
                        stop_loss, take_profit = calculate_targets(
                            market_data['price'], decision['action'])
                        print(f"  💰 Position: ${position_size:.2f} | "
                              f"SL: ${stop_loss:,.4f} | TP: ${take_profit:,.4f}")

                        if PAPER_TRADING:
                            execute_paper_trade(
                                decision['action'], symbol, position_size,
                                market_data['price'], stop_loss, take_profit,
                                decision['reasoning'], decision['confidence'])

                        agent.log_trade({
                            'symbol':    symbol,
                            'action':    decision['action'],
                            'price':     market_data['price'],
                            'reasoning': decision['reasoning'],
                        })
                    else:
                        print(f"  {Fore.BLUE}⏸️  HOLDING{Style.RESET_ALL}")

                except Exception as e:
                    print(f"  {Fore.RED}Error on {symbol}: {e}{Style.RESET_ALL}")
                    continue

            # Portfolio summary after scanning all symbols
            portfolio, win_rate, total_pnl = print_portfolio_summary()

            # Hourly Telegram summary
            current_hour = datetime.now().hour
            if current_hour != last_summary_hour:
                notify_daily_summary(
                    portfolio['cash'],
                    portfolio.get('starting_balance', STARTING_BALANCE),
                    portfolio['total_trades'],
                    win_rate,
                    portfolio['trade_log']
                )
                last_summary_hour = current_hour

            print(f"\n⏳ Next scan in {CHECK_INTERVAL}s...")
            time.sleep(CHECK_INTERVAL)

        except KeyboardInterrupt:
            print(f"\n{Fore.RED}🛑 Bot stopped{Style.RESET_ALL}")
            portfolio, win_rate, _ = print_portfolio_summary()
            notify_daily_summary(
                portfolio['cash'],
                portfolio.get('starting_balance', STARTING_BALANCE),
                portfolio['total_trades'],
                win_rate,
                portfolio['trade_log']
            )
            break
        except Exception as e:
            error_msg = str(e)
            print(f"{Fore.RED}❌ Error: {error_msg}{Style.RESET_ALL}")
            notify_error(error_msg)
            time.sleep(30)


if __name__ == "__main__":
    run_bot()
