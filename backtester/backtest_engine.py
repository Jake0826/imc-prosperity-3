import pandas as pd
import numpy as np
from datamodel import OrderDepth, TradingState, Order, Trade, Listing, Observation
from typing import List, Dict, Tuple, Optional, DefaultDict
from collections import defaultdict
import heapq
import copy
import logging

from backtest_config import BacktestConfig
from order_matcher import OrderMatcher
from orderbook_utils import OrderBookUtils
from pnl_calculator import PnLCalculator


logger = logging.getLogger(__name__)

class BacktestEngine:
    """Main backtesting engine"""
    
    def __init__(self, config: BacktestConfig, trader_class):
        self.config = config
        self.trader_class = trader_class
        self.order_matcher = OrderMatcher(config)
        self.positions = copy.deepcopy(config.initial_positions)
        self.pnl = {symbol: 0.0 for symbol in config.tickers + ['total']}
        self.listings = {
            symbol: Listing(symbol=symbol, product=symbol, denomination="SEASHELLS") 
            for symbol in config.tickers
        }
        self.trader = trader_class()
        
    def initialize_data(self) -> Tuple[pd.DataFrame, pd.DataFrame]:
        """Load and preprocess price and trade data"""
        # Load data
        prices_df = pd.read_csv(self.config.file_paths['prices'], sep=";")
        trades_df = pd.read_csv(self.config.file_paths['trades'], sep=";")
        
        # Ensure mid_price is calculated
        if 'mid_price' not in prices_df.columns:
            # Calculate mid price where both bid and ask are available
            prices_df['mid_price'] = np.nan
            mask = (~np.isnan(prices_df['bid_price_1'])) & (~np.isnan(prices_df['ask_price_1']))
            prices_df.loc[mask, 'mid_price'] = (
                prices_df.loc[mask, 'bid_price_1'] + prices_df.loc[mask, 'ask_price_1']
            ) / 2
        
        return prices_df, trades_df
    
    def run(self) -> Tuple[Dict[str, float], Dict[str, int]]:
        """Execute the backtest"""
        prices_df, trades_df = self.initialize_data()
        
        # Initialize for tracking trades
        own_trades = {}
        market_trades = {}
        
        # Get unique timestamps to iterate through
        unique_timestamps = prices_df['timestamp'].unique()
        timestamps_to_process = range(min(unique_timestamps), max(unique_timestamps) + 1, 100)
        
        #logger.info(f"Starting backtest with {len(timestamps_to_process)} timestamps")
        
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
            
            # Process all orders in a single call - the updated OrderMatcher will handle both
            # order book matching and market trade matching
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
            market_trades = OrderBookUtils.filter_market_trades(raw_market_trades, own_trades)
            
            # Log results for this timestamp
            self._log_timestamp_results(timestamp, own_trades, market_trades)
        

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
        market_trades: Dict[str, List[Trade]]
    ) -> None:
        """Log the results of the simulation for the current timestamp."""
        logger.info(f"\nTimestamp: {timestamp}")
        logger.info(f"Current Positions: {self.positions}")
        
        # Log own trades in a readable format
        for symbol, trades in own_trades.items():
            if trades:
                for trade in trades:
                    direction = "BUY" if trade.buyer == self.config.submission_id else "SELL"
                    logger.info(f"  {direction} {trade.quantity} {symbol} @ {trade.price}")
        
        # Optionally log market trades if needed
        if logger.isEnabledFor(logging.DEBUG):
            for symbol, trades in market_trades.items():
                if trades:
                    logger.debug(f"Market trades for {symbol}: {len(trades)}")