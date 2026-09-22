import MetaTrader5 as mt5
mt5.initialize()

positions = mt5.positions_get()
if positions:
    for p in positions:
        if p.volume > 0.1:  # Close anything bigger than 0.1 lot
            info = mt5.symbol_info(p.symbol)
            tick = mt5.symbol_info_tick(p.symbol)
            filling_mode = info.filling_mode
            if filling_mode == 1:
                filling = mt5.ORDER_FILLING_FOK
            elif filling_mode == 2:
                filling = mt5.ORDER_FILLING_IOC
            else:
                filling = mt5.ORDER_FILLING_RETURN
            
            close_type = mt5.ORDER_TYPE_SELL if p.type == 0 else mt5.ORDER_TYPE_BUY
            price = tick.bid if p.type == 0 else tick.ask
            
            request = {
                'action': mt5.TRADE_ACTION_DEAL,
                'symbol': p.symbol,
                'volume': p.volume,
                'type': close_type,
                'position': p.ticket,
                'price': price,
                'deviation': 20,
                'magic': 123456,
                'comment': 'close_oversized',
                'type_time': mt5.ORDER_TIME_GTC,
                'type_filling': filling,
            }
            result = mt5.order_send(request)
            if result and result.retcode == mt5.TRADE_RETCODE_DONE:
                print(f"CLOSED: {p.symbol} {p.volume} lots (PnL: ${p.profit:.2f})")
            else:
                print(f"FAILED: {p.symbol} {p.volume} lots - {result.comment if result else 'None'}")
else:
    print("No open positions")

mt5.shutdown()
