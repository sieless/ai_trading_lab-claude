# AGI Trading Lab — fable Review Package

## What's included

| File | Purpose |
|---|---|
| `FABLE_REVIEW.md` | Full architecture review, security audit, 50+ observations |
| `trading_lab.py` | Consolidated reference implementation (single file, ~450 lines) |
| `requirements.txt` | All Python dependencies |

## Quick start

```bash
pip install -r requirements.txt

# Run strategic agent (standalone)
python trading_lab.py strategy

# Run meta-evaluation agent
python trading_lab.py meta

# Run notification agent
python trading_lab.py notify
```

## System requirements

- Python 3.10+
- MetaTrader 5 installed with a Deriv demo account
- Gemini API key (set `GEMINI_API_KEY` env var)

## Full source

For the full multi-file implementation, see `../` (parent directory).
This package contains a consolidated single-file reference and the
review document only.
