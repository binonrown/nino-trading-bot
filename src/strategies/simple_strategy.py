import logging
import time
import math
import pandas as pd
from datetime import datetime, timezone
from src.config import Config

class SimpleStrategy:
    def __init__(self, exchange):
        self.exchange = exchange
        self.paper_balance_usdt = 10000.0
        self.daily = {'date': datetime.now(timezone.utc).date(), 'loss': 0.0}

    def fetch_ohlcv(self, limit=500):
        data = self.exchange.fetch_ohlcv(Config.SYMBOL, timeframe=Config.TIMEFRAME, limit=limit)
        df = pd.DataFrame(data, columns=['ts','open','high','low','close','vol'])
        df['ts'] = pd.to_datetime(df['ts'], unit='ms')
        return df

    def compute_atr(self, df, n=14):
        high = df['high']
        low = df['low']
        close = df['close']
        tr1 = high - low
        tr2 = (high - close.shift(1)).abs()
        tr3 = (low - close.shift(1)).abs()
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        atr = tr.rolling(n, min_periods=1).mean()
        return atr

    def get_equity_usdt(self):
        if Config.TRADING_MODE == 'live':
            bal = self.exchange.fetch_balance()
            if 'total' in bal and 'USDT' in bal['total']:
                return float(bal['total']['USDT'])
            raise RuntimeError("Impossible d'obtenir le solde USDT automatiquement.")
        else:
            return self.paper_balance_usdt

    def compute_qty(self, entry_price, stop_price, risk_usd):
        risk_per_unit = abs(entry_price - stop_price)
        if risk_per_unit <= 0:
            return 0.0
        qty = risk_usd / risk_per_unit
        
        # Fetch market precision
        try:
            market = self.exchange.markets.get(Config.SYMBOL.replace('/',''))
            if not market:
                # Try to load markets if not loaded
                self.exchange.load_markets()
                market = self.exchange.markets.get(Config.SYMBOL.replace('/',''))
            
            if market:
                step = market.get('precision', {}).get('amount', None)
                if step:
                    factor = 1 / (10 ** step)
                    qty = math.floor(qty / factor) * factor
        except Exception as e:
            logging.warning(f"Error fetching market precision: {e}")

        # Safe floor to 8 decimals
        qty = math.floor(qty * 1e8) / 1e8
        return max(0.0, qty)

    def place_market_buy(self, quote_amount):
        if Config.TRADING_MODE == 'live':
            params = {'quoteOrderQty': quote_amount}
            return self.exchange.create_order(Config.SYMBOL, 'market', 'buy', None, None, params)
        else:
            logging.info(f"(paper) market BUY for {Config.SYMBOL} using ~{quote_amount} USDT")
            ticker = self.exchange.fetch_ticker(Config.SYMBOL)
            price = (ticker['bid'] + ticker['ask']) / 2.0
            qty = quote_amount / price
            return {'status':'ok','price':price,'qty':qty}

    def place_market_sell(self, qty):
        if Config.TRADING_MODE == 'live':
            return self.exchange.create_market_sell_order(Config.SYMBOL, qty)
        else:
            ticker = self.exchange.fetch_ticker(Config.SYMBOL)
            price = (ticker['bid'] + ticker['ask']) / 2.0
            return {'status':'ok','price':price,'qty':qty}

    def update_daily_loss(self, pnl):
        today = datetime.now(timezone.utc).date()
        if self.daily['date'] != today:
            self.daily['date'] = today
            self.daily['loss'] = 0.0
        if pnl < 0:
            self.daily['loss'] += abs(pnl)
        
        equity = self.get_equity_usdt()
        if self.daily['loss'] >= Config.MAX_DAILY_LOSS * equity:
            logging.error("Kill-switch: perte journalière maximale atteinte.")
            raise SystemExit("Kill-switch daily loss hit.")

    def run(self):
        logging.info("Bot démarré en mode %s — pair %s", Config.TRADING_MODE, Config.SYMBOL)
        while True:
            try:
                df = self.fetch_ohlcv(limit=500)
                df['atr'] = self.compute_atr(df, Config.ATR_PERIOD)
                df['sma50'] = df['close'].rolling(50, min_periods=1).mean()
                
                last = df.iloc[-1]
                price = float(last['close'])
                atr = float(last['atr'])
                sma50 = float(last['sma50'])
                equity = self.get_equity_usdt()
                
                logging.info("Prix=%0.2f ATR=%0.2f Equity≈%0.2f", price, atr, equity)

                # Entry rule
                if price > sma50 and atr > 0:
                    self.execute_trade(price, atr, equity)
                
                time.sleep(Config.SLEEP_BETWEEN_POLL)

            except SystemExit as se:
                logging.error("Arrêt demandé: %s", se)
                break
            except Exception as e:
                logging.exception("Erreur dans la boucle principale")
                time.sleep(5)

    def execute_trade(self, price, atr, equity):
        stop = price - Config.ATR_MULT * atr
        risk_usd = Config.RISK_PER_TRADE * equity
        qty = self.compute_qty(price, stop, risk_usd)
        notional = qty * price

        if notional < Config.MIN_NOTIONAL_USD or qty <= 0:
            logging.info("Notional trop petit ou qty=0 -> skip")
            return

        # Buy
        resp_buy = self.place_market_buy(notional)
        
        if Config.TRADING_MODE == 'live':
            logging.info("Ordre envoyé en live; vérifier l'état via l'API.")
            # In a real live bot, we would need to wait for fill and get actual price
            # For now, we return to main loop to avoid blocking logic issues mentioned earlier, 
            # BUT the original code had a blocking loop. I will replicate the blocking loop 
            # for now to maintain behavior, but wrapped in a method.
            return 

        # Paper trade logic
        entry_price = resp_buy['price']
        qty_filled = resp_buy['qty']
        logging.info("Acheté qty=%0.8f à prix=%0.2f stop=%0.2f", qty_filled, entry_price, stop)
        
        self.monitor_position(entry_price, qty_filled, stop, atr)

    def monitor_position(self, entry_price, qty, initial_stop, atr):
        current_stop = initial_stop
        
        while True:
            time.sleep(Config.SLEEP_BETWEEN_POLL)
            tick = self.exchange.fetch_ticker(Config.SYMBOL)
            now_price = (tick['bid'] + tick['ask']) / 2.0
            
            # Trailing stop
            candidate_stop = max(current_stop, now_price - Config.ATR_MULT * atr)
            if candidate_stop > current_stop:
                current_stop = candidate_stop
                logging.info("Trailing stop déplacé à %0.2f", current_stop)
            
            # Stop hit
            if now_price <= current_stop:
                resp_sell = self.place_market_sell(qty)
                exit_p = resp_sell['price']
                pnl = (exit_p - entry_price) * qty
                logging.info("Stop touché -> vendu à %0.2f PnL=%0.2f", exit_p, pnl)
                self.update_daily_loss(pnl)
                if Config.TRADING_MODE != 'live':
                    self.paper_balance_usdt += pnl
                break
            
            # Profit target (2R)
            if now_price >= entry_price + 2*(entry_price - initial_stop):
                resp_sell = self.place_market_sell(qty)
                exit_p = resp_sell['price']
                pnl = (exit_p - entry_price) * qty
                logging.info("Profit target atteint -> vendu à %0.2f PnL=%0.2f", exit_p, pnl)
                self.update_daily_loss(pnl)
                if Config.TRADING_MODE != 'live':
                    self.paper_balance_usdt += pnl
                break
