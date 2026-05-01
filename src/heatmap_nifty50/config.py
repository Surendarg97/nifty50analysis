from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
SRC_DIR = BASE_DIR / "src"
DATA_DIR = BASE_DIR / "data"
LOG_DIR = BASE_DIR / "logs"
WEIGHTS_PATH = DATA_DIR / "nifty50_weights.csv"
INSTRUMENT_MAP_PATH = DATA_DIR / "instrument_map.json"
TOKEN_FILE_PATH = BASE_DIR / "upstox_token.txt"
DATABASE_PATH = DATA_DIR / "heatmap_nifty50.db"
APP_LOG_PATH = LOG_DIR / "app.log"
ENGINE_LOG_PATH = LOG_DIR / "engine.log"

AUTHORIZE_URL_V3 = "https://api.upstox.com/v3/feed/market-data-feed/authorize"
INSTRUMENT_MASTER_URL = "https://assets.upstox.com/market-quote/instruments/exchange/NSE.json.gz"
HISTORICAL_CANDLE_URL = "https://api.upstox.com/v3/historical-candle"
NIFTY50_INDEX_KEY = "NSE_INDEX|Nifty 50"
WS_ORIGIN = "https://api.upstox.com"
DEFAULT_REFRESH_SECONDS = 60
