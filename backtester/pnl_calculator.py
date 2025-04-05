"""
PnL Calculator Module

This module handles profit and loss (PnL) calculations for the backtesting engine.
It tracks cash flows from trades and calculates final PnL by liquidating remaining
positions at the end of the simulation.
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
logger = logging.getLogger(__name__)


class PnLCalculator:
    """
    Handles PnL calculations and position tracking.

    This class provides methods for:
    - Updating PnL with cash flows from trades
    - Calculating final PnL by liquidating positions
    - Tracking position changes and their impact on PnL
    """

    @staticmethod
    def update_pnl(pnl: Dict[str, float], cash_flow: Dict[str, float]) -> Dict[str, float]:
        """
        Update the PnL with a cash flow from trades.

        Process:
        1. Add cash flow for each symbol to its PnL
        2. Update total PnL with the cash flow
        3. Return updated PnL dictionary

        Args:
            pnl (Dict[str, float]): Current PnL by symbol
            cash_flow (Dict[str, float]): Cash flow from trades by symbol

        Returns:
            Dict[str, float]: Updated PnL by symbol
        """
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

        Process:
        1. Get latest timestamp and midprices
        2. For each position:
           - Calculate liquidation value at midprice
           - Update PnL with liquidation value
           - Zero out the position
        3. Log liquidation details and final PnL

        Args:
            pnl (Dict[str, float]): Current PnL by symbol
            current_positions (Dict[str, int]): Current positions by symbol
            prices_df (pd.DataFrame): DataFrame containing price data

        Returns:
            Tuple[Dict[str, float], Dict[str, int]]: Final PnL and positions after liquidation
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
                logger.info(
                    f"LIQUIDATION: Selling {position} units of {symbol} at {midprice}")
            else:
                logger.info(
                    f"LIQUIDATION: Buying {abs(position)} units of {symbol} at {midprice}")

            final_pnl[symbol] += liquidation_value
            final_pnl['total'] += liquidation_value
            final_positions[symbol] = 0

        # Final logs
        logger.info(f"PnL After Liquidation: {final_pnl}")
        logger.info(f"Final Positions After Liquidation: {final_positions}")

        print(f"Final PnL: {final_pnl}")

        return final_pnl, final_positions
