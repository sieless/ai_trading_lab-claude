"""
Deriv API Token Validation Script
Tests WebSocket connection and authorization before running the trading system.
Usage: python test_deriv_token.py
"""

import json
import os
import sys
import time
import websocket
from dotenv import load_dotenv

load_dotenv()

DERIV_WS_URL = "wss://ws.binaryws.com/websockets/v3?app_id=1089"
DERIV_API_TOKEN = os.getenv("DERIV_API_TOKEN", "")

result = {"connected": False, "authorized": False, "error": None, "loginid": None, "balance": None}


def on_message(ws, message):
    global result
    try:
        data = json.loads(message)
        msg_type = data.get("msg_type", "")

        if msg_type == "authorize":
            if data.get("error"):
                msg = data["error"]["message"]
                result["error"] = msg
                print(f"  AUTH FAILED: {msg}")
                if "disabled" in msg.lower():
                    print("  Token account is disabled. Generate a new token at:")
                    print("  https://app.deriv.com/account/api-token")
                ws.close()
            else:
                acc = data.get("authorize", {})
                result["authorized"] = True
                result["loginid"] = acc.get("loginid", "unknown")
                result["balance"] = acc.get("balance", 0)
                print(f"  AUTHORIZED: {acc.get('loginid', 'OK')}")
                print(f"  Balance: ${acc.get('balance', 0)}")
                ws.close()

        elif msg_type == "error":
            result["error"] = data.get("error", {}).get("message", "Unknown error")
            print(f"  ERROR: {result['error']}")
            ws.close()

    except Exception as e:
        result["error"] = str(e)
        ws.close()


def on_error(ws, error):
    global result
    result["error"] = str(error)
    print(f"  WebSocket error: {error}")


def on_close(ws, close_status_code, close_msg):
    pass


def on_open(ws):
    global result
    result["connected"] = True
    print("  WebSocket connected. Authorizing...")
    ws.send(json.dumps({"authorize": DERIV_API_TOKEN}))


def main():
    print("=" * 60)
    print("DERIV API TOKEN VALIDATION")
    print("=" * 60)
    print()

    if not DERIV_API_TOKEN:
        print("ERROR: DERIV_API_TOKEN not found in .env file")
        print("Add your token to .env line 17:")
        print("  DERIV_API_TOKEN=your_token_here")
        sys.exit(1)

    print(f"Token: {DERIV_API_TOKEN[:20]}...{DERIV_API_TOKEN[-8:]}")
    print(f"Connecting to: {DERIV_WS_URL}")
    print()

    try:
        ws = websocket.WebSocketApp(
            DERIV_WS_URL,
            on_message=on_message,
            on_error=on_error,
            on_close=on_close,
            on_open=on_open,
        )
        ws_thread = ws.run_forever(ping_interval=30, ping_timeout=10)
    except Exception as e:
        result["error"] = str(e)
        print(f"  Connection failed: {e}")

    print()
    print("=" * 60)
    print("RESULT")
    print("=" * 60)
    print(f"  Connected:  {result['connected']}")
    print(f"  Authorized: {result['authorized']}")
    print(f"  Login ID:   {result['loginid']}")
    print(f"  Balance:    ${result['balance']}")
    print(f"  Error:      {result['error']}")
    print()

    if result["authorized"]:
        print("STATUS: OK - Token is valid and working")
        sys.exit(0)
    else:
        print("STATUS: FAILED - Token is invalid or expired")
        print("Generate a new token at: https://app.deriv.com/account/api-token")
        sys.exit(1)


if __name__ == "__main__":
    main()
