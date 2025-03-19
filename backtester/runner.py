import pandas as pd
import numpy as np
from datamodel import OrderDepth, TradingState, Order, Trade, Listing, Observation
from typing import List, Dict, Tuple, Optional, DefaultDict
from collections import defaultdict
import heapq
import copy
import logging
from backtest_engine import BacktestEngine
from backtest_config import BacktestConfig
import sys
import os

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(message)s'
)
logger = logging.getLogger(__name__)


def run_backtest():
    """Entry point to run the backtest"""
    # Configuration
    config = BacktestConfig(
        round_number=0,
        file_paths={
            'prices': "imc-prosperity-2-data/round0/prices_round_0_day_-2.csv",
            'trades': "imc-prosperity-2-data/round0/trades_round_0_day_-2_nn.csv"
        }
    )

    #I forgot how to import classes the normal way GGs
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from algorithms.jmerle_round1 import Trader

    # Create and run backtest engine
    engine = BacktestEngine(config, Trader)
    final_pnl, final_positions = engine.run()

    return final_pnl, final_positions


if __name__ == "__main__":
    run_backtest()
