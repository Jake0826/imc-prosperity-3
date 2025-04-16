"""
Backtest Configuration Module

This module defines the configuration settings for the backtesting engine.
It handles round-specific settings, file paths, position limits, and other
trading parameters needed for simulation.
"""

import pandas as pd
import numpy as np
from datamodel import OrderDepth, TradingState, Order, Trade, Listing, Observation
from typing import List, Dict, Tuple, Optional, DefaultDict
from collections import defaultdict
import heapq
import copy
import logging


class BacktestConfig:
    """
    Configuration settings for the backtesting engine.

    This class manages:
    - Round-specific settings and tickers
    - File paths for market data
    - Position limits for each product
    - Initial positions and trading parameters
    """

    def __init__(
        self,
        round_number: int,
        file_paths: Dict[str, str] = None,
        trader_import: str = None,
    ):
        """
        Initialize backtesting configuration.

        Args:
            round_number (int): The trading round number
            file_paths (Dict[str, str], optional): Paths to market data files
            trader_import (str, optional): The import statement for the trader module
        """
        self.round = round_number

        self.file_paths = {
            "prices": "data/imc_prosperity_3/round-3-island-data-bottle/prices_round_3_day_2.csv",
            "trades": "data/imc_prosperity_3/round-3-island-data-bottle/trades_round_3_day_2.csv",
        }

        self.trader_import = "from algorithmic_trading.round3.trader3_modified import Trader"

        # --- UPDATED Section ---
        # Define ALL products and limits for Round 3
        self.tickers = [
            # Previous Rounds
            "RAINFOREST_RESIN",
            "KELP",
            "SQUID_INK",
            "CROISSANTS",
            "JAMS",
            "DJEMBES",
            "PICNIC_BASKET1",
            "PICNIC_BASKET2",
            "VOLCANIC_ROCK",
            "VOLCANIC_ROCK_VOUCHER_9500",
            "VOLCANIC_ROCK_VOUCHER_9750",
            "VOLCANIC_ROCK_VOUCHER_10000",
            "VOLCANIC_ROCK_VOUCHER_10250",
            "VOLCANIC_ROCK_VOUCHER_10500",
        ]

        self.position_limits = {
            "RAINFOREST_RESIN": 50,
            "KELP": 50,
            "SQUID_INK": 50,
            "CROISSANTS": 250,
            "JAMS": 350,
            "DJEMBES": 60,
            "PICNIC_BASKET1": 60,
            "PICNIC_BASKET2": 100,
            "VOLCANIC_ROCK": 400,
            "VOLCANIC_ROCK_VOUCHER_9500": 200,
            "VOLCANIC_ROCK_VOUCHER_9750": 200,
            "VOLCANIC_ROCK_VOUCHER_10000": 200,
            "VOLCANIC_ROCK_VOUCHER_10250": 200,
            "VOLCANIC_ROCK_VOUCHER_10500": 200,
        }

        self.submission_id = "YOU"  # Submission ID used in backtest logs

        self.initial_positions = {symbol: 0 for symbol in self.tickers}
