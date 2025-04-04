"""
Backtest Engine Module

This module implements a backtesting engine for trading strategies. It simulates market conditions
and executes trades based on a trader's strategy, tracking positions, PnL, and market interactions.
"""

import pandas as pd
import numpy as np
from datamodel import OrderDepth, TradingState, Order, Trade, Listing, Observation
from typing import List, Dict, Tuple, Optional, DefaultDict
from collections import defaultdict
import heapq
import copy
import logging
import json
from backtest_config import BacktestConfig
from order_matcher import OrderMatcher
from orderbook_utils import OrderBookUtils
from pnl_calculator import PnLCalculator


logger = logging.getLogger(__name__)


class BacktestEngine:
    """
    Main backtesting engine that simulates market conditions and executes trading strategies.

    This class handles:
    - Loading and preprocessing market data
    - Simulating order book and market trades
    - Executing trader strategies
    - Matching orders and updating positions
    - Calculating PnL
    - Logging simulation results
    """

    def __init__(self, config: BacktestConfig, trader_class):
        """
        Initialize the backtesting engine with configuration and trader strategy.

        Args:
            config (BacktestConfig): Configuration settings for the backtest
            trader_class: The trader strategy class to be used for decision making
        """
        self.config = config
        self.trader_class = trader_class
        self.order_matcher = OrderMatcher(config)
        self.positions = copy.deepcopy(config.initial_positions)
        self.pnl = {symbol: 0.0 for symbol in config.tickers + ['total']}
        self.listings = {
            symbol: Listing(symbol=symbol, product=symbol,
                            denomination="SEASHELLS")
            for symbol in config.tickers
        }
        self.trader = trader_class()

    def initialize_data(self) -> Tuple[pd.DataFrame, pd.DataFrame]:
        """
        Load and preprocess price and trade data from CSV files.

        Returns:
            Tuple[pd.DataFrame, pd.DataFrame]: Processed price and trade dataframes
        """
        # Load data from configured file paths
        prices_df = pd.read_csv(self.config.file_paths['prices'], sep=";")
        trades_df = pd.read_csv(self.config.file_paths['trades'], sep=";")

        # Calculate mid prices if not present
        if 'mid_price' not in prices_df.columns:
            prices_df['mid_price'] = np.nan
            mask = (~np.isnan(prices_df['bid_price_1'])) & (
                ~np.isnan(prices_df['ask_price_1']))
            prices_df.loc[mask, 'mid_price'] = (
                prices_df.loc[mask, 'bid_price_1'] +
                prices_df.loc[mask, 'ask_price_1']
            ) / 2

        return prices_df, trades_df

    def run(self) -> Tuple[Dict[str, float], Dict[str, int]]:
        """
        Execute the complete backtest simulation.

        This method:
        1. Loads market data
        2. Iterates through each timestamp
        3. Updates market state
        4. Executes trader strategy
        5. Processes orders and updates positions
        6. Calculates PnL
        7. Logs results

        Returns:
            Tuple[Dict[str, float], Dict[str, int]]: Final PnL and positions
        """
        prices_df, trades_df = self.initialize_data()

        # Initialize for tracking trades
        own_trades = {}
        market_trades = {}

        # Get unique timestamps to iterate through
        unique_timestamps = prices_df['timestamp'].unique()
        timestamps_to_process = range(
            min(unique_timestamps), max(unique_timestamps) + 1, 100)

        for timestamp in timestamps_to_process:
            # Get market data for this timestamp
            order_book = OrderBookUtils.get_order_book(prices_df, timestamp)
            raw_market_trades = OrderBookUtils.get_market_trades(
                trades_df, self.config.tickers, timestamp, self.config.submission_id
            )

            # Create trading state
            state = TradingState(
                traderData="",
                order_depths=order_book,
                own_trades=own_trades,
                market_trades=market_trades,
                listings=self.listings,
                observations=Observation({}, {}),
                timestamp=timestamp,
                position=self.positions
            )

            # Run trader's strategy
            orders, conversions, traderData = self.trader.run(state)

            # Process all orders in a single call
            filled_orders, unfilled_orders, cash_flow, self.positions = (
                self.order_matcher.match_orders(
                    orders=orders,
                    order_book=order_book,
                    market_trades_dict=raw_market_trades,
                    current_positions=self.positions,
                    position_limits=self.config.position_limits,
                    timestamp=timestamp,
                )
            )

            # Update PnL
            self.pnl = PnLCalculator.update_pnl(self.pnl, cash_flow)

            # Save trades for next iteration
            own_trades = filled_orders

            # Filter out raw market trades that we participated in
            market_trades = OrderBookUtils.filter_market_trades(
                raw_market_trades, own_trades)

            # Log all results for this timestamp
            self._log_timestamp_results(
                timestamp,
                own_trades,
                market_trades,
                order_book,
                raw_market_trades,
                orders,
                filled_orders
            )

        # Liquidate positions and recalculate PnL
        final_pnl, final_positions = PnLCalculator.calculate_final_pnl(
            self.pnl, self.positions, prices_df
        )

        logger.info(f"\nFinal PnL: {final_pnl}")

        return final_pnl, final_positions

    def _log_timestamp_results(
        self,
        timestamp: int,
        own_trades: Dict[str, List[Trade]],
        market_trades: Dict[str, List[Trade]],
        order_book: Dict[str, OrderDepth],
        raw_market_trades: Dict[str, List[Trade]],
        orders: Dict[str, List[Order]],
        filled_orders: Dict[str, List[Trade]]
    ) -> None:
        """
        Log detailed results for the current simulation timestamp.

        Args:
            timestamp (int): Current simulation timestamp
            own_trades (Dict[str, List[Trade]]): Trades executed by our strategy
            market_trades (Dict[str, List[Trade]]): All market trades
            order_book (Dict[str, OrderDepth]): Current order book state
            raw_market_trades (Dict[str, List[Trade]]): Unfiltered market trades
            orders (Dict[str, List[Order]]): Orders submitted by our strategy
            filled_orders (Dict[str, List[Trade]]): Orders that were filled
        """
        logger.info(f"\n===== Timestamp: {timestamp} =====")

        # Log order book
        detailed_order_book = {}
        for symbol, depth in order_book.items():
            detailed_order_book[symbol] = {
                "buy_orders": depth.buy_orders,
                "sell_orders": depth.sell_orders
            }
        logger.info(f"OrderBook: {detailed_order_book}")

        # Log raw market trades
        detailed_market_trades = {}
        for symbol, trades_list in raw_market_trades.items():
            detailed_market_trades[symbol] = [
                {
                    "buyer": trade.buyer,
                    "seller": trade.seller,
                    "price": trade.price,
                    "quantity": trade.quantity,
                    "timestamp": trade.timestamp
                } for trade in trades_list
            ]
        logger.info(f"Market Trades: {detailed_market_trades}")

        # Log submitted orders
        detailed_orders = {}
        for symbol, orders_list in orders.items():
            detailed_orders[symbol] = [
                {
                    "price": order.price,
                    "quantity": order.quantity,
                    "side": "BUY" if order.quantity > 0 else "SELL"
                } for order in orders_list
            ]
        logger.info(f"Submitted Orders: {detailed_orders}")

        # Log filled orders
        detailed_filled_orders = {}
        for symbol, trades_list in filled_orders.items():
            detailed_filled_orders[symbol] = [
                {
                    "buyer": trade.buyer,
                    "seller": trade.seller,
                    "price": trade.price,
                    "quantity": trade.quantity,
                    "timestamp": trade.timestamp
                } for trade in trades_list
            ]
        logger.info(f"Filled Orders: {detailed_filled_orders}")

        # Log current positions and PnL
        logger.info(f"Current Positions: {self.positions}")
        logger.info(f"Current PnL: {self.pnl}")

        # Log own trades in a readable format
        logger.info("Trade Summary:")
        for symbol, trades in own_trades.items():
            if trades:
                for trade in trades:
                    direction = "BUY" if trade.buyer == self.config.submission_id else "SELL"
                    logger.info(
                        f"  {direction} {trade.quantity} {symbol} @ {trade.price}")
