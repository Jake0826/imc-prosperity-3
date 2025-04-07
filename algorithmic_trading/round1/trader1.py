from datamodel import OrderDepth, UserId, TradingState, Order
from typing import List, Dict
import json


class Product:
    """Product definitions with their trading parameters"""
    RAINFOREST_RESIN = {
        'name': "RAINFOREST_RESIN",
        'pos_limit': 50,
        'fair_value': 10000,
        'edge': 2
    }
    # Add more products here as needed
    # Example:
    # AMBER = {
    #     'name': "AMBER",
    #     'pos_limit': 100,
    #     'fair_value': 5000,
    #     'edge': 1
    # }


class Trader:
    """Main trading class that implements the trading strategy"""

    def __init__(self):
        """Initialize the trader with default settings"""
        self.products = [Product.RAINFOREST_RESIN]  # List of products to trade
        self.trader_data = {}  # Store trader state between iterations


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
        if abs(current_position) > position_limit * 0.8:  # If position is > 80% of limit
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
        edge = product_config['edge']
        position_limit = product_config['pos_limit']

        # Calculate how much we can buy/sell based on current position
        max_buy_size = position_limit - current_position
        max_sell_size = position_limit + current_position

        # Place bid at fair value - edge
        if max_buy_size > 0:
            bid_price = fair_value - edge
            bid_size = min(max_buy_size, 10)  # Limit order size to 10 units
            print(f"PLACE BID {bid_size}x {product_name} at {bid_price}")
            orders.append(Order(product_name, bid_price, bid_size))

        # Place ask at fair value + edge
        if max_sell_size > 0:
            ask_price = fair_value + edge
            ask_size = min(max_sell_size, 10)  # Limit order size to 10 units
            print(f"PLACE ASK {ask_size}x {product_name} at {ask_price}")
            orders.append(Order(product_name, ask_price, -ask_size))

        return orders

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
            if product_name == 'RAINFOREST_RESIN':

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

                #self.trader_data['position'][product_name] = current_position


        conversions = 0
        trader_data = "NONE"

        return result, conversions, trader_data
