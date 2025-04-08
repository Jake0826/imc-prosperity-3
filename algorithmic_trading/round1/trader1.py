from datamodel import OrderDepth, UserId, TradingState, Order
from typing import List, Dict
import json


class Product:
    """Product definitions with their trading parameters"""
    RAINFOREST_RESIN = {
        'name': "RAINFOREST_RESIN",
        'pos_limit': 50,
        'fair_value': 10000,
        'base_edge': 2,           # Standard edge for normal position ranges
        'extreme_edge': 3,        # Edge required when moving toward position limit
        'zero_edge': 0,           # Edge required when moving toward zero position
        # Fraction of position limit that triggers edge changes (0.5 = half)
        'position_threshold': 0.5,
        'max_order_size': 15,     # Maximum size for individual orders
        # Fraction of position limit that triggers position reduction
        'position_reduction_threshold': 0.5
    }

    KELP = {
        'name': "KELP",
        'pos_limit': 50,
        'fair_value': None,       # Will be calculated dynamically
        'base_edge': 1,           # Standard edge for normal position ranges
        'extreme_edge': 4,        # Edge required when moving toward position limit
        'zero_edge': 0,           # Edge required when moving toward zero position
        # Fraction of position limit that triggers edge changes (0.5 = half)
        'position_threshold': 0.5,
        'max_order_size': 25,     # Maximum size for individual orders
        # Fraction of position limit that triggers position reduction
        'position_reduction_threshold': 0.5,
        'min_quantity_for_vwap': 10  # Minimum quantity to consider for VWAP calculation
    }

    # Add more products here as needed
    # Example:
    # AMBER = {
    #     'name': "AMBER",
    #     'pos_limit': 100,
    #     'fair_value': 5000,
    #     'base_edge': 1,
    #     'extreme_edge': 3,
    #     'zero_edge': 0,
    #     'position_threshold': 0.5,
    #     'max_order_size': 5,
    #     'position_reduction_threshold': 0.8
    # }


class Trader:
    """Main trading class that implements the trading strategy"""

    def __init__(self):
        """Initialize the trader with default settings"""
        self.products = [Product.RAINFOREST_RESIN,
                         Product.KELP]  # List of products to trade
        self.trader_data = {}  # Store trader state between iterations
        # Initialize historical midprices for KELP
        self.kelp_midprices = []

    def get_product_config(self, product_name: str) -> Dict:
        """Get the configuration for a specific product"""
        for product in self.products:
            if product['name'] == product_name:
                return product
        return None

    def market_take(self, state: TradingState, product_name: str, product_config: Dict) -> tuple:
        """
        Execute market taking strategy for a product

        Args:
            state: Current trading state
            product_name: Name of the product to trade
            product_config: Configuration for the product

        Returns:
            tuple: (orders, current_position)
        """
        order_depth = state.order_depths.get(product_name)
        if not order_depth:
            return [], 0

        # Get current position
        current_position = state.position.get(product_name, 0)
        if 'position' in self.trader_data and product_name in self.trader_data['position']:
            current_position = self.trader_data['position'][product_name]

        orders = []
        fair_value = product_config['fair_value']
        position_limit = product_config['pos_limit']
        position_reduction_threshold = product_config['position_reduction_threshold']

        # Buy when price < fair value
        if len(order_depth.sell_orders) > 0:
            for price, quantity in order_depth.sell_orders.items():
                price = int(price)
                quantity = int(quantity)

                # Check if this is a +EV trade (price < fair value)
                if price < fair_value:
                    # Calculate how much we can buy without exceeding position limit
                    max_buy = min(quantity, position_limit - current_position)

                    if max_buy > 0:
                        print(
                            f"BUY {max_buy}x {product_name} at {price} (Fair value: {fair_value})")
                        orders.append(Order(product_name, price, max_buy))
                        current_position += max_buy

        # Sell when price > fair value
        if len(order_depth.buy_orders) > 0:
            for price, quantity in order_depth.buy_orders.items():
                price = int(price)
                quantity = int(quantity)

                # Check if this is a +EV trade (price > fair value)
                if price > fair_value:
                    # Calculate how much we can sell without exceeding position limit
                    max_sell = min(quantity, position_limit + current_position)

                    if max_sell > 0:
                        print(
                            f"SELL {max_sell}x {product_name} at {price} (Fair value: {fair_value})")
                        orders.append(Order(product_name, price, -max_sell))
                        current_position -= max_sell

        # Consider zero-EV trades when near position limits to move toward neutral
        # If position is > threshold of limit
        if abs(current_position) > position_limit * position_reduction_threshold:
            # If we're long, look for opportunities to sell at fair value
            if current_position > 0 and len(order_depth.buy_orders) > 0:
                for price, quantity in order_depth.buy_orders.items():
                    price = int(price)
                    if price == fair_value:
                        max_sell = min(quantity, current_position)
                        if max_sell > 0:
                            print(
                                f"ZERO-EV SELL {max_sell}x {product_name} at {price} to reduce position")
                            orders.append(
                                Order(product_name, price, -max_sell))
                            current_position -= max_sell

            # If we're short, look for opportunities to buy at fair value
            elif current_position < 0 and len(order_depth.sell_orders) > 0:
                for price, quantity in order_depth.sell_orders.items():
                    price = int(price)
                    if price == fair_value:
                        max_buy = min(quantity, -current_position)
                        if max_buy > 0:
                            print(
                                f"ZERO-EV BUY {max_buy}x {product_name} at {price} to reduce position")
                            orders.append(Order(product_name, price, max_buy))
                            current_position += max_buy

        return orders, current_position

    def market_make(self, product_name: str, product_config: Dict, current_position: int) -> List[Order]:
        """
        Place market making orders for a product

        Args:
            product_name: Name of the product to trade
            product_config: Configuration for the product
            current_position: Current position in the product

        Returns:
            List[Order]: List of market making orders
        """
        orders = []
        fair_value = product_config['fair_value']
        base_edge = product_config['base_edge']
        extreme_edge = product_config['extreme_edge']
        zero_edge = product_config['zero_edge']
        position_limit = product_config['pos_limit']
        position_threshold = product_config['position_threshold']
        max_order_size = product_config['max_order_size']

        # Calculate position thresholds
        threshold_limit = position_limit * position_threshold

        # Calculate how much we can buy/sell based on current position
        max_buy_size = position_limit - current_position
        max_sell_size = position_limit + current_position

        # Place bid at fair value - edge
        if max_buy_size > 0:
            # Determine appropriate edge for buy orders
            if abs(current_position) <= threshold_limit:
                # Within threshold range: use standard edge
                bid_edge = base_edge
            else:
                # Beyond threshold
                if current_position > 0:
                    # Long position: buying would move closer to extreme
                    bid_edge = extreme_edge
                else:
                    # Short position: buying would move closer to zero
                    bid_edge = zero_edge

            bid_price = fair_value - bid_edge
            bid_size = min(max_buy_size, max_order_size)  # Limit order size
            print(
                f"PLACE BID {bid_size}x {product_name} at {bid_price} (edge: {bid_edge})")
            orders.append(Order(product_name, bid_price, bid_size))

        # Place ask at fair value + edge
        if max_sell_size > 0:
            # Determine appropriate edge for sell orders
            if abs(current_position) <= threshold_limit:
                # Within threshold range: use standard edge
                ask_edge = base_edge
            else:
                # Beyond threshold
                if current_position < 0:
                    # Short position: selling would move closer to extreme
                    ask_edge = extreme_edge
                else:
                    # Long position: selling would move closer to zero
                    ask_edge = zero_edge

            ask_price = fair_value + ask_edge
            ask_size = min(max_sell_size, max_order_size)  # Limit order size
            print(
                f"PLACE ASK {ask_size}x {product_name} at {ask_price} (edge: {ask_edge})")
            orders.append(Order(product_name, ask_price, -ask_size))

        return orders

    def calculate_kelp_fair_value(self, state: TradingState) -> int:
        """
        Calculate the fair value for KELP based on a 5-day Exponential Moving Average (EMA)
        of midprices, including the most recent price.

        Args:
            state: Current trading state

        Returns:
            int: Calculated fair value
        """
        product_name = "KELP"
        order_depth = state.order_depths.get(product_name)


        # Find best bid
        best_bid = None
        for price, quantity in order_depth.buy_orders.items():
            price = int(price)
            if best_bid is None or price > best_bid:
                best_bid = price

        # Find best ask
        best_ask = None
        for price, quantity in order_depth.sell_orders.items():
            price = int(price)
            if best_ask is None or price < best_ask:
                best_ask = price

        # Calculate current midprice if both bid and ask are available
        current_midprice = None
        if best_bid is not None and best_ask is not None:
            # Use normal midprice (average of best bid and ask)
            current_midprice = (best_bid + best_ask) / 2
            print(
                f"KELP Current Midprice: {current_midprice:.2f} (bid: {best_bid}, ask: {best_ask})")

            # VWAP calculation commented out for now
            # min_quantity = Product.KELP['min_quantity_for_vwap']
            #
            # # Find best bid with quantity > min_quantity
            # best_bid_vwap = None
            # best_bid_quantity = 0
            # for price, quantity in order_depth.buy_orders.items():
            #     price = int(price)
            #     quantity = int(quantity)
            #     if quantity >= min_quantity and (best_bid_vwap is None or price > best_bid_vwap):
            #         best_bid_vwap = price
            #         best_bid_quantity = quantity
            #
            # # Find best ask with quantity > min_quantity
            # best_ask_vwap = None
            # best_ask_quantity = 0
            # for price, quantity in order_depth.sell_orders.items():
            #     price = int(price)
            #     quantity = int(quantity)
            #     if quantity >= min_quantity and (best_ask_vwap is None or price < best_ask_vwap):
            #         best_ask_vwap = price
            #         best_ask_quantity = quantity
            #
            # # Calculate VWAP if both bid and ask meet the quantity threshold
            # if best_bid_vwap is not None and best_ask_vwap is not None:
            #     total_quantity = best_bid_quantity + best_ask_quantity
            #     vwap = (best_bid_vwap * best_bid_quantity + best_ask_vwap * best_ask_quantity) / total_quantity
            #     print(f"KELP VWAP: {vwap:.2f} (bid: {best_bid_vwap}, ask: {best_ask_vwap})")
            #     current_midprice = vwap



        # Add current midprice to history
        self.kelp_midprices.append(current_midprice)

        # Keep only the last 10 midprices (more than needed for 5-day EMA)
        if len(self.kelp_midprices) > 10:
            self.kelp_midprices = self.kelp_midprices[-10:]

        # Calculate 5-day EMA of midprices (including the most recent)
        # EMA = Price * K + EMA(y) * (1 - K)
        # where K = 2/(n+1) and n is the number of periods (5 days)
        n = 5  # 5-day EMA
        k = 2 / (n + 1)  # Smoothing factor

        # We need at least 5 midprices to calculate EMA
        if len(self.kelp_midprices) >= 5:
            # Calculate initial SMA for the first n periods
            sma = sum(self.kelp_midprices[:n]) / n

            # Calculate EMA starting from the SMA
            ema = sma
            for i in range(n, len(self.kelp_midprices)):
                ema = self.kelp_midprices[i] * k + ema * (1 - k)

            print(f"KELP Fair Value (5-day EMA including current): {ema:.2f}")
            fair_value = ema
        elif len(self.kelp_midprices) >= 2:
            # If we have 2-4 midprices, use simple average
            fair_value = sum(self.kelp_midprices) / len(self.kelp_midprices)
            print(
                f"KELP Fair Value (simple avg of {len(self.kelp_midprices)} midprices): {fair_value:.2f}")
        else:
            # If we only have one midprice, use it directly
            fair_value = self.kelp_midprices[-1]
            print(
                f"KELP Fair Value (using current midprice): {fair_value:.2f}")

        return int(fair_value)

    def run(self, state: TradingState):
        """
        Main trading function called by the exchange

        Args:
            state: Current trading state

        Returns:
            tuple: (orders, conversions, trader_data)
        """
        # Load trader data from previous iteration

        # Initialize result dictionary
        result = {}

        # Process each product
        for product_config in self.products:
            product_name = product_config['name']

            # For KELP, calculate fair value dynamically
            if product_name == 'KELP':
                # Create a copy of the product config to avoid modifying the original
                product_config = product_config.copy()
                # Calculate fair value based on current market conditions
                product_config['fair_value'] = self.calculate_kelp_fair_value(
                    state)
                print(
                    f"Using fair value for KELP: {product_config['fair_value']}")

            # Step 1: Market Taking
            market_take_orders, current_position = self.market_take(
                state, product_name, product_config)

            # Step 2: Market Making
            market_make_orders = self.market_make(
                product_name, product_config, current_position)

            # Combine all orders
            all_orders = market_take_orders + market_make_orders

            # Store in result
            result[product_name] = all_orders

            # self.trader_data['position'][product_name] = current_position

        conversions = 0
        trader_data = "NONE"

        return result, conversions, trader_data
