import ccxt
import logging
from src.config import Config

def check_status():
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(message)s')
    
    # Load Config
    Config.validate()
    
    # Init Exchange
    exchange_class = getattr(ccxt, Config.EXCHANGE_ID)
    exchange = exchange_class({
        'apiKey': Config.API_KEY,
        'secret': Config.API_SECRET,
        'enableRateLimit': True
    })
    
    if Config.USE_TESTNET:
        exchange.set_sandbox_mode(True)
        print("--- TESTNET MODE ---")

    print(f"Checking status for {Config.SYMBOL}...")

    # 1. Check Balance
    try:
        balance = exchange.fetch_balance()
        usdt = balance['total'].get('USDT', 0)
        btc = balance['total'].get('BTC', 0)
        print(f"\nBalance:\n  USDT: {usdt}\n  BTC:  {btc}")
    except Exception as e:
        print(f"Error fetching balance: {e}")

    # 2. Check Open Orders
    try:
        orders = exchange.fetch_open_orders(Config.SYMBOL)
        print(f"\nOpen Orders ({len(orders)}):")
        for order in orders:
            print(f"  [{order['side'].upper()}] {order['amount']} @ {order['price']} (ID: {order['id']})")
            
        if not orders:
            print("  No open orders.")
    except Exception as e:
        print(f"Error fetching orders: {e}")

    # 3. Check Recent Trades (My Trades)
    try:
        trades = exchange.fetch_my_trades(Config.SYMBOL, limit=5)
        print(f"\nRecent Trades ({len(trades)}):")
        for trade in trades:
            print(f"  {trade['datetime']} [{trade['side'].upper()}] {trade['amount']} @ {trade['price']}")
    except Exception as e:
        print(f"Error fetching trades: {e}")

if __name__ == "__main__":
    check_status()
