import json
import time
import threading
import websocket
from datetime import datetime
from config import CHAT_LOG, DERIV_API_TOKEN

DERIV_WS_URL    = "wss://ws.binaryws.com/websockets/v3?app_id=1089"
DERIV_DATA_FILE = "deriv_data.json"

# Exact MT5 symbol names from your Deriv Derived account
SYNTHETIC_SYMBOLS = {
    "Volatility 5 Index.0":        "Volatility 5 Index",
    "Volatility 10 Index.0":       "Volatility 10 Index",
    "Volatility 10 (1s) Index.0":  "Volatility 10 (1s) Index",
    "Volatility 15 (1s) Index.0":  "Volatility 15 (1s) Index",
    "Volatility 25 Index.0":       "Volatility 25 Index",
    "Volatility 25 (1s) Index.0":  "Volatility 25 (1s) Index",
    "Volatility 30 (1s) Index.0":  "Volatility 30 (1s) Index",
    "Volatility 50 Index.0":       "Volatility 50 Index",
    "Volatility 50 (1s) Index.0":  "Volatility 50 (1s) Index",
    "Volatility 75 Index.0":       "Volatility 75 Index",
    "Volatility 75 (1s) Index.0":  "Volatility 75 (1s) Index",
    "Volatility 90 (1s) Index.0":  "Volatility 90 (1s) Index",
    "Volatility 100 Index.0":      "Volatility 100 Index",
    "Volatility 100 (1s) Index.0": "Volatility 100 (1s) Index",
    "Boom 50 Index.0":             "Boom 50 Index",
    "Boom 300 Index.0":            "Boom 300 Index",
    "Boom 500 Index.0":            "Boom 500 Index",
    "Boom 600 Index.0":            "Boom 600 Index",
    "Boom 900 Index.0":            "Boom 900 Index",
    "Boom 1000 Index.0":           "Boom 1000 Index",
    "Crash 150 Index.0":           "Crash 150 Index",
    "Crash 500 Index.0":           "Crash 500 Index",
    "Crash 900 Index.0":           "Crash 900 Index",
    "Crash 1000 Index.0":          "Crash 1000 Index",
}

# Map from MT5 name to Deriv WebSocket API code
WS_CODE_MAP = {
    "Volatility 5 Index.0":        "R_5",
    "Volatility 10 Index.0":       "R_10",
    "Volatility 10 (1s) Index.0":  "1HZ10V",
    "Volatility 15 (1s) Index.0":  "1HZ15V",
    "Volatility 25 Index.0":       "R_25",
    "Volatility 25 (1s) Index.0":  "1HZ25V",
    "Volatility 30 (1s) Index.0":  "1HZ30V",
    "Volatility 50 Index.0":       "R_50",
    "Volatility 50 (1s) Index.0":  "1HZ50V",
    "Volatility 75 Index.0":       "R_75",
    "Volatility 75 (1s) Index.0":  "1HZ75V",
    "Volatility 90 (1s) Index.0":  "1HZ90V",
    "Volatility 100 Index.0":      "R_100",
    "Volatility 100 (1s) Index.0": "1HZ100V",
    "Boom 50 Index.0":             "BOOM50",
    "Boom 300 Index.0":            "BOOM300N",
    "Boom 500 Index.0":            "BOOM500",
    "Boom 600 Index.0":            "BOOM600N",
    "Boom 900 Index.0":            "BOOM900N",
    "Boom 1000 Index.0":           "BOOM1000",
    "Crash 150 Index.0":           "CRASH150N",
    "Crash 500 Index.0":           "CRASH500",
    "Crash 900 Index.0":           "CRASH900N",
    "Crash 1000 Index.0":          "CRASH1000",
}

# Reverse map: WS code -> MT5 name
WS_TO_MT5 = {v: k for k, v in WS_CODE_MAP.items()}

live_prices  = {}
ws_connected = False


def save_deriv_data():
    data = {
        "prices":    live_prices,
        "connected": ws_connected,
        "updated":   datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }
    with open(DERIV_DATA_FILE, "w") as f:
        json.dump(data, f, indent=2)


def read_chat():
    try:
        with open(CHAT_LOG, "r") as f:
            return json.load(f)
    except:
        return []


def post_to_chat(message):
    chat = read_chat()
    chat.append({
        "agent":   "DerivAgent",
        "message": message,
        "time":    datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    })
    chat = chat[-50:]
    with open(CHAT_LOG, "w") as f:
        json.dump(chat, f, indent=2)


def on_message(ws, message):
    global live_prices
    try:
        data     = json.loads(message)
        msg_type = data.get("msg_type", "")

        if msg_type == "authorize":
            if data.get("error"):
                print(f"  Auth error: {data['error']['message']}")
            else:
                acc = data.get("authorize", {})
                print(f"  Authorised: {acc.get('loginid', 'OK')}")
                print(f"  Balance: ${acc.get('balance', 0)}")
                print()
                subscribe_to_ticks(ws)

        elif msg_type == "tick":
            tick     = data.get("tick", {})
            ws_code  = tick.get("symbol", "")
            price    = tick.get("quote", 0)
            if ws_code and price:
                # Convert WS code to MT5 name
                mt5_name = WS_TO_MT5.get(ws_code, ws_code + ".0")
                display  = SYNTHETIC_SYMBOLS.get(mt5_name, ws_code)
                live_prices[mt5_name] = {
                    "name":    display,
                    "price":   price,
                    "ws_code": ws_code,
                    "time":    datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }
                save_deriv_data()

    except Exception as e:
        pass


def on_error(ws, error):
    print(f"  WebSocket error: {error}")


def on_close(ws, close_status_code, close_msg):
    global ws_connected
    ws_connected = False
    print("  Deriv WebSocket closed")


def on_open(ws):
    global ws_connected
    ws_connected = True
    print("  Connected to Deriv WebSocket")
    print("  Authorising...")
    ws.send(json.dumps({"authorize": DERIV_API_TOKEN}))


def subscribe_to_ticks(ws):
    print(f"  Subscribing to {len(WS_CODE_MAP)} synthetic indices...")
    for mt5_name, ws_code in WS_CODE_MAP.items():
        ws.send(json.dumps({"ticks": ws_code, "subscribe": 1}))
        time.sleep(0.1)
    print(f"  All {len(WS_CODE_MAP)} symbols subscribed")
    print()


def run():
    global ws_connected

    print("=" * 55)
    print("DERIV AGENT STARTED - FINAL VERSION")
    print("Synthetic indices live 24/7 including weekends")
    print(f"Monitoring {len(SYNTHETIC_SYMBOLS)} symbols")
    print("=" * 55)
    print()

    if not DERIV_API_TOKEN or DERIV_API_TOKEN == "paste-your-deriv-token-here":
        print("ERROR: Add your Deriv API token to config.py")
        return

    while True:
        try:
            print(f"[{datetime.now().strftime('%H:%M:%S')}] "
                  f"Connecting to Deriv API...")

            ws = websocket.WebSocketApp(
                DERIV_WS_URL,
                on_open=on_open,
                on_message=on_message,
                on_error=on_error,
                on_close=on_close
            )

            t = threading.Thread(
                target=ws.run_forever,
                kwargs={"ping_interval": 30, "ping_timeout": 10},
                daemon=True
            )
            t.start()

            last_print = 0
            while t.is_alive():
                if time.time() - last_print >= 60:
                    if live_prices:
                        print(f"[{datetime.now().strftime('%H:%M:%S')}] "
                              f"{len(live_prices)} live prices:")
                        for sym, d in list(live_prices.items())[:6]:
                            print(f"  {d['name']:<35} {d['price']}")
                        print()
                        post_to_chat(
                            f"Deriv: {len(live_prices)} synthetic symbols live"
                        )
                    else:
                        print(f"[{datetime.now().strftime('%H:%M:%S')}] "
                              f"Waiting for prices...")
                    last_print = time.time()
                time.sleep(5)

            print("  Connection lost - reconnecting in 10 seconds...")
            time.sleep(10)

        except KeyboardInterrupt:
            print("\nDeriv Agent stopped")
            break
        except Exception as e:
            print(f"Error: {e}")
            time.sleep(15)


if __name__ == "__main__":
    run()
