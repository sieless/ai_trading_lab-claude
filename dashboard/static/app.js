const $ = (id) => document.getElementById(id);

async function getJson(path) {
  const response = await fetch(path, { cache: "no-store" });
  if (!response.ok) throw new Error(`${path} returned ${response.status}`);
  return response.json();
}

function fact(label, value) {
  return `<div class="fact"><span>${label}</span><strong>${value}</strong></div>`;
}

async function refresh() {
  try {
    const [control, session, trades, prices, decision] = await Promise.all([
      getJson("/api/control"), getJson("/api/session"), getJson("/api/trades"),
      getJson("/api/market-prices"), getJson("/api/risk-decision")
    ]);
    const history = await getJson("/api/history");
    const xau = prices.prices?.XAUUSD || {};
    const live = control.live_enabled;
    $("entry-status").textContent = live ? "New entries enabled" : "New entries disabled";
    $("entry-detail").textContent = live ? "Approved signals may place MT5 orders." : "No new orders will be placed. Existing positions remain managed.";
    const button = $("entry-button");
    button.textContent = live ? "Disable new entries" : "Enable live entries";
    button.className = live ? "danger" : "primary";
    button.dataset.enabled = live;
    $("connection").textContent = `MT5 ${xau.bid ? "connected" : "waiting"}`;
    $("session").innerHTML = fact("Mode", session.mode) + fact("Symbol", session.primary_symbol) + fact("Timeframe", session.timeframe) + fact("Trade window", session.good_to_trade ? "Open" : "Closed") + fact("XAU bid", xau.bid || "-");
    $("account").innerHTML = fact("Positions", trades.count) + fact("Spread", xau.spread || "-") + fact("Updated", xau.time || "-");
    $("decision").innerHTML = fact("Approval", decision.approved ? "Approved" : "Waiting") + fact("Signal", decision.signal?.signal || "-") + fact("Confidence", `${decision.signal?.confidence || 0}%`) + fact("Lot", decision.lot_size || "-");
    $("trade-count").textContent = `${trades.count} position${trades.count === 1 ? "" : "s"}`;
    $("trades").innerHTML = trades.open_trades.length ? trades.open_trades.map((t) => `<tr><td>${t.symbol}</td><td>${t.direction}</td><td>${t.lot_size}</td><td>${t.price}</td><td class="${t.profit >= 0 ? "positive" : "negative"}">$${Number(t.profit || 0).toFixed(2)}</td><td>${t.stop_loss || "-"}</td><td>${t.take_profit || "-"}</td></tr>`).join("") : '<tr><td colspan="7" class="muted">No open positions.</td></tr>';
    $("history-summary").textContent = `$${Number(history.net_profit || 0).toFixed(2)} net across ${history.count} closed trades`;
    $("history-stats").innerHTML = fact("Wins", history.wins) + fact("Losses", history.losses) + fact("Gross P/L", `$${Number(history.gross_profit || 0).toFixed(2)}`);
    $("history").innerHTML = history.trades.length ? history.trades.map((t) => `<tr><td>${t.time}</td><td>${t.symbol}</td><td>${t.side}</td><td>${t.volume}</td><td>${t.price}</td><td class="${t.net_profit >= 0 ? "positive" : "negative"}">$${Number(t.net_profit || 0).toFixed(2)}</td></tr>`).join("") : '<tr><td colspan="6" class="muted">No closed trades in this period.</td></tr>';
  } catch (error) {
    $("message").textContent = `Dashboard error: ${error.message}`;
  }
}

$("entry-button").addEventListener("click", async () => {
  const enabling = $("entry-button").dataset.enabled !== "true";
  if (enabling && !window.confirm("Enable live automated entries on the connected MT5 account?")) return;
  const payload = { live_enabled: enabling };
  if (enabling) payload.confirm = "ENABLE_LIVE_TRADING";
  const response = await fetch("/api/control", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
  const result = await response.json();
  $("message").textContent = result.ok ? "Execution control updated." : result.error;
  refresh();
});

refresh();
setInterval(refresh, 1000);
