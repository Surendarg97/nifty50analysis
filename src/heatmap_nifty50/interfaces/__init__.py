from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, Tuple

import pandas as pd

from heatmap_nifty50.models import MarketInstrument, Timeframe


class ICandleClient(ABC):
    @abstractmethod
    def get_candles(self, instrument_key: str, timeframe_key: str) -> Tuple[pd.DataFrame, Timeframe]:
        pass


class IMarketBriefService(ABC):
    @abstractmethod
    def build_market_brief(self, access_token: str) -> Dict[str, Any]:
        pass


class IEngine(ABC):
    @abstractmethod
    def start(self) -> None:
        pass

    @abstractmethod
    def stop(self) -> None:
        pass

    @abstractmethod
    def get_status(self) -> Any:
        pass

    @abstractmethod
    def get_dataframe(self) -> pd.DataFrame:
        pass

    @abstractmethod
    def get_total_contribution(self) -> float:
        pass

    @abstractmethod
    def get_sector_summary(self) -> pd.DataFrame:
        pass

    @abstractmethod
    def get_market_snapshot(self) -> Dict[str, Dict[str, Any]]:
        pass

    @abstractmethod
    def get_breadth_summary(self) -> Dict[str, int]:
        pass

    @abstractmethod
    def get_market_signal(self) -> str:
        pass
