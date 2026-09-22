# Trading Lab Run Commands

## 1. Open the project folder

Run in PowerShell:

```powershell
cd C:\Users\Administrator\Desktop\ai_trading_lab-claude
```

## 2. Start the dashboard

Use a dedicated PowerShell terminal:

```powershell
cd C:\Users\Administrator\Desktop\ai_trading_lab-claude
& "C:\Users\Administrator\AppData\Local\Python\pythoncore-3.14-64\python.exe" -m uvicorn dashboard.app:app --host 127.0.0.1 --port 8000
```

Open the dashboard in a browser:

[http://127.0.0.1:8000](http://127.0.0.1:8000)

## 3. Start the complete trading system

Use a second PowerShell terminal:

```powershell
cd C:\Users\Administrator\Desktop\ai_trading_lab-claude
python -u main.py
```

This starts the trading agents, including market data, strategy, risk, execution, monitoring, and notifications.

## 4. Stop the system

Press `Ctrl+C` in the terminal running `main.py`.

Press `Ctrl+C` in the dashboard terminal to stop the dashboard.

## Live-trading warning

The current configuration has `LIVE_MODE=true`. Approved signals can place real MT5 orders on the connected account.

Use the dashboard control to disable new automated entries when needed. Disabling entries does not stop the watcher from managing or closing existing positions.
