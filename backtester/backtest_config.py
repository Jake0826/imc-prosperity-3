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

    def __init__(self, round_number: int, file_paths: Dict[str, str] = None, trader_import: str = None):
        """
        Initialize backtesting configuration.

        Args:
            round_number (int): The trading round number
            file_paths (Dict[str, str], optional): Paths to market data files
            trader_import (str, optional): The import statement for the trader module
        """
        self.round = round_number


        self.file_paths = {
            'prices': "data/imc_prosperity_3/round-1-island-data-bottle/prices_round_1_day_0.csv",
            'trades': "data/imc_prosperity_3/round-1-island-data-bottle/trades_round_1_day_0.csv"
        }

        self.trader_import = "from algorithmic_trading.round1.trader2_modified import Trader"


        self.position_limits = {'SQUID_INK': 50, 'RAINFOREST_RESIN': 50, 'KELP': 50}
        self.submission_id = "YOU"

        self.tickers = ['SQUID_INK', 'RAINFOREST_RESIN', 'KELP']
        self.initial_positions = {symbol: 0 for symbol in self.tickers}
