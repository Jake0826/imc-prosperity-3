import pandas as pd
import numpy as np
from datamodel import OrderDepth, TradingState, Order, Trade, Listing, Observation
from typing import List, Dict, Tuple, Optional, DefaultDict
from collections import defaultdict
import heapq
import copy
import logging

class BacktestConfig:
    """Configuration for the backtester"""
    
    def __init__(self, round_number: int, file_paths: Dict[str, str]):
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
