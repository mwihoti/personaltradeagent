import json
import os
from datetime import datetime
from colorama import Fore, Style

from config import STARTING_BALANCE
from telegram_bot import (notify_trade_executed, notify_stop_loss,
                           notify_take_profit)

PORTFOLIO_FILE = "portfolio.json"


def load_portfolio() -> dict:
    if os.path.exists(PORTFOLIO_FILE):
        with open(PORTFOLIO_FILE, 'r') as f:
            return json.load(f)
    return {
        'cash':             STARTING_BALANCE,
        'starting_balance': STARTING_BALANCE,
        'positions':        {},
        'trade_log':        [],
        'total_trades':     0,
        'winning_trades':   0,
    }


def save_portfolio(portfolio: dict):
    with open(PORTFOLIO_FILE, 'w') as f:
        json.dump(portfolio, f, indent=2, default=str)


def execute_paper_trade(action: str, symbol: str, position_size: float,
                        price: float, stop_loss: float, take_profit: float,
                        reasoning: str, confidence: int):
    portfolio = load_portfolio()

    if action == 'BUY':
        if symbol in portfolio['positions']:
            print(f"{Fore.YELLOW}⚠️  Already holding {symbol} — skipping BUY{Style.RESET_ALL}")
            return
        if portfolio['cash'] < position_size:
            print(f"{Fore.YELLOW}⚠️  Not enough cash (${portfolio['cash']:.2f}){Style.RESET_ALL}")
            return

        quantity = position_size / price
        portfolio['cash'] -= position_size
        portfolio['positions'][symbol] = {
            'action':        'BUY',
            'quantity':      quantity,
            'entry_price':   price,
            'position_size': position_size,
            'stop_loss':     stop_loss,
            'take_profit':   take_profit,
            'entry_time':    datetime.now().isoformat(),
            'reasoning':     reasoning,
        }
        portfolio['total_trades'] += 1
        save_portfolio(portfolio)

        notify_trade_executed(action, symbol, price, quantity,
                              stop_loss, take_profit, confidence, reasoning)
        print(f"{Fore.GREEN}✅ BUY  {quantity:.6f} {symbol} @ ${price:,.2f} "
              f"| SL ${stop_loss:,.2f} | TP ${take_profit:,.2f}{Style.RESET_ALL}")

    elif action == 'SELL':
        if symbol not in portfolio['positions']:
            print(f"{Fore.YELLOW}⚠️  No open position for {symbol} — skipping SELL{Style.RESET_ALL}")
            return

        pos      = portfolio['positions'][symbol]
        quantity = pos['quantity']
        proceeds = quantity * price
        pnl      = proceeds - pos['position_size']
        pnl_pct  = (pnl / pos['position_size']) * 100

        portfolio['cash'] += proceeds
        if pnl > 0:
            portfolio['winning_trades'] += 1
        portfolio['trade_log'].append({
            'action':      'SELL',
            'symbol':      symbol,
            'entry_price': pos['entry_price'],
            'exit_price':  price,
            'quantity':    quantity,
            'pnl':         round(pnl, 4),
            'pnl_pct':     round(pnl_pct, 2),
            'trigger':     'SIGNAL',
            'time':        datetime.now().isoformat(),
        })
        del portfolio['positions'][symbol]
        portfolio['total_trades'] += 1
        save_portfolio(portfolio)

        notify_trade_executed(action, symbol, price, quantity, 0, 0, confidence, reasoning)
        color = Fore.GREEN if pnl >= 0 else Fore.RED
        print(f"{color}✅ SELL {quantity:.6f} {symbol} @ ${price:,.2f} "
              f"| PnL ${pnl:.4f} ({pnl_pct:.2f}%){Style.RESET_ALL}")


def check_stop_loss_take_profit(current_price: float, symbol: str):
    portfolio = load_portfolio()

    if symbol not in portfolio['positions']:
        return

    pos    = portfolio['positions'][symbol]
    hit_sl = current_price <= pos['stop_loss']
    hit_tp = current_price >= pos['take_profit']

    if not hit_sl and not hit_tp:
        return

    quantity = pos['quantity']
    proceeds = quantity * current_price
    pnl      = proceeds - pos['position_size']
    pnl_pct  = (pnl / pos['position_size']) * 100
    trigger  = 'STOP_LOSS' if hit_sl else 'TAKE_PROFIT'

    portfolio['cash'] += proceeds
    if pnl > 0:
        portfolio['winning_trades'] += 1
    portfolio['trade_log'].append({
        'action':      'SELL',
        'symbol':      symbol,
        'entry_price': pos['entry_price'],
        'exit_price':  current_price,
        'quantity':    quantity,
        'pnl':         round(pnl, 4),
        'pnl_pct':     round(pnl_pct, 2),
        'trigger':     trigger,
        'time':        datetime.now().isoformat(),
    })
    del portfolio['positions'][symbol]
    portfolio['total_trades'] += 1
    save_portfolio(portfolio)

    if hit_sl:
        notify_stop_loss(symbol, current_price, pnl)
        print(f"{Fore.RED}🛑 STOP LOSS  {symbol} @ ${current_price:,.2f} "
              f"| PnL ${pnl:.4f}{Style.RESET_ALL}")
    else:
        notify_take_profit(symbol, current_price, pnl)
        print(f"{Fore.GREEN}🎯 TAKE PROFIT {symbol} @ ${current_price:,.2f} "
              f"| PnL +${pnl:.4f}{Style.RESET_ALL}")


def print_portfolio_summary() -> tuple[dict, float, float]:
    portfolio    = load_portfolio()
    total_trades = portfolio['total_trades']
    winning      = portfolio['winning_trades']
    win_rate     = (winning / total_trades * 100) if total_trades > 0 else 0.0
    total_pnl    = portfolio['cash'] - portfolio['starting_balance']
    pnl_pct      = (total_pnl / portfolio['starting_balance']) * 100

    color = Fore.GREEN if total_pnl >= 0 else Fore.RED
    print(f"\n{Fore.CYAN}{'─'*40}")
    print(f"📊 Portfolio Summary")
    print(f"{'─'*40}{Style.RESET_ALL}")
    print(f"   Cash:      ${portfolio['cash']:.4f}")
    print(f"   PnL:       {color}${total_pnl:.4f} ({pnl_pct:.2f}%){Style.RESET_ALL}")
    print(f"   Trades:    {total_trades}  |  Win Rate: {win_rate:.1f}%")
    if portfolio['positions']:
        print(f"   Open:      {list(portfolio['positions'].keys())}")
    print(f"{Fore.CYAN}{'─'*40}{Style.RESET_ALL}")

    return portfolio, win_rate, total_pnl
