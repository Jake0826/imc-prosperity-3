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

    def __init__(self, round_number: int, file_paths: Dict[str, str]):
        """
        Initialize backtesting configuration.

        Args:
            round_number (int): The trading round number
            file_paths (Dict[str, str]): Paths to market data files
        """
        self.round = round_number
        self.file_paths = file_paths
        self.position_limits = {'AMETHYSTS': 20, 'STARFRUIT': 20}
        self.submission_id = "YOU"

        # Map rounds to their respective tickers
        self.round_to_tickers = {0: ['STARFRUIT', 'AMETHYSTS']}
        if self.round not in self.round_to_tickers:
            raise ValueError(f"Invalid round number: {self.round}")

        self.tickers = self.round_to_tickers[self.round]
        self.initial_positions = {symbol: 0 for symbol in self.tickers}
