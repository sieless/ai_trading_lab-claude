# AI Trading Lab - Multi-Agent Trading System

## Overview
A multi-agent AI trading system for Deriv (Derivative) platform with 4 independent strategy loops, risk management, and real-time execution.

## Architecture

### Agents (14 Total)

| # | Agent | Purpose |
|---|-------|---------|
| 1 | DataAgent | Market data collection and ATR calculation |
| 2 | FearGreedAgent | Market sentiment analysis |
| 3 | NotificationAgent | Alert management |
| 4 | DerivAgent | Deriv API integration |
| 5 | NewsAgent | News sentiment |
| 6 | SessionAgent | Trading session management |
| 7 | PerformanceTracker | Performance metrics |
| 8 | MetaEvaluationAgent | Strategy meta-analysis |
| 9 | StrategyAgent | 4 independent strategy loops |
| 10 | RiskAgent | Risk management |
| 11 | ExecutionAgent | Trade execution and management |
| 12 | SupervisorAgent | System supervision |
| 13 | DiagnosisAgent | Diagnostics |
| 14 | ORBMonitor | ORB monitoring |

### Strategies

| Strategy | Symbols | Timeframe | Purpose |
|----------|---------|-----------|---------|
| ORB Breakout | XAUUSD | 5min | Session open breakouts |
| PCB Breakthrough | All | 1min | Precious candle breakouts |
| Mean Reversion | All | 1min | RSI/BB reversals |
| Momentum Breakout | All | 1min | MACD breakouts |

## Key Features

### Dynamic Lot Sizing
- Strategy-specific risk percentages
- Account balance-based calculations
- ATR-adjusted stop losses

### Strategy-Specific Trailing
- ORB: 12p trigger, 10p trail, 50% partial at 1.5R
- PCB: 10p trigger, 5p trail, 40% partial at 1.5R
- Mean Reversion: 12p trigger, 8p trail, 30% partial at 1R
- Momentum: 12p trigger, 10p trail, 30% partial at 2R

### Session TP Multipliers
- London: 1.2x
- New York: 1.1x
- Tokyo: 0.8x
- London+NY: 1.3x

### Risk Management
- Max 3 concurrent trades
- Min confidence: 65%
- Max drawdown: 15%
- Circuit breaker: 5 restarts max

## Setup

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

2. Configure `.env`:
   ```
   DERIV_TOKEN=your_token_here
   LIVE_MODE=False
   ```

3. Test Deriv connection:
   ```bash
   python test_deriv_token.py
   ```

4. Start all agents:
   ```bash
   python main.py
   ```

## File Structure

```
ai_trading_lab/
├── main.py                    # Entry point
├── orchestrator.py            # Agent orchestration
├── config.py                  # Configuration
├── .env                       # Environment variables
├── requirements.txt           # Dependencies
│
├── strategy_agent.py          # Strategy orchestration (4 loops)
├── execution_agent.py         # Trade execution
├── risk_agent.py              # Risk management
├── data_agent.py              # Market data
│
├── strategies/
│   ├── orb_strategy.py        # ORB breakout
│   ├── pcb_strategy.py        # PCB breakthrough
│   ├── mean_reversion.py      # Mean reversion
│   ├── momentum_breakout.py   # Momentum breakout
│   ├── lot_sizing.py          # Dynamic lot sizing
│   └── strategy_router.py     # Strategy routing
│
├── structures.py              # BOS/ChoCh detection
├── crt_detector.py            # CRT detection
├── session_manager.py         # Session management
├── market_utils.py            # Market utilities
│
├── logs/                      # Agent logs
├── signals/                   # Generated signals
└── trades/                    # Trade history
```

## Circuit Breaker

The orchestrator includes a circuit breaker that:
- Tracks restart counts per agent
- Implements exponential backoff (15s → 240s)
- Stops restarting after 5 failures

## Log Rotation

Logs are automatically rotated:
- Max size: 10MB per file
- Backups: 5 per agent
- Location: `logs/` directory

## Monitoring

- Health endpoints: `http://localhost:PORT/health`
- Trade logs: `trades.log`
- Agent logs: `logs/{AgentName}.log`

## Version History

- **v4.0** - Phase 5 Complete
  - Added PCB strategy
  - Added circuit breaker
  - Added ORB monitor integration
  - 4 independent strategy loops
  - Strategy-specific trailing stops
  - Dynamic lot sizing

- **v3.0** - Phase 4 Complete
  - BOS/ChoCh detection
  - CRT detection
  - Strategy confirmation

- **v2.0** - Phase 3 Complete
  - Strategy-specific trailing stops
  - Session TP multipliers

- **v1.0** - Phase 2 Complete
  - Independent strategy loops
  - Dynamic lot sizing

## License

Private - AI Trading Lab
