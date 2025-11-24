import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

class Config:
    """
    Central configuration for the trading bot.
    """
    # Exchange Settings
    EXCHANGE_ID = os.getenv('EXCHANGE_ID', 'binance')
    API_KEY = os.getenv('API_KEY')
    API_SECRET = os.getenv('API_SECRET')
    USE_TESTNET = os.getenv('USE_TESTNET', 'false').lower() == 'true'
    
    # Trading Settings
    TRADING_MODE = os.getenv('TRADING_MODE', 'paper')  # 'paper' or 'live'
    LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')
    
    # Strategy Settings
    TIMEFRAME = '1h'
    SYMBOL = 'BTC/USDT'
    RISK_PER_TRADE = 0.01             # fraction of account equity (1% default)
    MAX_DAILY_LOSS = 0.03             # fraction of equity (3%) -> kill switch
    ATR_PERIOD = 14
    ATR_MULT = 3.0
    MIN_NOTIONAL_USD = 10.0           # min order size in USDT
    SLEEP_BETWEEN_POLL = 30           # seconds

    @classmethod
    def validate(cls):
        """
        Validate that critical configuration is present.
        """
        if not cls.API_KEY or not cls.API_SECRET:
            print("WARNING: API_KEY or API_SECRET not set in .env file.")
