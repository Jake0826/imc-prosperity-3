"""
Example script demonstrating how to use the backtester with custom configuration.
"""

import os
import sys
from backtest_config import BacktestConfig
from backtest_engine import BacktestEngine


def run_custom_backtest():
    """
    Run a backtest with custom configuration.

    This example shows how to:
    1. Configure the backtest with custom file paths
    2. Specify a custom trader import
    3. Run the backtest with the custom configuration
    """
    # Create the configuration with custom values
    config = BacktestConfig(
        round_number=1,
        # Custom file paths
        file_paths={
            'prices': "data/custom_round/prices.csv",
            'trades': "data/custom_round/trades.csv"
        },
        # Custom trader import
        trader_import="from my_trading_strategy.my_trader import MyTrader"
    )

    # Add parent directory to Python path to import trading strategy
    sys.path.append(os.path.dirname(
        os.path.dirname(os.path.abspath(__file__))))

    # Execute the import statement from the config
    exec(config.trader_import, globals())

    # Create and run backtest engine
    engine = BacktestEngine(config, MyTrader)
    final_pnl, final_positions = engine.run()

    # Print results
    print(f"Final PnL: {final_pnl}")
    print(f"Final Positions: {final_positions}")

    return final_pnl, final_positions


if __name__ == "__main__":
    run_custom_backtest()
