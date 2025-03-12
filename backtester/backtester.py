import pandas as pd
import numpy as np
from datamodel import OrderDepth, TradingState, Order, Trade, Listing
from Trader import Trader
from typing import List, Dict
from collections import defaultdict
import heapq
import copy

ROUND = 0
POSITION_LIMITS = {'AMETHYSTS': 20, 'STARFRUIT': 20}

ROUND_TO_TICKERS = {0: ['STARFRUIT', 'AMETHYSTS']}
CURRENT_POSITIONS = {symbol: 0 for symbol in ROUND_TO_TICKERS[ROUND]}

PRICES_PATH = "/Users/jakesilver/Documents/imc-prosperity-3/imc-prosperity-2-resources/round0/prices_round_0_day_-2.csv"
TRADES_PATH = "/Users/jakesilver/Documents/imc-prosperity-3/imc-prosperity-2-resources/round0/trades_round_0_day_-2_nn.csv"
SUBMISSION = "SUBMISSION"

def prepare_order_book_heaps(order_book):
    """Prepare heaps from the order book for efficient matching."""
    book_heaps = {}
    
    for symbol, depth in order_book.items():
        # Build ask heap (for buy orders) - min heap by price
        ask_heap = []
        for price, volume in depth.sell_orders.items():
            heapq.heappush(ask_heap, (price, volume))  
        
        # Build bid heap (for sell orders) - max heap by price
        bid_heap = []
        for price, volume in depth.buy_orders.items():
            heapq.heappush(bid_heap, (-price, volume))
        
        book_heaps[symbol] = (ask_heap, bid_heap)
    
    return book_heaps

def get_order_book(prices: pd.DataFrame, timestamp: int) -> Dict[str, OrderDepth]:
    """Extract order book from prices dataframe for a specific timestamp."""
    order_book = {}
    prices_t = prices[prices["timestamp"] == timestamp]

    for _, listing in prices_t.iterrows():
        try:
            _buy_orders, _sell_orders = {}, {}

            for i in range(1, 4):
                if not np.isnan(listing[f"bid_price_{i}"]):
                    _buy_orders[listing[f"bid_price_{i}"]] = listing[f"bid_volume_{i}"]
                if not np.isnan(listing[f"ask_price_{i}"]):
                    _sell_orders[listing[f"ask_price_{i}"]] = listing[f"ask_volume_{i}"]

            order_depth = OrderDepth()
            order_depth.buy_orders = _buy_orders
            order_depth.sell_orders = _sell_orders
            order_book[listing["product"]] = order_depth

        except TypeError as e:
            print(f"Error creating order depth: {e}")
    return order_book


def get_market_trades(trades: pd.DataFrame, tickers: List[str], timestamp: int) -> Dict[str, List[Trade]]:
    """Extract market trades from trades dataframe for a specific timestamp."""
    market_trades = {symbol: [] for symbol in tickers}
    trades_ti = trades[trades["timestamp"] == timestamp]

    for _, trade in trades_ti.iterrows():
        try:
            trade_j = Trade(
                symbol=str(trade["symbol"]),
                price=float(trade["price"]),
                quantity=int(trade["quantity"]),
                buyer=str(trade["buyer"]),
                seller=str(trade["seller"]),
                timestamp=int(trade["timestamp"])
            )
            market_trades[trade["symbol"]].append(trade_j)
        except TypeError as e:
            print(f"Error creating trade object: {e}")
    return market_trades

def convert_market_trades_to_order_depth(market_trades):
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
                order_depth.sell_orders[price] += quantity

        order_depths[symbol] = order_depth
    
    return order_depths


def under_position_limit(orders, current_positions, position_limits):
    """
    Check if executing the orders would keep positions under the specified limits.
    
    Args:
        orders (dict): Dictionary mapping symbols to lists of orders
        current_positions (dict): Current positions by symbol
        position_limits (dict): Maximum allowed position for each symbol
    
    Returns:
        bool: True if all positions would remain under limits, False otherwise
    """
    # Calculate potential new positions after executing orders
    for symbol, symbol_orders in orders.items():
            
        position_change = sum(order.quantity for order in symbol_orders)
        new_position = current_positions[symbol] + position_change
        
        # Check if new position would exceed limits
        position_limit = position_limits.get(symbol, float('inf'))
        if abs(new_position) > position_limit:
            return False
    return True
  
def initialize_simulation(tickers):
    """Initialize the simulation environment."""
    pnl =  {symbol: 0.0 for symbol in tickers + ['total']}
    trader = Trader()
    current_positions = {symbol: 0 for symbol in tickers}
    listings = {symbol: Listing(symbol=symbol, product=symbol, denomination="SEASHELLS") for symbol in tickers}
    return pnl, trader, current_positions, listings, {}, {}


def log_simulation_results(timestamp, current_positions, own_trades, market_trades):
    """Log the results of the simulation for the current timestamp."""
    print(f"Timestamp: {timestamp}")
    print(f"Current Positions: {current_positions}")
    print(f"Own Trades: {own_trades}")
    print(f"Market Trades: {market_trades}")


def match_orders(orders, order_book, current_positions, position_limits, timestamp):
    """
    Match orders against the order book at best prices.
    
    Args:
        orders (dict): Dictionary mapping symbols to lists of Order objects
        order_book (dict): Dictionary mapping symbols to OrderDepth objects
        current_positions (dict): Current positions by symbol
        position_limits (dict): Maximum allowed position for each symbol
        timestamp (int): Current timestamp
        
    Returns:
        tuple: (executed_trades, unfilled_orders, cash_delta, updated_positions)
    """
    executed_trades = defaultdict(list)
    unfilled_orders = defaultdict(list)
    cash_delta = defaultdict(float)
    updated_positions = copy.deepcopy(current_positions)
    
    for symbol, symbol_orders in orders.items():
        if symbol not in order_book:
            unfilled_orders[symbol] = symbol_orders
            continue
        
        # Sort order book levels
        ask_levels = sorted([(price, qty) for price, qty in order_book[symbol].sell_orders.items()])
        bid_levels =sorted([(price, qty) for price, qty in order_book[symbol].buy_orders.items()], reverse=True)
        
        # Process each order for this symbol
        for order in symbol_orders:
            if order.quantity > 0:  # BUY order
                process_buy_order(
                    order, ask_levels, updated_positions, position_limits, 
                    cash_delta, executed_trades, unfilled_orders, symbol, timestamp
                )
            elif order.quantity < 0:  # SELL order
                process_sell_order(
                    order, bid_levels, updated_positions, position_limits, 
                    cash_delta, executed_trades, unfilled_orders, symbol, timestamp
                )
    
    return executed_trades, unfilled_orders, cash_delta, updated_positions



def process_buy_order(order, ask_levels, positions, position_limits, cash_delta, 
                     executed_trades, unfilled_orders, symbol, timestamp):
    """Process a buy order against sorted ask levels."""
    # Check position limit
    current_position = positions.get(symbol, 0)
    position_limit = position_limits.get(symbol, float('inf'))
    available_capacity = position_limit - current_position
    
    # Adjust quantity if needed
    buy_qty = min(order.quantity, available_capacity)
    
    if buy_qty <= 0:
        unfilled_orders[symbol].append(order)
        return
    
    # Try to fill the order
    remaining_qty = buy_qty
    filled = False
    
    for ask_price, ask_qty in ask_levels:
        if ask_price > order.price:
            break  # Ask price too high
        
        executable_qty = min(remaining_qty, ask_qty)
        if executable_qty > 0:
            # Create and record the trade
            trade = create_trade(symbol, ask_price, executable_qty, True, timestamp)
            executed_trades[symbol].append(trade)
            
            # Update position and cash
            positions[symbol] = current_position + executable_qty
            cash_delta[symbol] -= ask_price * executable_qty
            
            current_position += executable_qty
            remaining_qty -= executable_qty
            filled = True
            
            if remaining_qty == 0:
                break
    
    # Handle unfilled quantity
    handle_unfilled_quantity(order, remaining_qty, filled, unfilled_orders, symbol)


def process_sell_order(order, bid_levels, positions, position_limits, cash_delta, 
                       executed_trades, unfilled_orders, symbol, timestamp):
    """Process a sell order against sorted bid levels."""
    # Check position limit
    current_position = positions.get(symbol, 0)
    position_limit = position_limits.get(symbol, float('inf'))
    available_capacity = position_limit + current_position
    
    # Adjust quantity if needed
    sell_qty = min(abs(order.quantity), available_capacity)
    
    if sell_qty <= 0:
        unfilled_orders[symbol].append(order)
        return
    
    # Try to fill the order
    remaining_qty = sell_qty
    filled = False
    
    for bid_price, bid_qty in bid_levels:
        if bid_price < order.price:
            break  # Bid price too low
        
        executable_qty = min(remaining_qty, bid_qty)
        if executable_qty > 0:
            # Create and record the trade
            trade = create_trade(symbol, bid_price, executable_qty, False, timestamp)
            executed_trades[symbol].append(trade)
            
            # Update position and cash
            positions[symbol] = current_position - executable_qty
            cash_delta[symbol] += bid_price * executable_qty
            
            current_position -= executable_qty
            remaining_qty -= executable_qty
            filled = True
            
            if remaining_qty == 0:
                break
    
    # Handle unfilled quantity
    handle_unfilled_quantity(order, remaining_qty, filled, unfilled_orders, symbol, is_buy=False)


def create_trade(symbol, price, quantity, is_buy, timestamp):
    """Create a new Trade object."""
    return Trade(
        symbol=symbol,
        price=price,
        quantity=quantity,
        buyer=SUBMISSION if is_buy else "",
        seller="" if is_buy else SUBMISSION,
        timestamp=timestamp
    )


def handle_unfilled_quantity(order, remaining_qty, filled, unfilled_orders, symbol, is_buy=True):
    """Handle any unfilled quantity from an order."""
    if remaining_qty > 0:
        if filled:
            # Create a new order with remaining quantity
            quantity = remaining_qty if is_buy else -remaining_qty
            unfilled_orders[symbol].append(Order(symbol, order.price, quantity))
        else:
            # Order not filled at all
            unfilled_orders[symbol].append(order)


def process_buy_order(order, ask_levels, positions, position_limits, cash_delta, 
                     executed_trades, unfilled_orders, symbol, timestamp):
    """Process a buy order against sorted ask levels."""
    # Check position limit
    current_position = positions.get(symbol, 0)
    position_limit = position_limits.get(symbol, float('inf'))
    available_capacity = position_limit - current_position
    
    # Adjust quantity if needed
    buy_qty = min(order.quantity, available_capacity)
    
    if buy_qty <= 0:
        unfilled_orders[symbol].append(order)
        return
    
    # Try to fill the order
    remaining_qty = buy_qty
    filled = False
    
    for ask_price, ask_qty in ask_levels:
        if ask_price > order.price:
            break  # Ask price too high
        
        executable_qty = min(remaining_qty, ask_qty)
        if executable_qty > 0:
            # Create and record the trade
            trade = create_trade(symbol, ask_price, executable_qty, True, timestamp)
            executed_trades[symbol].append(trade)
            
            # Update position and cash
            positions[symbol] = current_position + executable_qty
            cash_delta[symbol] -= ask_price * executable_qty
            
            current_position += executable_qty
            remaining_qty -= executable_qty
            filled = True
            
            if remaining_qty == 0:
                break
    
    # Handle unfilled quantity
    handle_unfilled_quantity(order, remaining_qty, filled, unfilled_orders, symbol)


def process_sell_order(order, bid_levels, positions, position_limits, cash_delta, 
                       executed_trades, unfilled_orders, symbol, timestamp):
    """Process a sell order against sorted bid levels."""
    # Check position limit
    current_position = positions.get(symbol, 0)
    position_limit = position_limits.get(symbol, float('inf'))
    available_capacity = position_limit + current_position
    
    # Adjust quantity if needed
    sell_qty = min(abs(order.quantity), available_capacity)
    
    if sell_qty <= 0:
        unfilled_orders[symbol].append(order)
        return
    
    # Try to fill the order
    remaining_qty = sell_qty
    filled = False
    
    for bid_price, bid_qty in bid_levels:
        if bid_price < order.price:
            break  # Bid price too low
        
        executable_qty = min(remaining_qty, bid_qty)
        if executable_qty > 0:
            # Create and record the trade
            trade = create_trade(symbol, bid_price, executable_qty, False, timestamp)
            executed_trades[symbol].append(trade)
            
            # Update position and cash
            positions[symbol] = current_position - executable_qty
            cash_delta[symbol] += bid_price * executable_qty
            
            current_position -= executable_qty
            remaining_qty -= executable_qty
            filled = True
            
            if remaining_qty == 0:
                break
    
    # Handle unfilled quantity
    handle_unfilled_quantity(order, remaining_qty, filled, unfilled_orders, symbol, is_buy=False)


def create_trade(symbol, price, quantity, is_buy, timestamp):
    """Create a new Trade object."""
    return Trade(
        symbol=symbol,
        price=price,
        quantity=quantity,
        buyer="YOU" if is_buy else "",
        seller="" if is_buy else "YOU",
        timestamp=timestamp
    )


def handle_unfilled_quantity(order, remaining_qty, filled, unfilled_orders, symbol, is_buy=True):
    """Handle any unfilled quantity from an order."""
    if remaining_qty > 0:
        if filled:
            # Create a new order with remaining quantity
            quantity = remaining_qty if is_buy else -remaining_qty
            unfilled_orders[symbol].append(Order(symbol, order.price, quantity))
        else:
            # Order not filled at all
            unfilled_orders[symbol].append(order)

def filter_market_trades(raw_market_trades, own_trades):
    """
    Filter out market trades that we participated in or reduce quantities for partial fills.
    
    Args:
        raw_market_trades (dict): Dictionary of raw market trades by symbol
        own_trades (dict): Dictionary of our own trades by symbol
        
    Returns:
        dict: Market trades adjusted for our participation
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

def update_pnl(pnl, cash_flow):
    """Update the PnL with a cash flow."""
    for symbol, cash in cash_flow.items():
        pnl[symbol] += cash
        pnl['total'] += cash
    return pnl

def calculate_final_pnl(pnl, current_positions, prices_df):
    """
    Calculate final PnL by unloading all current positions at the last available midprice.
    
    Args:
        pnl (dict): Current PnL by symbol
        current_positions (dict): Current positions by symbol
        prices_df (DataFrame): DataFrame containing price data with mid_price column
        
    Returns:
        tuple: (updated_pnl, updated_positions) after position liquidation
    """
    # Make a copy of the PnL and positions to avoid modifying the originals
    final_pnl = copy.deepcopy(pnl)
    final_positions = copy.deepcopy(current_positions)
    
    # Get the latest timestamp
    latest_timestamp = prices_df['timestamp'].max()
    
    # Get midprices for each symbol at the last timestamp
    midprices = {}
    latest_prices = prices_df[prices_df['timestamp'] == latest_timestamp]
    
    for _, row in latest_prices.iterrows():
        symbol = row['product']
        midprices[symbol] = row['mid_price']
    
    print("Liquidating final positions:")
    # Unload positions at midprice
    for symbol, position in current_positions.items():
        if position == 0 or symbol not in midprices:
            continue
            
        midprice = midprices[symbol]
        liquidation_value = position * midprice
        
        # For a long position, we sell (add to pnl)
        # For a short position, we buy (subtract from pnl)
        if position > 0:
            print(f"  Selling {position} units of {symbol} at {midprice}")
        else:
            print(f"  Buying {abs(position)} units of {symbol} at {midprice}")

        final_pnl[symbol] += liquidation_value
        final_pnl['total'] += liquidation_value
        
        # Set position to zero after liquidation
        final_positions[symbol] = 0

    return final_pnl, final_positions

def run():
    """Main simulation function to run the trading strategy across timestamps."""
    tickers = ROUND_TO_TICKERS[ROUND]
    pnl, trader, current_positions, listings, own_trades, market_trades = initialize_simulation(tickers)
    
    prices = pd.read_csv(PRICES_PATH, sep=";")
    trades = pd.read_csv(TRADES_PATH, sep=";")
    
    unique_timestamps = prices['timestamp'].unique()
    for timestamp in range(min(unique_timestamps), max(unique_timestamps) + 1, 100):
        # Get market data for this timestamp
        order_book = get_order_book(prices, timestamp)
        raw_market_trades = get_market_trades(trades, tickers, timestamp)
        
        # Create trading state
        state = TradingState(
            traderData="",
            order_depths=order_book,
            own_trades=own_trades,
            market_trades=market_trades,
            listings=listings,
            observations=[],
            timestamp=timestamp,
            position=current_positions
        )
        
        orders, conversions, traderData = trader.run(state)
        
        # First process orders against the order book (active/limit orders)
        filled_active_orders, unfilled_active_orders, cash_flow_active, current_positions = match_orders(
            orders, order_book, current_positions, POSITION_LIMITS, timestamp
        )
        pnl = update_pnl(pnl, cash_flow_active)

        
        # Then process any unfilled orders against market trades (passive/market orders)
        if any(unfilled_active_orders.values()):
            filled_passive_orders, _, cash_flow_passive, current_positions = match_orders(
                unfilled_active_orders, 
                convert_market_trades_to_order_depth(raw_market_trades),
                current_positions, 
                POSITION_LIMITS, 
                timestamp
            )

            pnl = update_pnl(pnl, cash_flow_passive)

        else:
            filled_passive_orders = defaultdict(list)
        
        # Combine all filled orders for this timestamp
        own_trades = {
            symbol: filled_active_orders.get(symbol, []) + filled_passive_orders.get(symbol, [])
            for symbol in tickers
        }
        
        # Filter out raw market trades that we participated in
        market_trades = filter_market_trades(raw_market_trades, own_trades)
        
        # Log results
        log_simulation_results(
            timestamp, current_positions, own_trades, market_trades
        )
    
    # After the simulation loop
    print("=== Before position liquidation ===")
    print(f"Final PnL: {pnl}")
    print(f"Final Positions: {current_positions}")

    # Liquidate positions and recalculate PnL
    final_pnl, final_positions = calculate_final_pnl(pnl, current_positions, prices)

    print("\n=== After position liquidation ===")
    print(f"Final PnL: {final_pnl}")
    print(f"Final Positions: {final_positions}")

run()