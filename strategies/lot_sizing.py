"""
Dynamic Lot Sizing Module
Calculates lot size based on strategy confidence and expected R:R.
Each strategy has its own risk profile.
"""

import MetaTrader5 as mt5
from logging_setup import setup_logger

logger = setup_logger("LotSizing")

# Strategy-specific R:R multipliers
STRATEGY_RR = {
    "orb_breakout": 2.0,
    "mean_reversion": 1.67,
    "momentum_breakout": 1.71,
}

# Minimum and maximum lot sizes
MIN_LOT = 0.01
MAX_LOT = 1.0

# Base risk percentage of account balance
BASE_RISK_PERCENT = 0.01  # 1%


def get_account_balance():
    """Get current account balance from MT5."""
    try:
        account = mt5.account_info()
        if account:
            return account.balance
    except Exception as e:
        logger.error(f"Failed to get account balance: {e}")
    return 1000.0  # Default fallback


def get_symbol_lot_info(symbol):
    """Get symbol lot step, min lot, and max lot from MT5."""
    try:
        info = mt5.symbol_info(symbol)
        if info:
            return {
                "lot_step": info.volume_step,
                "min_lot": info.volume_min,
                "max_lot": info.volume_max,
            }
    except Exception as e:
        logger.error(f"Failed to get lot info for {symbol}: {e}")
    return {"lot_step": 0.01, "min_lot": 0.01, "max_lot": 10.0}


def quantize_lot(lot_size, lot_step):
    """Round lot size to the nearest valid lot step."""
    if lot_step <= 0:
        lot_step = 0.01
    return round(round(lot_size / lot_step) * lot_step, 2)


def calculate_lot_size(signal, account_balance=None):
    """
    Calculate dynamic lot size based on signal confidence and strategy R:R.

    Args:
        signal: dict with 'confidence', 'strategy', 'entry', 'stop_loss', 'take_profit'
        account_balance: optional override (otherwise reads from MT5)

    Returns:
        dict with 'lot_size', 'risk_amount', 'rr_ratio', 'reason'
    """
    if account_balance is None:
        account_balance = get_account_balance()

    confidence = signal.get("confidence", 65)
    strategy = signal.get("strategy", "unknown")
    entry = signal.get("entry", 0)
    stop_loss = signal.get("stop_loss", 0)
    take_profit = signal.get("take_profit", 0)
    symbol = signal.get("symbol", "EURUSD")

    # Get strategy R:R multiplier
    rr_ratio = STRATEGY_RR.get(strategy, 1.5)

    # Confidence multiplier (higher confidence = larger lot)
    confidence_mult = confidence / 100.0

    # Calculate risk amount
    risk_amount = account_balance * BASE_RISK_PERCENT * confidence_mult

    # Calculate SL distance in pips for position sizing
    sl_distance = abs(entry - stop_loss)
    if sl_distance <= 0:
        logger.warning(f"Invalid SL distance for {symbol}, using default")
        sl_distance = 0.001  # Default fallback

    # For forex pairs (5-digit), 1 pip = 0.0001
    # For JPY pairs (3-digit), 1 pip = 0.01
    # For XAUUSD, 1 pip = 0.01
    if "JPY" in symbol:
        pip_value = 0.01
    elif "XAU" in symbol:
        pip_value = 0.01
    else:
        pip_value = 0.0001

    sl_pips = sl_distance / pip_value

    # Calculate lot size: risk_amount / (sl_pips * pip_value * 100000)
    # Simplified: risk_amount / (sl_distance * 100000 for standard lot)
    if sl_pips > 0:
        # For standard lot: 1 pip = $10 (forex), varies for XAU
        if "XAU" in symbol:
            pip_value_per_lot = 1.0  # $1 per pip per 0.01 lot for XAU
        else:
            pip_value_per_lot = 10.0  # $10 per pip per standard lot

        raw_lot = risk_amount / (sl_pips * pip_value_per_lot)
    else:
        raw_lot = MIN_LOT

    # Apply strategy-specific scaling
    strategy_scale = {
        "orb_breakout": 1.0,       # Full size for ORB
        "mean_reversion": 0.8,     # Slightly smaller for MR
        "momentum_breakout": 0.9,  # Moderate for MB
    }
    scale = strategy_scale.get(strategy, 1.0)
    raw_lot *= scale

    # Get symbol lot constraints
    lot_info = get_symbol_lot_info(symbol)

    # Clamp to min/max
    lot_size = max(lot_info["min_lot"], min(raw_lot, lot_info["max_lot"]))

    # Quantize to lot step
    lot_size = quantize_lot(lot_size, lot_info["lot_step"])

    # Final safety check
    lot_size = max(MIN_LOT, min(lot_size, MAX_LOT))

    reason = (
        f"Confidence {confidence}% | R:R {rr_ratio}:1 | "
        f"Risk ${risk_amount:.2f} | SL {sl_pips:.1f} pips"
    )

    logger.info(f"Lot sizing for {symbol}: {lot_size} ({reason})")

    return {
        "lot_size": lot_size,
        "risk_amount": round(risk_amount, 2),
        "rr_ratio": rr_ratio,
        "sl_pips": round(sl_pips, 1),
        "confidence_mult": round(confidence_mult, 2),
        "strategy_scale": scale,
        "reason": reason,
    }
