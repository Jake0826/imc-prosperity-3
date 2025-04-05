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
        # Initialize both realized and unrealized PnL
        self.realized_pnl = {
            symbol: 0.0 for symbol in config.tickers + ['total']}
        self.unrealized_pnl = {
            symbol: 0.0 for symbol in config.tickers + ['total']}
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

        # Check if mid_price column exists, create it if not
        if 'mid_price' not in prices_df.columns:
            prices_df['mid_price'] = np.nan

        # Sort by timestamp to ensure we process in chronological order
        prices_df = prices_df.sort_values('timestamp')

        # Process each row to calculate or update mid prices
        for idx, row in prices_df.iterrows():
            bid_price = row['bid_price_1']
            ask_price = row['ask_price_1']

            # Only update mid_price if it's NaN
            if np.isnan(prices_df.at[idx, 'mid_price']):
                # If we have both bid and ask, calculate midprice
                if not np.isnan(bid_price) and not np.isnan(ask_price):
                    midprice = (bid_price + ask_price) / 2
                # If we only have bid price, use it as midprice
                elif not np.isnan(bid_price):
                    midprice = bid_price
                # If we only have ask price, use it as midprice
                elif not np.isnan(ask_price):
                    midprice = ask_price
                # If we have neither, leave as NaN
                else:
                    midprice = np.nan

                prices_df.at[idx, 'mid_price'] = midprice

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
        # Step 1: Load market data
        prices_df, trades_df = self.initialize_data()

        # Step 2: Initialize tracking variables
        own_trades = {}  # Trades executed by our strategy
        # All market trades (from trades csv file)
        market_trades = {}

        # Step 3: Get timestamps to process
        unique_timestamps = prices_df['timestamp'].unique()
        timestamps_to_process = range(
            min(unique_timestamps), max(unique_timestamps) + 1, 100)

        # Step 4: Process each timestamp
        for timestamp in timestamps_to_process:
            logger.info(f"\n===== Processing Timestamp: {timestamp} =====")

            # Step 4a: Get current market state
            order_book = OrderBookUtils.get_order_book(prices_df, timestamp)
            market_trades = OrderBookUtils.get_market_trades(
                trades_df, self.config.tickers, timestamp, self.config.submission_id
            )
            market_trades_copy = copy.deepcopy(market_trades)

            # Step 4b: Create trading state for the trader
            state = TradingState(
                traderData="",
                order_depths=order_book,
                own_trades=own_trades,
                market_trades=market_trades_copy,  # Pass all market trades to the trader
                listings=self.listings,
                observations=Observation({}, {}),
                timestamp=timestamp,
                position=self.positions
            )

            # Step 4c: Run trader's strategy to get orders
            orders, conversions, traderData = self.trader.run(state)

            # Step 4d: Process orders and match against order book and market trades
            filled_orders, unfilled_orders, cash_flow, self.positions = (
                self.order_matcher.match_orders(
                    orders=orders,
                    order_book=order_book,
                    market_trades_dict=market_trades_copy,
                    current_positions=self.positions,
                    position_limits=self.config.position_limits,
                    timestamp=timestamp,
                )
            )

            # Step 4e: Update realized PnL based on cash flow from trades
            self.realized_pnl = PnLCalculator.update_pnl(
                self.realized_pnl, cash_flow)

            # Step 4f: Calculate unrealized PnL based on current positions and mid prices
            for symbol in self.config.tickers:
                self.unrealized_pnl[symbol] = 0.0

                if self.positions.get(symbol, 0) != 0:
                    # Get the current mid price for this symbol
                    current_prices = prices_df[prices_df['timestamp']
                                               == timestamp]
                    symbol_prices = current_prices[current_prices['product'] == symbol]

                    if not symbol_prices.empty and not np.isnan(symbol_prices.iloc[0]['mid_price']):
                        mid_price = symbol_prices.iloc[0]['mid_price']
                        self.unrealized_pnl[symbol] = self.positions.get(
                            symbol, 0) * mid_price

            # Calculate total unrealized PnL
            self.unrealized_pnl['total'] = sum(self.unrealized_pnl.values())

            # Combine realized and unrealized PnL
            for symbol in self.config.tickers + ['total']:
                self.pnl[symbol] = self.realized_pnl[symbol] + \
                    self.unrealized_pnl[symbol]

            # Log the PnL components
            logger.info(f"Realized PnL: {self.realized_pnl}")
            logger.info(f"Unrealized PnL: {self.unrealized_pnl}")
            logger.info(f"Total PnL: {self.pnl}")

            # Step 4g: Update own trades for next iteration
            own_trades = filled_orders

            # Step 4h: Log results for this timestamp
            self._log_timestamp_results(
                timestamp=timestamp,
                own_trades=own_trades,
                order_book=order_book,
                raw_market_trades=market_trades,  # Log all market trades
                orders=orders,
                filled_orders=filled_orders
            )

        # Step 5: Calculate final PnL after liquidating positions
        # For final PnL, we only need to consider realized PnL since positions will be liquidated
        final_pnl, final_positions = PnLCalculator.calculate_final_pnl(
            self.realized_pnl, self.positions, prices_df
        )

        logger.info(f"\nFinal PnL: {final_pnl}")

        return final_pnl, final_positions

    def _log_timestamp_results(
        self,
        timestamp: int,
        own_trades: Dict[str, List[Trade]],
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
            order_book (Dict[str, OrderDepth]): Current order book state
            raw_market_trades (Dict[str, List[Trade]]): All market trades (including those we participated in)
            orders (Dict[str, List[Order]]): Orders submitted by our strategy
            filled_orders (Dict[str, List[Trade]]): Orders that were filled
        """
        # Step 1: Log order book state
        detailed_order_book = {}
        for symbol, depth in order_book.items():
            detailed_order_book[symbol] = {
                "buy_orders": depth.buy_orders,
                "sell_orders": depth.sell_orders
            }
        logger.info(f"OrderBook: {detailed_order_book}")

        # Step 2: Log all market trades (including those we participated in)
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

        # Step 3: Log orders submitted by our strategy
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

        # Step 4: Log orders that were filled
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

        # Step 5: Log current positions and PnL
        logger.info(f"Current Positions: {self.positions}")
        logger.info(f"Current PnL: {self.pnl}")

        # Step 6: Log a summary of our trades in a readable format
        logger.info("Trade Summary:")
        for symbol, trades in own_trades.items():
            if trades:
                for trade in trades:
                    direction = "BUY" if trade.buyer == self.config.submission_id else "SELL"
                    logger.info(
                        f"  {direction} {trade.quantity} {symbol} @ {trade.price}")
