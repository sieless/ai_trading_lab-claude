# ============================================
# AGI TRADING LAB - WEB DASHBOARD
# FastAPI dashboard reading from state.db + telemetry.db
# Real-time monitoring for scalping/swing trading
# ============================================

from fastapi import Body, FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from datetime import datetime
from datetime import timedelta
import sqlite3
import json
import os
import threading
from filelock import FileLock

app = FastAPI(title="AGI Trading Lab Dashboard", version="2.0.0")

# Mount static files and templates
app.mount("/static", StaticFiles(directory="dashboard/static"), name="static")
app.mount("/templates", StaticFiles(directory="dashboard/templates"), name="templates")

# Thread-local database connections (same pattern as state_manager)
_state_local = threading.local()
_telemetry_local = threading.local()
_db_lock = threading.Lock()
_CONTROL_FILE = os.path.join(os.getcwd(), "live_control.json")


def _read_control():
    """Read the dashboard's new-entry control state."""
    try:
        with FileLock(f"{_CONTROL_FILE}.lock", timeout=2):
            with open(_CONTROL_FILE, "r") as handle:
                return json.load(handle)
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        from config import LIVE_MODE
        return {"live_enabled": bool(LIVE_MODE), "updated": "", "source": "config"}


def _write_control(control):
    with FileLock(f"{_CONTROL_FILE}.lock", timeout=2):
        with open(_CONTROL_FILE, "w") as handle:
            json.dump(control, handle, indent=2)
    return control


def _get_state_conn():
    """Get thread-local state.db connection."""
    if not hasattr(_state_local, 'conn') or _state_local.conn is None:
        from config import STATE_DB_PATH
        _state_local.conn = sqlite3.connect(STATE_DB_PATH, timeout=30, check_same_thread=False)
        _state_local.conn.execute("PRAGMA journal_mode=WAL")
        _state_local.conn.execute("PRAGMA synchronous=NORMAL")
        _state_local.conn.execute("PRAGMA busy_timeout=3000")
    return _state_local.conn


def _get_telemetry_conn():
    """Get thread-local telemetry.db connection."""
    if not hasattr(_telemetry_local, 'conn') or _telemetry_local.conn is None:
        from config import TELEMETRY_DB_PATH
        _telemetry_local.conn = sqlite3.connect(TELEMETRY_DB_PATH, timeout=30, check_same_thread=False)
        _telemetry_local.conn.execute("PRAGMA journal_mode=WAL")
        _telemetry_local.conn.execute("PRAGMA synchronous=NORMAL")
        _telemetry_local.conn.execute("PRAGMA busy_timeout=3000")
    return _telemetry_local.conn


# ============================================
# API ENDPOINTS
# ============================================

@app.get("/api/health")
def health():
    """Simple health check."""
    return {
        "status": "ok",
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "message": "Dashboard running"
    }


@app.get("/api/control")
def get_control():
    """Return whether new automated entries are enabled."""
    from config import LIVE_MODE
    control = _read_control()
    return {
        "live_enabled": bool(control.get("live_enabled", LIVE_MODE)),
        "config_live_mode": bool(LIVE_MODE),
        "updated": control.get("updated", ""),
        "source": control.get("source", "config")
    }


@app.post("/api/control")
def set_control(payload: dict = Body(...)):
    """Enable or disable new entries; existing positions remain managed."""
    from config import LIVE_MODE
    requested = payload.get("live_enabled")
    if not isinstance(requested, bool):
        return {"ok": False, "error": "live_enabled must be true or false"}
    if requested and payload.get("confirm") != "ENABLE_LIVE_TRADING":
        return {"ok": False, "error": "Confirmation required to enable live trading"}
    if requested and not LIVE_MODE:
        return {"ok": False, "error": "config.LIVE_MODE is false"}

    control = {
        "live_enabled": requested,
        "updated": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "source": "dashboard"
    }
    return {"ok": True, **_write_control(control)}


@app.get("/api/heartbeats")
def get_heartbeats():
    """Agent heartbeats from RAM + telemetry.db fallback."""
    from state_manager import get_agent_heartbeats
    return get_agent_heartbeats()


@app.get("/api/trades")
def get_open_trades():
    """Open trades from execution agent."""
    try:
        with open("open_trades.json", "r") as handle:
            trades = json.load(handle)
        if not isinstance(trades, list):
            trades = []
        return {"open_trades": trades, "count": len(trades)}
    except Exception as e:
        return {"open_trades": [], "count": 0, "error": str(e)}


@app.get("/api/risk-decision")
def get_risk_decision():
    """Latest risk decision from risk agent."""
    try:
        with open("risk_decision.json", "r") as handle:
            decision = json.load(handle)
        if decision:
            return {
                "approved": decision.get("approved", False),
                "signal": decision.get("signal", {}),
                "lot_size": decision.get("lot_size", 0),
                "reason": decision.get("reason", ""),
                "time": decision.get("time", ""),
                "risk_metrics": decision.get("risk_metrics", {})
            }
        return {"approved": False, "signal": {}, "lot_size": 0, "reason": "No decision yet", "time": "", "risk_metrics": {}}
    except Exception as e:
        return {"approved": False, "signal": {}, "lot_size": 0, "reason": f"Error: {str(e)}", "time": "", "risk_metrics": {}}


@app.get("/api/performance")
def get_performance():
    """Daily performance from performance tracker."""
    from notification_agent import read_performance
    try:
        perf = read_performance()
        if perf:
            return {
                "current_balance": perf.get("current_balance", 0),
                "profit_today": perf.get("profit_today", 0),
                "progress_percent": perf.get("progress_percent", 0),
                "trades_today": perf.get("trades_today", 0),
                "target_hit": perf.get("target_hit", False),
                "target_percent": perf.get("target_percent", 0),
                "month": perf.get("trading_month", 1)
            }
        return {
            "current_balance": 0,
            "profit_today": 0,
            "progress_percent": 0,
            "trades_today": 0,
            "target_hit": False,
            "target_percent": 50,
            "month": 1
        }
    except Exception as e:
        return {
            "current_balance": 0,
            "profit_today": 0,
            "progress_percent": 0,
            "trades_today": 0,
            "target_hit": False,
            "target_percent": 50,
            "month": 1,
            "error": str(e)
        }


@app.get("/api/history")
def get_trade_history(days: int = 7):
    """Return closed MT5 deals and realized profit/loss summary."""
    try:
        import MetaTrader5 as mt5

        if not mt5.initialize():
            return {"days": days, "count": 0, "wins": 0, "losses": 0, "net_profit": 0, "gross_profit": 0, "trades": [], "error": f"MT5 initialize failed: {mt5.last_error()}"}
        days = max(1, min(days, 90))
        now = datetime.now()
        deals = mt5.history_deals_get(now - timedelta(days=days), now) or []
        closed = [
            deal for deal in deals
            if deal.entry == mt5.DEAL_ENTRY_OUT
            and deal.type in (mt5.DEAL_TYPE_BUY, mt5.DEAL_TYPE_SELL)
        ]
        closed.sort(key=lambda deal: deal.time, reverse=True)

        rows = []
        for deal in closed:
            gross = float(getattr(deal, "profit", 0.0))
            costs = float(getattr(deal, "commission", 0.0)) + float(getattr(deal, "swap", 0.0))
            rows.append({
                "ticket": int(deal.ticket),
                "position_id": int(getattr(deal, "position_id", 0)),
                "symbol": deal.symbol,
                "side": "BUY" if deal.type == mt5.DEAL_TYPE_BUY else "SELL",
                "volume": float(deal.volume),
                "price": float(deal.price),
                "gross_profit": round(gross, 2),
                "costs": round(costs, 2),
                "net_profit": round(gross + costs, 2),
                "time": datetime.fromtimestamp(deal.time).strftime("%Y-%m-%d %H:%M:%S")
            })

        result = {
            "days": days,
            "count": len(rows),
            "wins": sum(row["net_profit"] > 0 for row in rows),
            "losses": sum(row["net_profit"] < 0 for row in rows),
            "net_profit": round(sum(row["net_profit"] for row in rows), 2),
            "gross_profit": round(sum(row["gross_profit"] for row in rows), 2),
            "trades": rows[:100]
        }
        mt5.shutdown()
        return result
    except Exception as e:
        return {"days": days, "count": 0, "wins": 0, "losses": 0, "net_profit": 0, "gross_profit": 0, "trades": [], "error": str(e)}


@app.get("/api/session")
def get_session():
    """Current trading session data."""
    try:
        with open("session_data.json", "r") as handle:
            session = json.load(handle)
        if session:
            return {
                "session": session.get("session", "UNKNOWN"),
                "mode": session.get("mode", "SWING"),
                "timeframe": session.get("timeframe", "M15"),
                "primary_symbol": session.get("primary_symbol", "EURUSD"),
                "good_to_trade": session.get("good_to_trade", True),
                "min_confidence": session.get("min_confidence", 60),
                "tp_pips": session.get("tp_pips", 30),
                "sl_pips": session.get("sl_pips", 20),
                "lot_multiplier": session.get("lot_multiplier", 1.0),
                "description": session.get("description", "Standard trading")
            }
        return {
            "session": "UNKNOWN",
            "mode": "SWING",
            "timeframe": "M15",
            "primary_symbol": "EURUSD",
            "good_to_trade": True,
            "min_confidence": 60,
            "tp_pips": 30,
            "sl_pips": 20,
            "lot_multiplier": 1.0,
            "description": "Standard trading"
        }
    except Exception as e:
        return {
            "session": "UNKNOWN",
            "mode": "SWING",
            "timeframe": "M15",
            "primary_symbol": "EURUSD",
            "good_to_trade": True,
            "min_confidence": 60,
            "tp_pips": 30,
            "sl_pips": 20,
            "lot_multiplier": 1.0,
            "description": f"Error: {str(e)}"
        }


@app.get("/api/market-prices")
def get_market_prices():
    """Live market prices from data agent."""
    try:
        with open("market_data.json", "r") as handle:
            prices = json.load(handle)
        if prices:
            result = {}
            for sym, data in prices.items():
                result[sym] = {
                    "bid": data.get("bid", 0),
                    "ask": data.get("ask", 0),
                    "spread": data.get("spread", 0),
                    "time": data.get("time", "")
                }
            return {"prices": result, "count": len(prices)}
        return {"prices": {}, "count": 0}
    except Exception as e:
        return {"prices": {}, "count": 0, "error": str(e)}


@app.get("/api/correlation-matrix")
def get_correlation_matrix():
    """Correlation matrix from risk agent."""
    from risk_agent import correlation_matrix
    try:
        summary = correlation_matrix.get_matrix_summary()
        return {"summary": summary, "symbols": list(correlation_matrix._history.keys()) if hasattr(correlation_matrix, '_history') else []}
    except Exception as e:
        return {"summary": "Error loading correlation matrix", "symbols": []}


@app.get("/api/kelly")
def get_kelly_metrics():
    """Kelly sizing metrics from risk agent."""
    from risk_agent import kelly_sizer, read_trade_history
    try:
        history = read_trade_history()
        if history:
            result = kelly_sizer.from_trade_history(history)
            return {"kelly": result, "history_count": len(history)}
        return {"kelly": {"kelly_fraction": 0.1, "confidence": "low", "reason": "No trade history"}, "history_count": 0}
    except Exception as e:
        return {"kelly": {"kelly_fraction": 0.1, "confidence": "low", "reason": f"Error: {str(e)}"}, "history_count": 0}


@app.get("/api/regime")
def get_regime():
    """Current market regime detection."""
    from risk_agent import kelly_sizer, regime_advisor
    try:
        history = read_trade_history()
        if history and len(history) >= 20:
            regime = regime_advisor.detect_regime([t.get("profit", 0) for t in history if "profit" in t])
            mult = regime_advisor.get_multiplier(regime)
            return {"regime": regime, "multiplier": mult}
        return {"regime": "ranging", "multiplier": 0.5}
    except Exception as e:
        return {"regime": "ranging", "multiplier": 0.5, "error": str(e)}


# ============================================
# ============================================

@app.get("/", include_in_schema=False)
def get_dashboard():
    """Main dashboard HTML page."""
    from fastapi.responses import FileResponse
    html_file = "dashboard/templates/index.html"
    if os.path.exists(html_file):
        return FileResponse(html_file)
    return HTMLResponse(content=_get_default_dashboard_html(), status=200)


@app.get("/dashboard", include_in_schema=False)
def get_dashboard_alias():
    """Dashboard alias endpoint."""
    return get_dashboard()


def _get_default_dashboard_html():
    """Fallback HTML if template not found."""
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <title>AGI Trading Lab - Dashboard Not Found</title>
        <style>
            body { font-family: Arial, sans-serif; padding: 40px; background: #1a1a2e; color: #e0e0e0; }
            .container { max-width: 800px; margin: 0 auto; }
            .error { color: #e94560; padding: 20px; border-radius: 8px; background: #16213e; }
            a { color: #4361ee; text-decoration: none; }
            a:hover { text-decoration: underline; }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>AGI Trading Lab Dashboard</h1>
            <div class="error">
                <h3>Dashboard Template Not Found</h3>
                <p>Expected at: dashboard/templates/index.html</p>
                <p><a href="/api/heartbeats">Try API endpoints directly</a></p>
            </div>
            <p>Visit <a href="https://github.com/your-agi-trading-lab">GitHub</a> for full dashboard.</p>
        </div>
    </body>
    </html>
    """


# ============================================
# STARTUP
# ============================================

@app.on_event("startup")
def startup_event():
    """Initialize database connections on startup."""
    if os.getenv("VERCEL") == "1":
        print("[DASHBOARD] Vercel runtime detected; skipping local database initialization")
        return
    # Ensure databases are initialized
    from state_manager import initialize_all
    initialize_all()
    # Initialize telemetry writer
    from state_manager import TelemetryWriter
    TelemetryWriter()
    print("[DASHBOARD] Initialized - visiting /api/health to verify")


if __name__ == "__main__":
    import uvicorn
    print("[DASHBOARD] Starting dashboard server...")
    uvicorn.run(app, host="127.0.0.1", port=8000, reload=False)