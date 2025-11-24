import logging
import ccxt
from src.config import Config
from src.strategies.simple_strategy import SimpleStrategy

def main():
    # Setup logging
    logging.basicConfig(level=getattr(logging, Config.LOG_LEVEL), 
                        format='%(asctime)s %(levelname)s %(message)s')

    Config.validate()

    # Initialize Exchange
    logging.info(f"Initializing exchange: {Config.EXCHANGE_ID}")
    exchange_params = {'enableRateLimit': True}
    if Config.TRADING_MODE == 'live':
        exchange_params.update({
            'apiKey': Config.API_KEY, 
            'secret': Config.API_SECRET
        })
    
    try:
        exchange_class = getattr(ccxt, Config.EXCHANGE_ID)
        exchange = exchange_class(exchange_params)
        if Config.USE_TESTNET:
            exchange.set_sandbox_mode(True)
            logging.info("Running in SANDBOX/TESTNET mode")
        exchange.load_markets()
    except Exception as e:
        logging.error(f"Failed to initialize exchange: {e}")
        return

    # Initialize and Run Strategy
    strategy = SimpleStrategy(exchange)
    strategy.run()

if __name__ == "__main__":
    main()