import pandas as pd
import numpy as np
from datamodel import OrderDepth, TradingState, Order, Trade, Listing, Observation
from typing import List, Dict, Tuple, Optional, DefaultDict
from collections import defaultdict
import heapq
import copy
import logging
import json
logger = logging.getLogger(__name__)

class PnLCalculator:
    """Handles PnL calculations and position tracking"""
    
    @staticmethod
    def update_pnl(pnl: Dict[str, float], cash_flow: Dict[str, float]) -> Dict[str, float]:
        """Update the PnL with a cash flow."""
        for symbol, cash in cash_flow.items():
            pnl[symbol] += cash
            pnl['total'] += cash
        return pnl
    
    @staticmethod
    def calculate_final_pnl(
        pnl: Dict[str, float], 
        current_positions: Dict[str, int], 
        prices_df: pd.DataFrame
    ) -> Tuple[Dict[str, float], Dict[str, int]]:
        """
        Calculate final PnL by unloading all current positions at the last available midprice.
        """
        
        # Make copies of the PnL and positions
        final_pnl = copy.deepcopy(pnl)
        final_positions = copy.deepcopy(current_positions)
        
        # Get the latest timestamp and midprices
        latest_timestamp = prices_df['timestamp'].max()
        midprices = {}
        latest_prices = prices_df[prices_df['timestamp'] == latest_timestamp]
        
        for _, row in latest_prices.iterrows():
            symbol = row['product']
            midprices[symbol] = row['mid_price']
        
        # Process liquidations and update final PnL and positions
        for symbol, position in current_positions.items():
            if position == 0 or symbol not in midprices:
                continue
                
            midprice = float(midprices[symbol])  # Convert to standard float
            liquidation_value = position * midprice
            
            if position > 0:
                logger.info(f"LIQUIDATION: Selling {position} units of {symbol} at {midprice}")
            else:
                logger.info(f"LIQUIDATION: Buying {abs(position)} units of {symbol} at {midprice}")
            
            final_pnl[symbol] += liquidation_value
            final_pnl['total'] += liquidation_value
            final_positions[symbol] = 0
        
        # Final logs
        logger.info(f"PnL After Liquidation: {final_pnl}")
        logger.info(f"Final Positions After Liquidation: {final_positions}")
        
        
        return final_pnl, final_positions