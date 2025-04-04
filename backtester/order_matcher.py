"""
Order Matcher Module

This module implements order matching functionality for the backtesting engine.
It handles matching orders against both the order book and market trades, enforcing
position limits and maintaining proper order execution logic.
"""

import pandas as pd
import numpy as np
from datamodel import OrderDepth, TradingState, Order, Trade, Listing, Observation
from typing import List, Dict, Tuple, Optional, DefaultDict, Any
from collections import defaultdict
import copy
import logging

# Create a module-level logger
logger = logging.getLogger(__name__)


class MarketTrade:
    """
    Helper class to track remaining quantities for market trades.

    This class maintains separate counters for buy and sell quantities
    to ensure proper matching against market trades.
    """

    def __init__(self, trade: Trade, buy_quantity: int, sell_quantity: int):
        """
        Initialize a market trade tracker.

        Args:
            trade (Trade): The original trade object
            buy_quantity (int): Remaining quantity available for buy orders
            sell_quantity (int): Remaining quantity available for sell orders
        """
        self.trade = trade
        self.buy_quantity = buy_quantity
        self.sell_quantity = sell_quantity


class OrderMatcher:
    """
    Handles the matching of orders against the order book and market trades.

    This class implements the core order matching logic, including:
    - Matching orders against the order book at best prices
    - Matching remaining orders against market trades
    - Enforcing position limits
    - Tracking executed trades and cash flows
    """

    def __init__(self, config: Any):
        """
        Initialize the order matcher with configuration settings.

        Args:
            config: Configuration object containing trading parameters
        """
        self.config = config

    def match_orders(
        self,
        orders: Dict[str, List[Order]],
        order_book: Dict[str, OrderDepth],
        market_trades_dict: Dict[str, List[Trade]],
        current_positions: Dict[str, int],
        position_limits: Dict[str, int],
        timestamp: int,
    ) -> Tuple[Dict[str, List[Trade]], Dict[str, List[Order]], Dict[str, float], Dict[str, int]]:
        """
        Match orders against the order book at best prices, then against market trades.

        The matching process follows these steps:
        1. Enforce position limits
        2. For each symbol:
           a. Match orders against the order book
           b. Match remaining orders against market trades
           c. Track executed trades and update positions

        Args:
            orders: Dictionary mapping symbols to lists of orders
            order_book: Dictionary mapping symbols to OrderDepth objects
            market_trades_dict: Dictionary mapping symbols to lists of market trades
            current_positions: Current positions by symbol
            position_limits: Position limits by symbol
            timestamp: Current timestamp

        Returns:
            tuple containing:
            - executed_trades: Dictionary of executed trades by symbol
            - unfilled_orders: Dictionary of unfilled orders by symbol
            - cash_delta: Dictionary of cash changes by symbol
            - updated_positions: Dictionary of updated positions by symbol
        """
        executed_trades = defaultdict(list)
        unfilled_orders = defaultdict(list)
        cash_delta = defaultdict(float)
        updated_positions = copy.deepcopy(current_positions)

        # Prepare market trades for matching
        market_trades: Dict[str, List[MarketTrade]] = {}
        for symbol, trades in market_trades_dict.items():
            market_trades[symbol] = [MarketTrade(
                t, t.quantity, t.quantity) for t in trades]

        # First enforce position limits - reject ALL orders for a product if ANY would exceed limits
        self._enforce_limits(orders, updated_positions, position_limits)

        # Process orders product by product
        for symbol in order_book.keys():
            if symbol not in orders:
                continue

            new_trades = []

            # Process each order for this symbol
            for order in orders[symbol]:
                # Match against order book first
                order_trades = self._match_order(
                    order,
                    order_book[symbol],
                    updated_positions,
                    cash_delta,
                    symbol,
                    timestamp
                )

                new_trades.extend(order_trades)

                # If order is still not fully filled and market trade matching is enabled
                if order.quantity != 0:
                    # Then try to match against market trades
                    market_order_trades = self._match_order_with_market_trades(
                        order,
                        market_trades.get(symbol, []),
                        updated_positions,
                        cash_delta,
                        symbol,
                        timestamp
                    )
                    new_trades.extend(market_order_trades)

                # If order is still not fully filled, add to unfilled orders
                if order.quantity != 0:
                    unfilled_orders[symbol].append(order)

            # Store matched trades for this symbol
            if new_trades:
                executed_trades[symbol] = new_trades

        # Update market trades quantities
        for symbol, trades in market_trades.items():
            for trade in trades:
                trade.trade.quantity = min(
                    trade.buy_quantity, trade.sell_quantity)

        return executed_trades, unfilled_orders, cash_delta, updated_positions

    def _enforce_limits(
        self,
        orders: Dict[str, List[Order]],
        positions: Dict[str, int],
        position_limits: Dict[str, int]
    ) -> None:
        """
        Enforce position limits by removing ALL orders for a product if ANY would exceed limits.

        This implements a strict position limit enforcement where:
        - If any order would cause a position limit violation, all orders for that product are rejected
        - This matches the reference implementation's behavior

        Args:
            orders: Dictionary of orders by symbol
            positions: Current positions by symbol
            position_limits: Position limits by symbol
        """
        products_to_remove = []

        for symbol, symbol_orders in orders.items():
            position = positions.get(symbol, 0)
            limit = position_limits.get(symbol, float('inf'))

            # Calculate total position changes
            total_buy = sum(
                order.quantity for order in symbol_orders if order.quantity > 0)
            total_sell = sum(abs(order.quantity)
                             for order in symbol_orders if order.quantity < 0)

            # Check if either long or short limit would be exceeded
            if position + total_buy > limit or position - total_sell < -limit:
                products_to_remove.append(symbol)
                logger.info(
                    f"Orders for product {symbol} exceeded limit of {limit}")

        # Remove all orders for products that would exceed limits
        for symbol in products_to_remove:
            orders.pop(symbol)

    def _match_order(
        self,
        order: Order,
        order_depth: OrderDepth,
        positions: Dict[str, int],
        cash_delta: DefaultDict[str, float],
        symbol: str,
        timestamp: int
    ) -> List[Trade]:
        """
        Match an order against the order book.

        Routes the order to the appropriate matching function based on whether
        it's a buy or sell order.

        Args:
            order: The order to match
            order_depth: Current order book depth
            positions: Current positions
            cash_delta: Cash flow tracking
            symbol: Trading symbol
            timestamp: Current timestamp

        Returns:
            List of executed trades
        """
        if order.quantity > 0:
            return self._match_buy_order(order, order_depth, positions, cash_delta, symbol, timestamp)
        elif order.quantity < 0:
            return self._match_sell_order(order, order_depth, positions, cash_delta, symbol, timestamp)
        return []

    def _match_buy_order(
        self,
        order: Order,
        order_depth: OrderDepth,
        positions: Dict[str, int],
        cash_delta: DefaultDict[str, float],
        symbol: str,
        timestamp: int
    ) -> List[Trade]:
        """
        Match a buy order against the order book.

        Process:
        1. Find all sell orders with prices <= order price
        2. Match at best prices first
        3. Update positions and cash flow
        4. Update order book
        5. Continue until order is filled or no more matches

        Args:
            order: The buy order to match
            order_depth: Current order book depth
            positions: Current positions
            cash_delta: Cash flow tracking
            symbol: Trading symbol
            timestamp: Current timestamp

        Returns:
            List of executed trades
        """
        trades = []

        # Get matching sell orders (prices <= order price)
        price_matches = sorted(
            price for price in order_depth.sell_orders.keys() if price <= order.price)

        for price in price_matches:
            # Sell orders have negative quantities in the reference implementation
            volume = min(order.quantity, abs(order_depth.sell_orders[price]))

            if volume <= 0:
                continue

            # Create trade
            trade = Trade(
                symbol=symbol,
                price=price,
                quantity=volume,
                buyer=self.config.submission_id,
                seller="",
                timestamp=timestamp
            )
            trades.append(trade)

            # Update position and cash
            positions[symbol] = positions.get(symbol, 0) + volume
            cash_delta[symbol] -= price * volume

            # Update order book - note that sell orders have negative quantities
            # Adding because quantity is negative
            order_depth.sell_orders[price] += volume
            if order_depth.sell_orders[price] == 0:
                order_depth.sell_orders.pop(price)

            # Reduce remaining order quantity
            order.quantity -= volume

            # Stop if order is fully filled
            if order.quantity == 0:
                break

        return trades

    def _match_sell_order(
        self,
        order: Order,
        order_depth: OrderDepth,
        positions: Dict[str, int],
        cash_delta: DefaultDict[str, float],
        symbol: str,
        timestamp: int
    ) -> List[Trade]:
        """
        Match a sell order against the order book.

        Process:
        1. Find all buy orders with prices >= order price
        2. Match at best prices first (highest to lowest)
        3. Update positions and cash flow
        4. Update order book
        5. Continue until order is filled or no more matches

        Args:
            order: The sell order to match
            order_depth: Current order book depth
            positions: Current positions
            cash_delta: Cash flow tracking
            symbol: Trading symbol
            timestamp: Current timestamp

        Returns:
            List of executed trades
        """
        trades = []

        # Get matching buy orders (prices >= order price), sorted high to low
        price_matches = sorted(
            (price for price in order_depth.buy_orders.keys() if price >= order.price),
            reverse=True
        )

        for price in price_matches:
            # Make sure we use the absolute value of order.quantity (it's negative for sell)
            volume = min(abs(order.quantity), order_depth.buy_orders[price])

            if volume <= 0:
                continue

            # Create trade
            trade = Trade(
                symbol=symbol,
                price=price,
                quantity=volume,
                buyer="",
                seller=self.config.submission_id,
                timestamp=timestamp
            )
            trades.append(trade)

            # Update position and cash
            positions[symbol] = positions.get(symbol, 0) - volume
            cash_delta[symbol] += price * volume

            # Update order book
            order_depth.buy_orders[price] -= volume
            if order_depth.buy_orders[price] == 0:
                order_depth.buy_orders.pop(price)

            # Reduce remaining order quantity (adding because quantity is negative)
            order.quantity += volume

            # Stop if order is fully filled
            if order.quantity == 0:
                break

        return trades

    def _match_order_with_market_trades(
        self,
        order: Order,
        market_trades: List[MarketTrade],
        positions: Dict[str, int],
        cash_delta: DefaultDict[str, float],
        symbol: str,
        timestamp: int
    ) -> List[Trade]:
        """Match an order against market trades"""
        if order.quantity > 0:
            return self._match_buy_order_with_market_trades(order, market_trades, positions, cash_delta, symbol, timestamp)
        elif order.quantity < 0:
            return self._match_sell_order_with_market_trades(order, market_trades, positions, cash_delta, symbol, timestamp)
        return []

    def _match_buy_order_with_market_trades(
        self,
        order: Order,
        market_trades: List[MarketTrade],
        positions: Dict[str, int],
        cash_delta: DefaultDict[str, float],
        symbol: str,
        timestamp: int
    ) -> List[Trade]:
        """Match a buy order against market trades"""
        trades = []

        for market_trade in market_trades:
            # Skip if no sell quantity or price too high
            if market_trade.sell_quantity <= 0 or market_trade.trade.price > order.price:
                continue

            # Determine executable quantity
            volume = min(order.quantity, market_trade.sell_quantity)

            # Create trade
            trade = Trade(
                symbol=symbol,
                price=order.price,  # Use limit price for market trades
                quantity=volume,
                buyer=self.config.submission_id,
                seller=market_trade.trade.seller,
                timestamp=timestamp
            )
            trades.append(trade)

            # Update position and cash
            positions[symbol] = positions.get(symbol, 0) + volume
            cash_delta[symbol] -= order.price * volume

            # Update market trade available quantity
            market_trade.sell_quantity -= volume

            # Update order quantity
            order.quantity -= volume

            # Stop if order is fully filled
            if order.quantity == 0:
                break

        return trades

    def _match_sell_order_with_market_trades(
        self,
        order: Order,
        market_trades: List[MarketTrade],
        positions: Dict[str, int],
        cash_delta: DefaultDict[str, float],
        symbol: str,
        timestamp: int
    ) -> List[Trade]:
        """Match a sell order against market trades"""
        trades = []

        for market_trade in market_trades:
            # Skip if no buy quantity or price too low
            if market_trade.buy_quantity <= 0 or market_trade.trade.price < order.price:
                continue

            # Determine executable quantity (remember order.quantity is negative)
            volume = min(abs(order.quantity), market_trade.buy_quantity)

            # Create trade
            trade = Trade(
                symbol=symbol,
                price=order.price,  # Use limit price for market trades
                quantity=volume,
                buyer=market_trade.trade.buyer,
                seller=self.config.submission_id,
                timestamp=timestamp
            )
            trades.append(trade)

            # Update position and cash
            positions[symbol] = positions.get(symbol, 0) - volume
            cash_delta[symbol] += order.price * volume

            # Update market trade available quantity
            market_trade.buy_quantity -= volume

            # Update order quantity (adding because quantity is negative)
            order.quantity += volume

            # Stop if order is fully filled
            if order.quantity == 0:
                break

        return trades
