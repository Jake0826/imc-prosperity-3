"""
Backtest Runner Module

This module serves as the entry point for running backtests. It handles:
- Setting up logging with timestamped files
- Configuring the backtest environment
- Loading and running the trading strategy
- Executing the backtest simulation
"""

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
from datetime import datetime

# Create logs directory if it doesn't exist
logs_dir = "backtester/logs"
os.makedirs(logs_dir, exist_ok=True)

# Generate a filename with the current timestamp
timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
log_filename = f"{timestamp}.log"

# Configure logging to write to the timestamped file
logging.basicConfig(
    level=logging.INFO,
    format='%(message)s',
    filename=os.path.join(logs_dir, log_filename),
    filemode='w'
)

logger = logging.getLogger(__name__)


def run_backtest():
    """
    Entry point to run the backtest simulation.

    This function:
    1. Sets up the backtest configuration
    2. Loads the trading strategy
    3. Creates and runs the backtest engine
    4. Returns final PnL and positions

    Returns:
        Tuple[Dict[str, float], Dict[str, int]]: Final PnL and positions
    """
    # Create the configuration with default values
    # Users can modify the BacktestConfig class to change these defaults
    config = BacktestConfig(round_number=0)

    # Add parent directory to Python path to import trading strategy
    sys.path.append(os.path.dirname(
        os.path.dirname(os.path.abspath(__file__))))

    # Parse the import statement to get module and class names
    import_statement = config.trader_import
    # Example: "from algorithmic_trading.tutorial.Trader import Trader"
    parts = import_statement.split()
    if len(parts) >= 4 and parts[0] == "from" and parts[2] == "import":
        module_path = parts[1]
        class_name = parts[3]

        # Import the module
        import importlib
        module = importlib.import_module(module_path)

        # Get the class from the module
        Trader = getattr(module, class_name)
    else:
        # Fallback to default import if the format is unexpected
        raise ValueError(
            "Invalid import statement format. Expected format: 'from module_path import class_name'")

    # Create and run backtest engine
    engine = BacktestEngine(config, Trader)
    final_pnl, final_positions = engine.run()

    return final_pnl, final_positions


if __name__ == "__main__":
    run_backtest()
