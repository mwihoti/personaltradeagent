from config import (MAX_TRADE_PERCENT, STOP_LOSS_PERCENT, TAKE_PROFIT_PERCENT,
                    MIN_CONFIDENCE, HIGH_RISK_MIN_CONFIDENCE)

MIN_TRADE_SIZE = 1.0

RISK_MULTIPLIERS = {
    'LOW':    1.0,
    'MEDIUM': 0.7,
    'HIGH':   0.3,
}


def calculate_position_size(cash: float, confidence: int, risk_level: str) -> float:
    base            = cash * MAX_TRADE_PERCENT
    confidence_f    = confidence / 100
    risk_mult       = RISK_MULTIPLIERS.get(risk_level, 0.3)
    size            = base * confidence_f * risk_mult
    # Clamp: never below $1, never above MAX_TRADE_PERCENT of cash
    return round(max(MIN_TRADE_SIZE, min(size, cash * MAX_TRADE_PERCENT)), 2)


def calculate_targets(price: float, action: str) -> tuple[float, float]:
    if action == 'BUY':
        stop_loss   = round(price * (1 - STOP_LOSS_PERCENT), 2)
        take_profit = round(price * (1 + TAKE_PROFIT_PERCENT), 2)
    else:  # SELL / short
        stop_loss   = round(price * (1 + STOP_LOSS_PERCENT), 2)
        take_profit = round(price * (1 - TAKE_PROFIT_PERCENT), 2)
    return stop_loss, take_profit


def is_safe_to_trade(cash: float, decision: dict) -> tuple[bool, str]:
    action     = decision['action']
    confidence = decision['confidence']
    risk_level = decision['risk_level']

    if action == 'HOLD':
        return True, "HOLD — no trade needed"

    if cash < MIN_TRADE_SIZE:
        return False, f"Insufficient balance: ${cash:.2f} (min ${MIN_TRADE_SIZE:.2f})"

    if confidence < MIN_CONFIDENCE:
        return False, f"Confidence too low: {confidence}% < {MIN_CONFIDENCE}% threshold"

    if risk_level == 'HIGH' and confidence < HIGH_RISK_MIN_CONFIDENCE:
        return False, (f"HIGH risk requires {HIGH_RISK_MIN_CONFIDENCE}% confidence, "
                       f"got {confidence}%")

    return True, "All checks passed"
