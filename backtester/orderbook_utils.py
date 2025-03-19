import pandas as pd
import numpy as np
from datamodel import OrderDepth, TradingState, Order, Trade, Listing, Observation
from typing import List, Dict, Tuple, Optional, DefaultDict
from collections import defaultdict
import logging

logger = logging.getLogger(__name__)

class OrderBookUtils:
    """Utilities for working with order books"""
    
    @staticmethod
    def get_order_book(prices: pd.DataFrame, timestamp: int) -> Dict[str, OrderDepth]:
        """Extract order book from prices dataframe for a specific timestamp."""
        order_book = {}
        prices_t = prices[prices["timestamp"] == timestamp]

        for _, listing in prices_t.iterrows():
            try:
                buy_orders, sell_orders = {}, {}

                for i in range(1, 4):
                    if not np.isnan(listing[f"bid_price_{i}"]):
                        buy_orders[listing[f"bid_price_{i}"]] = listing[f"bid_volume_{i}"]
                    if not np.isnan(listing[f"ask_price_{i}"]):
                        # Use negative values for sell orders to match reference implementation
                        sell_orders[listing[f"ask_price_{i}"]] = -listing[f"ask_volume_{i}"]

                order_depth = OrderDepth()
                order_depth.buy_orders = buy_orders
                order_depth.sell_orders = sell_orders
                order_book[listing["product"]] = order_depth

            except TypeError as e:
                logger.error(f"Error creating order depth: {e}")
                
        return order_book
    
    @staticmethod
    def get_market_trades(
        trades: pd.DataFrame, 
        tickers: List[str], 
        timestamp: int,
        submission_id: str
    ) -> Dict[str, List[Trade]]:
        """Extract market trades from trades dataframe for a specific timestamp."""
        market_trades = {symbol: [] for symbol in tickers}
        trades_ti = trades[trades["timestamp"] == timestamp]

        for _, trade in trades_ti.iterrows():
            try:
                trade_obj = Trade(
                    symbol=str(trade["symbol"]),
                    price=float(trade["price"]),
                    quantity=int(trade["quantity"]),
                    buyer=str(trade["buyer"]),
                    seller=str(trade["seller"]),
                    timestamp=int(trade["timestamp"])
                )
                market_trades[trade["symbol"]].append(trade_obj)
            except TypeError as e:
                logger.error(f"Error creating trade object: {e}")
                
        return market_trades
    
    @staticmethod
    def convert_market_trades_to_order_depth(market_trades: Dict[str, List[Trade]]) -> Dict[str, OrderDepth]:
        """Convert market trades into an order book format."""
        order_depths = {}
        
        for symbol, trades in market_trades.items():
            order_depth = OrderDepth()
            order_depth.buy_orders = defaultdict(int)
            order_depth.sell_orders = defaultdict(int)
            
            for trade in trades:
                price, quantity = trade.price, trade.quantity
                
                # Add trades to the appropriate side of the book
                if quantity > 0:  # Sell trade
                    order_depth.buy_orders[price] += quantity
                else:  # Buy trade
                    # Use negative values for sell orders to match reference implementation
                    order_depth.sell_orders[price] -= quantity  # Subtract because quantity is negative
                                                               # Result is negative value in sell_orders

            order_depths[symbol] = order_depth
        
        return order_depths
    
    @staticmethod
    def filter_market_trades(
        raw_market_trades: Dict[str, List[Trade]], 
        own_trades: Dict[str, List[Trade]]
    ) -> Dict[str, List[Trade]]:
        """
        Filter out market trades that we participated in or reduce quantities for partial fills.
        """
        filtered_trades = defaultdict(list)
        
        for symbol, trades in raw_market_trades.items():
            # Create a mapping of price to our total traded quantity at that price
            own_trade_volumes = defaultdict(int)
            for trade in own_trades.get(symbol, []):
                own_trade_volumes[trade.price] += trade.quantity
            
            # Process each market trade
            for trade in trades:
                if trade.price not in own_trade_volumes:
                    # We didn't trade at this price, include the full trade
                    filtered_trades[symbol].append(trade)
                else:
                    # We traded at this price, check if we took the full volume
                    our_volume = own_trade_volumes[trade.price]
                    
                    if our_volume < trade.quantity:
                        # We only took part of this trade, include the remainder
                        remaining_qty = trade.quantity - our_volume
                        
                        # Create a new trade with adjusted quantity
                        adjusted_trade = Trade(
                            symbol=trade.symbol,
                            price=trade.price,
                            quantity=remaining_qty,
                            buyer=trade.buyer,
                            seller=trade.seller,
                            timestamp=trade.timestamp
                        )
                        filtered_trades[symbol].append(adjusted_trade)
                        
                        # Update our volume tracking
                        own_trade_volumes[trade.price] = 0
                    else:
                        # We took this whole trade and possibly more, so skip it
                        own_trade_volumes[trade.price] -= trade.quantity
        
        return filtered_trades