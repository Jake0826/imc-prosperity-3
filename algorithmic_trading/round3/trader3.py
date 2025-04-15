import json
from typing import Dict, List, Any, Optional, Tuple

# Removed TypeAlias for broader compatibility if needed
# from typing import TypeAlias
from abc import abstractmethod
from collections import deque
import math

# Removed jsonpickle as we are using json
# import numpy as np # Not used currently

# Assuming datamodel classes are imported or defined globally
from datamodel import (
    Listing,
    Observation,
    Order,
    OrderDepth,
    ProsperityEncoder,
    Symbol,
    Trade,
    TradingState,
    Time,
    Product,
    Position,
    UserId,
    ObservationValue,
)

# JSON = TypeAlias = dict[str, "JSON"] | list["JSON"] | str | int | float | bool | None
JSON = Any  # Use Any for broader compatibility


class Logger:
    # (Logger class remains the same)
    def __init__(self) -> None:
        self.logs = ""
        self.max_log_length = 3750

    def print(self, *objects: Any, sep: str = " ", end: str = "\n") -> None:
        self.logs += sep.join(map(str, objects)) + end

    def flush(
        self,
        state: TradingState,
        orders: dict[Symbol, list[Order]],
        conversions: int,
        trader_data: str,
    ) -> None:
        try:
            compressed_state_no_trader_data = self.compress_state(state, "")
            base_length = len(
                self.to_json(
                    [
                        compressed_state_no_trader_data,
                        self.compress_orders(orders),
                        conversions,
                        "",
                        "",
                    ]
                )
            )
            max_item_length = max(0, (self.max_log_length - base_length) // 3)
            log_output_list = [
                self.compress_state(
                    state, self.truncate(state.traderData, max_item_length)
                ),
                self.compress_orders(orders),
                conversions,
                self.truncate(trader_data, max_item_length),
                self.truncate(self.logs, max_item_length),
            ]
            import sys

            print(
                self.to_json(log_output_list), file=sys.stdout
            )  # Ensure output to stdout
        except Exception as e:
            print(f"ERROR in logger.flush: {e}")
            print(
                f"Fallback Log: State TS={getattr(state, 'timestamp', 'N/A')}, Orders Keys={list(orders.keys()) if orders else 'N/A'}, Conversions={conversions}, TraderData Len={len(trader_data)}, Logs Len={len(self.logs)}"
            )
        self.logs = ""

    def compress_state(self, state: TradingState, trader_data: str) -> list[Any]:
        ts = getattr(state, "timestamp", None)
        listings = getattr(state, "listings", {})
        order_depths = getattr(state, "order_depths", {})
        own_trades = getattr(state, "own_trades", {})
        market_trades = getattr(state, "market_trades", {})
        position = getattr(state, "position", {})
        observations = getattr(state, "observations", None)
        obs_data = (
            self.compress_observations(
                observations) if observations else [{}, {}]
        )
        return [
            ts,
            trader_data,
            self.compress_listings(listings),
            self.compress_order_depths(order_depths),
            self.compress_trades(own_trades),
            self.compress_trades(market_trades),
            position,
            obs_data,
        ]

    def compress_listings(self, listings: dict[Symbol, Listing]) -> list[list[Any]]:
        compressed = []
        if listings:
            for listing in listings.values():
                symbol = getattr(listing, "symbol", None)
                product = getattr(listing, "product", None)
                denomination = getattr(listing, "denomination", None)
                compressed.append([symbol, product, denomination])
        return compressed

    def compress_order_depths(
        self, order_depths: dict[Symbol, OrderDepth]
    ) -> dict[Symbol, list[Any]]:
        compressed = {}
        if order_depths:
            for symbol, order_depth in order_depths.items():
                buy_orders = getattr(order_depth, "buy_orders", {})
                sell_orders = getattr(order_depth, "sell_orders", {})
                compressed[symbol] = [buy_orders, sell_orders]
        return compressed

    def compress_trades(self, trades: dict[Symbol, list[Trade]]) -> list[list[Any]]:
        compressed = []
        if trades:
            for arr in trades.values():
                for trade in arr:
                    symbol = getattr(trade, "symbol", None)
                    price = getattr(trade, "price", None)
                    quantity = getattr(trade, "quantity", None)
                    buyer = getattr(trade, "buyer", None)
                    seller = getattr(trade, "seller", None)
                    timestamp = getattr(trade, "timestamp", None)
                    compressed.append(
                        [symbol, price, quantity, buyer, seller, timestamp]
                    )
        return compressed

    def compress_observations(self, observations: Observation) -> list[Any]:
        plain_obs = getattr(observations, "plainValueObservations", {})
        conv_obs_compressed = {}
        conversion_observations = getattr(
            observations, "conversionObservations", {})
        if conversion_observations:
            for product, observation in conversion_observations.items():
                if observation:
                    conv_obs_compressed[product] = [
                        getattr(observation, "bidPrice", None),
                        getattr(observation, "askPrice", None),
                        getattr(observation, "transportFees", None),
                        getattr(observation, "exportTariff", None),
                        getattr(observation, "importTariff", None),
                    ]
                else:
                    conv_obs_compressed[product] = [None] * 5
        return [plain_obs, conv_obs_compressed]

    def compress_orders(self, orders: dict[Symbol, list[Order]]) -> list[list[Any]]:
        compressed = []
        if orders:
            for arr in orders.values():
                for order in arr:
                    symbol = getattr(order, "symbol", None)
                    price = getattr(order, "price", None)
                    quantity = getattr(order, "quantity", None)
                    compressed.append([symbol, price, quantity])
        return compressed

    def to_json(self, value: Any) -> str:
        global logger
        try:
            return json.dumps(
                value, cls=ProsperityEncoder, separators=(",", ":"), default=str
            )
        except Exception as e:
            print(f"WARN: Error in to_json: {e}")
            return "{}"

    def truncate(self, value: str, max_length: int) -> str:
        if not isinstance(value, str):
            try:
                value = str(value)
            except Exception:
                return ""
        if len(value) <= max_length:
            return value
        if max_length < 3:
            return value[:max_length]
        return value[: max_length - 3] + "..."


logger = Logger()
try:
    from datamodel import ProsperityEncoder
except ImportError:

    class ProsperityEncoder(json.JSONEncoder):
        def default(self, o):
            if isinstance(o, deque):
                return list(o)
            if hasattr(o, "__dict__"):
                return o.__dict__
            try:
                return json.JSONEncoder.default(self, o)
            except TypeError:
                return str(o)


# --- Product Configurations ---
class ProductData:
    """Namespace for product configurations"""

    RAINFOREST_RESIN = {
        "name": "RAINFOREST_RESIN",
        "type": "standard",
        "pos_limit": 50,
        "fair_value": 10000,
        "base_edge": 2,
        "extreme_edge": 4,
        "zero_edge": 0,
        "position_threshold": 0.5,
        "max_order_size": 15,
        "position_reduction_threshold": 0.5,
    }
    KELP = {
        "name": "KELP",
        "type": "standard",
        "pos_limit": 50,
        "fair_value": None,
        "sma_window": 15,
        "fv_method": "sma",
        "base_edge": 1,
        "extreme_edge": 3,
        "zero_edge": 0,
        "position_threshold": 0.5,
        "max_order_size": 20,
        "position_reduction_threshold": 0.6,
    }
    SQUID_INK = {
        "name": "SQUID_INK",
        "type": "standard",
        "pos_limit": 50,
        "fair_value": None,
        "wma_weights": [0.03, 0.1, 0.87],
        "fv_method": "wma",
        "base_edge": 1,
        "extreme_edge": 4,
        "zero_edge": 0,
        "position_threshold": 0.5,
        "max_order_size": 15,
        "position_reduction_threshold": 0.5,
    }

    # MODIFIED: Added fv_method and reversion_strength for CROISSANTS and JAMS
    CROISSANTS = {
        "name": "CROISSANTS",
        "type": "basket_good",
        "pos_limit": 250,
        "fair_value": None,
        "sma_window": 20,
        "fv_method": "mean_reversion",
        "reversion_strength": 0.4,
        "base_edge": 1,
        "extreme_edge": 2,
        "zero_edge": 0,
        "position_threshold": 0.7,
        "max_order_size": 30,
        "position_reduction_threshold": 0.8,
    }
    JAMS = {
        "name": "JAMS",
        "type": "basket_good",
        "pos_limit": 350,
        "fair_value": None,
        "sma_window": 25,
        "fv_method": "mean_reversion",
        "reversion_strength": 0.35,
        "base_edge": 1,
        "extreme_edge": 2,
        "zero_edge": 0,
        "position_threshold": 0.7,
        "max_order_size": 40,
        "position_reduction_threshold": 0.8,
    }
    DJEMBES = {
        "name": "DJEMBES",
        "type": "basket_good",
        "pos_limit": 60,
        "fair_value": None,
        "sma_window": 10,
        "fv_method": "sma",
        "base_edge": 1,
        "extreme_edge": 3,
        "zero_edge": 0,
        "position_threshold": 0.5,
        "max_order_size": 10,
        "position_reduction_threshold": 0.6,
    }
    PICNIC_BASKET1 = {
        "name": "PICNIC_BASKET1",
        "type": "basket",
        "pos_limit": 60,
        "components": {"CROISSANTS": 6, "JAMS": 3, "DJEMBES": 1},
        "arb_threshold": 40,
    }
    # TODO i feel like the arb threshold should be lower for this basket since less components but 40
    # seems to work well
    PICNIC_BASKET2 = {
        "name": "PICNIC_BASKET2",
        "type": "basket",
        "pos_limit": 100,
        "components": {"CROISSANTS": 4, "JAMS": 2},
        "arb_threshold": 40,
    }

    VOLCANIC_ROCK_VOUCHER_9500 = {
        "name": "VOLCANIC_ROCK_VOUCHER_9500",
        "type": "option",
        "pos_limit": 200,
        "expiry": 5/252,  # 5 days in trading days, 252 trading days in a year
    }
    VOLCANIC_ROCK_VOUCHER_9750 = {
        "name": "VOLCANIC_ROCK_VOUCHER_9750",
        "type": "option",
        "pos_limit": 200,
        "expiry": 5/252,
    }
    VOLCANIC_ROCK_VOUCHER_10000 = {
        "name": "VOLCANIC_ROCK_VOUCHER_10000",
        "type": "option",
        "pos_limit": 200,
        "expiry": 5/252,
    }
    VOLCANIC_ROCK_VOUCHER_10250 = {
        "name": "VOLCANIC_ROCK_VOUCHER_10250",
        "type": "option",
        "pos_limit": 200,
        "expiry": 5/252,
    }
    VOLCANIC_ROCK_VOUCHER_10500 = {
        "name": "VOLCANIC_ROCK_VOUCHER_10500",
        "type": "option",
        "pos_limit": 200,
        "expiry": 5/252,
    }
    VOLCANIC_ROCK = {
        "name": "VOLCANIC_ROCK",
        "type": "VOLCANIC_ROCK",
        "pos_limit": 400,
    }

# --- Trader Class ---


class Trader:
    """Main trading class implementing strategies based on product config"""

    def __init__(self):
        """Initialize the trader"""
        self.products = [
            ProductData.RAINFOREST_RESIN,
            ProductData.KELP,
            ProductData.SQUID_INK,
            ProductData.PICNIC_BASKET1,
            ProductData.PICNIC_BASKET2,
            ProductData.CROISSANTS,
            ProductData.JAMS,
            ProductData.DJEMBES
        ]
        self.trader_data = {"sma_history": {},
                            "wma_history": {}, "squid_ink_history": []}
        self.resin_window = deque(maxlen=10)

        for product_config in self.products:
            name = product_config["name"]
            # Initialize SMA history for SMA and Mean Reversion methods
            if product_config.get("sma_window"):
                self.trader_data["sma_history"][name] = list()
            # Initialize WMA history
            elif product_config.get("wma_weights"):
                self.trader_data["wma_history"][name] = list()
        logger.print("Trader Initialized. Trading:", [
                     p["name"] for p in self.products])
        logger.print("Initial Trader Data:", self.trader_data)

    # --- Helper Methods for Pricing ---
    # TODO is this better then using highest volume bid / ask?
    def _get_best_bid_ask_mid(
        self, state: TradingState, product_name: str
    ) -> Tuple[Optional[int], Optional[int], Optional[float]]:
        # (Helper method unchanged)
        order_depth = state.order_depths.get(product_name)
        if not order_depth:
            return None, None, None
        best_bid = (
            max(order_depth.buy_orders.keys()) if order_depth.buy_orders else None
        )
        best_ask = (
            min(order_depth.sell_orders.keys()
                ) if order_depth.sell_orders else None
        )
        mid_price = None
        if best_bid is not None and best_ask is not None and best_ask > best_bid:
            mid_price = (best_ask + best_bid) / 2.0
        return best_bid, best_ask, mid_price

    # --- Fair Value Calculation Methods ---
    def calculate_sma_fair_value(
        self, state: TradingState, product_name: str, window_size: int
    ) -> int | None:
        # (SMA calculation logic unchanged - relaxed requirement)
        _, _, current_mid_price = self._get_best_bid_ask_mid(
            state, product_name)
        history = self.trader_data["sma_history"].get(product_name, [])
        if current_mid_price is None:
            if history:
                sma = sum(history) / len(history)
                return int(round(sma))
            else:
                return None
        history.append(current_mid_price)
        while len(history) > window_size:
            history.pop(0)
        self.trader_data["sma_history"][product_name] = history
        if history:
            sma = sum(history) / len(history)
            return int(round(sma))
        else:
            return None

    def calculate_wma_fair_value(
        self, state: TradingState, product_name: str, weights: List[float]
    ) -> int | None:
        # (WMA calculation logic unchanged)
        _, _, current_mid_price = self._get_best_bid_ask_mid(
            state, product_name)
        if current_mid_price is None:
            return None
        history = self.trader_data["wma_history"].get(product_name, [])
        history.append(current_mid_price)
        while len(history) > len(weights):
            history.pop(0)
        self.trader_data["wma_history"][product_name] = history
        n_hist = len(history)
        fair_value = None
        try:
            if n_hist == 3:
                fair_value = (
                    weights[0] * history[0]
                    + weights[1] * history[1]
                    + weights[2] * history[2]
                )
            elif n_hist == 2:
                weight_sum = weights[1] + weights[2]
                fair_value = (
                    (weights[1] * history[0] + weights[2]
                     * history[1]) / weight_sum
                    if weight_sum > 1e-9
                    else history[-1]
                )
            elif n_hist == 1:
                fair_value = history[0]
        except IndexError as e:
            logger.print(f"ERROR ({product_name}) WMA index error: {e}")
            return None
        return int(round(fair_value)) if fair_value is not None else None

    # NEW: Mean Reversion Fair Value Calculation
    def calculate_mean_reversion_fair_value(
        self,
        state: TradingState,
        product_name: str,
        window_size: int,
        reversion_strength: float,
    ) -> int | None:
        """Calculates fair value based on mean reversion logic."""
        _, _, current_mid_price = self._get_best_bid_ask_mid(
            state, product_name)
        history = self.trader_data["sma_history"].get(
            product_name, []
        )  # Uses SMA history

        if current_mid_price is None:
            # If no current price, cannot calculate reversion signal
            # Optionally, could return last SMA if history exists? Returning None is safer.
            return None

        # Update history (same as SMA calc)
        history.append(current_mid_price)
        while len(history) > window_size:
            history.pop(0)
        self.trader_data["sma_history"][product_name] = history

        # Require minimum data points for stable mean
        # Use a slightly stricter minimum
        min_points = max(5, window_size // 2)
        if len(history) < min_points:
            # logger.print(f"WARN ({product_name}): Not enough history ({len(history)}/{min_points}) for Mean Reversion.")
            return None  # Wait for more data

        sma = sum(history) / len(history)
        deviation = current_mid_price - sma

        # Calculate fair value: predict price will move back towards SMA
        # If current > sma, deviation > 0, fair_value < current (expect price to drop)
        # If current < sma, deviation < 0, fair_value > current (expect price to rise)
        fair_value = current_mid_price - (deviation * reversion_strength)
        # logger.print(f"MR Calc ({product_name}): Mid={current_mid_price:.1f}, SMA={sma:.1f}, Dev={deviation:.1f}, FV={fair_value:.1f}")

        return int(round(fair_value))

    def old_market_make(
        self,
        state: TradingState,
        product_name: str,
        product_config: Dict,
        current_position: int,
    ) -> tuple[List[Order], int]:
        """Special market making strategy for Rainforest Resin with fixed fair value."""
        orders = []
        order_depth = state.order_depths.get(product_name)
        if not order_depth:
            return orders, current_position

        fair_value = product_config["fair_value"]
        position_limit = product_config["pos_limit"]

        # Initialize window if not exists
        window = None
        if product_name == ProductData.RAINFOREST_RESIN["name"]:
            if not hasattr(self, 'resin_window'):
                window = deque(maxlen=10)
            else:
                window = self.resin_window
        elif product_name == ProductData.KELP["name"]:
            if not hasattr(self, 'kelp_window'):
                window = deque(maxlen=10)
            else:
                window = self.kelp_window
        else:
            return orders, current_position

        # Update position tracking window
        window.append(abs(current_position)
                      >= position_limit * 0.95)

        # Determine liquidation flags
        soft_liquidate = False
        hard_liquidate = False
        if len(window) == 10:  # Full window
            limit_hits = sum(window)
            # Soft liquidate if limit hit often recently AND currently at limit
            soft_liquidate = limit_hits >= 5 and window[-1]
            # Hard liquidate if limit hit consistently
            hard_liquidate = limit_hits == 10

        # Calculate remaining capacity
        to_buy_capacity = position_limit - current_position
        to_sell_capacity = position_limit + current_position

        # Base prices
        max_buy_price = fair_value - 1
        min_sell_price = fair_value + 1

        # Adjust for large positions
        if current_position > position_limit * 0.5:
            max_buy_price = fair_value - 2
            min_sell_price = fair_value
        elif current_position < -position_limit * 0.5:
            max_buy_price = fair_value
            min_sell_price = fair_value + 2

        # Sort orders
        buy_orders = sorted(order_depth.buy_orders.items(), reverse=True)
        sell_orders = sorted(order_depth.sell_orders.items())

        # Take favorable orders
        for price, volume in sell_orders:
            if to_buy_capacity > 0 and price <= max_buy_price:
                quantity = min(to_buy_capacity, abs(volume))
                orders.append(Order(product_name, price, quantity))
                to_buy_capacity -= quantity
                current_position += quantity
            else:
                break

        for price, volume in buy_orders:
            if to_sell_capacity > 0 and price >= min_sell_price:
                quantity = min(to_sell_capacity, abs(volume))
                orders.append(Order(product_name, price, -quantity))
                to_sell_capacity -= quantity
                current_position -= quantity
            else:
                break

        # Liquidation orders - more aggressive when at limits
        if hard_liquidate:
            if to_buy_capacity > 0:
                quantity = to_buy_capacity
                orders.append(Order(product_name, fair_value, quantity))
                current_position += quantity
            if to_sell_capacity > 0:
                quantity = to_sell_capacity
                orders.append(Order(product_name, fair_value, -quantity))
                current_position -= quantity
        elif soft_liquidate:
            if to_buy_capacity > 0:
                quantity = to_buy_capacity
                orders.append(Order(product_name, fair_value - 1, quantity))
                current_position += quantity
            if to_sell_capacity > 0:
                quantity = to_sell_capacity
                orders.append(Order(product_name, fair_value + 1, -quantity))
                current_position -= quantity

        # Passive market making - only if not liquidating
        if not (hard_liquidate or soft_liquidate):
            if to_buy_capacity > 0:
                target_buy_price = max_buy_price
                if buy_orders:
                    popular_buy_price = max(
                        buy_orders, key=lambda tup: tup[1])[0]
                    target_buy_price = min(
                        max_buy_price, popular_buy_price + 1)
                target_buy_price = min(target_buy_price, min_sell_price - 1)
                if target_buy_price < min_sell_price:
                    orders.append(
                        Order(product_name, target_buy_price, to_buy_capacity))
                    current_position += to_buy_capacity

            if to_sell_capacity > 0:
                target_sell_price = min_sell_price
                if sell_orders:
                    popular_sell_price = min(
                        sell_orders, key=lambda tup: tup[1])[0]
                    target_sell_price = max(
                        min_sell_price, popular_sell_price - 1)
                target_sell_price = max(target_sell_price, max_buy_price + 1)
                if target_sell_price > max_buy_price:
                    orders.append(
                        Order(product_name, target_sell_price, -to_sell_capacity))
                    current_position -= to_sell_capacity

        return orders

    # --- Trading Logic Methods ---

    def market_take(
        self,
        state: TradingState,
        product_name: str,
        product_config: Dict,
        current_position: int,
    ) -> tuple[List[Order], int]:
        # (Market Take logic unchanged)
        orders = []
        max_buy = 0
        max_sell = 0  # Initialize
        order_depth = state.order_depths.get(product_name)
        if not order_depth or product_config.get("fair_value") is None:
            return orders, current_position
        fair_value = product_config["fair_value"]
        position_limit = product_config["pos_limit"]
        position_reduction_threshold = product_config.get(
            "position_reduction_threshold", 0.5
        )
        sell_orders_sorted = sorted(order_depth.sell_orders.items())
        for price, volume in sell_orders_sorted:
            if price < fair_value:
                max_buy = min(abs(volume), position_limit - current_position)
            if max_buy > 0:
                orders.append(Order(product_name, price, max_buy))
                current_position += max_buy
            else:
                break
        buy_orders_sorted = sorted(
            order_depth.buy_orders.items(), reverse=True)
        for price, volume in buy_orders_sorted:
            if price > fair_value:
                max_sell = min(abs(volume), position_limit + current_position)
            if max_sell > 0:
                orders.append(Order(product_name, price, -max_sell))
                current_position -= max_sell
            else:
                break
        if abs(current_position) > position_limit * position_reduction_threshold:
            if current_position > 0 and fair_value in order_depth.buy_orders:
                available_vol = order_depth.buy_orders[fair_value]
                max_sell = min(available_vol, current_position)
                max_sell = min(
                    max_sell, position_limit +
                    state.position.get(product_name, 0)
                )
            if max_sell > 0:
                orders.append(Order(product_name, fair_value, -max_sell))
                current_position -= max_sell
            elif current_position < 0 and fair_value in order_depth.sell_orders:
                available_vol = abs(order_depth.sell_orders[fair_value])
                max_buy = min(available_vol, abs(current_position))
                max_buy = min(
                    max_buy, position_limit -
                    state.position.get(product_name, 0)
                )
            if max_buy > 0:
                orders.append(Order(product_name, fair_value, max_buy))
                current_position += max_buy
        return orders, current_position

    def market_make(
        self, product_name: str, product_config: Dict, current_position: int
    ) -> List[Order]:
        # (Market Make logic unchanged)
        orders = []
        if product_config.get("fair_value") is None:
            return orders
        fair_value = product_config["fair_value"]
        base_edge = product_config.get("base_edge", 1)
        extreme_edge = product_config.get("extreme_edge", 3)
        zero_edge = product_config.get("zero_edge", 0)
        position_limit = product_config["pos_limit"]
        position_threshold = product_config.get("position_threshold", 0.5)
        max_order_size = product_config.get("max_order_size", 10)
        threshold_limit = position_limit * position_threshold
        max_buy_size = position_limit - current_position
        max_sell_size = position_limit + current_position
        if max_buy_size > 0:
            bid_edge = base_edge
            if abs(current_position) > threshold_limit:
                bid_edge = extreme_edge if current_position > 0 else zero_edge
            bid_price = fair_value - bid_edge
            bid_size = min(max_buy_size, max_order_size)
            orders.append(Order(product_name, bid_price, bid_size))
        if max_sell_size > 0:
            ask_edge = base_edge
            if abs(current_position) > threshold_limit:
                ask_edge = extreme_edge if current_position < 0 else zero_edge
            ask_price = fair_value + ask_edge
            ask_size = min(max_sell_size, max_order_size)
            orders.append(Order(product_name, ask_price, -ask_size))
        return orders

    def _get_highest_volume_bid_ask(self, state: TradingState, symbol: str) -> Tuple[Optional[float], Optional[float]]:
        """Get the bid and ask prices with the highest volume for a symbol."""
        try:
            order_depth = state.order_depths[symbol]

            if not order_depth.buy_orders or not order_depth.sell_orders:
                return None, None

            # Find bid with highest volume
            max_bid_volume = 0
            highest_vol_bid = None
            for price, volume in order_depth.buy_orders.items():
                volume = abs(volume)  # Make sure volume is positive
                if volume > max_bid_volume:
                    max_bid_volume = volume
                    highest_vol_bid = price

            # Find ask with highest volume
            max_ask_volume = 0
            highest_vol_ask = None
            for price, volume in order_depth.sell_orders.items():
                volume = abs(volume)  # Make sure volume is positive
                if volume > max_ask_volume:
                    max_ask_volume = volume
                    highest_vol_ask = price

            return highest_vol_bid, highest_vol_ask

        except KeyError:
            return None, None

    def calculate_basket_theo_range(
        self, state: TradingState, basket_config: Dict
    ) -> Tuple[Optional[float], Optional[float]]:
        theoretical_bid = 0.0
        theoretical_ask = 0.0
        components = basket_config.get("components", {})
        if not components:
            return None, None

        for comp_sym, comp_qty in components.items():
            # Replace this line
            # comp_bid, comp_ask, _ = self._get_best_bid_ask_mid(state, comp_sym)

            # With code to get highest volume bid/ask
            comp_bid, comp_ask = self._get_highest_volume_bid_ask(
                state, comp_sym)

            if comp_bid is None or comp_ask is None:
                return None, None

            theoretical_bid += comp_qty * comp_bid
            theoretical_ask += comp_qty * comp_ask

        return theoretical_bid, theoretical_ask

    def basket_arbitrage(
        self,
        state: TradingState,
        product_name: str,
        product_config: Dict,
        current_position: int,
        theo_bid: float,
        theo_ask: float,
    ) -> tuple[List[Order], int]:
        # (Basket Arbitrage logic unchanged - uses theo_bid/ask range)
        theo_bid, theo_ask = self.calculate_basket_theo_range(
            state, product_config
        )
        orders = []
        if theo_bid is None or theo_ask is None:
            return orders, current_position
        basket_depth = state.order_depths.get(product_name)
        if (
            not basket_depth
            or not basket_depth.buy_orders
            or not basket_depth.sell_orders
        ):
            return orders, current_position
        position_limit = product_config["pos_limit"]
        arb_threshold = product_config["arb_threshold"]
        allowed_buy = position_limit - current_position
        allowed_sell = position_limit + current_position
        try:
            best_basket_ask = min(basket_depth.sell_orders.keys())
            best_basket_bid = max(basket_depth.buy_orders.keys())
            if best_basket_ask < theo_bid - arb_threshold:
                if allowed_buy > 0:
                    buy_volume = abs(basket_depth.sell_orders[best_basket_ask])
                    qty_to_buy = min(buy_volume, allowed_buy)
                    orders.append(
                        Order(product_name, int(best_basket_ask), qty_to_buy))
                    logger.print(
                        f"ARB BUY {product_name}: {qty_to_buy} @ {best_basket_ask} (TheoBid: {theo_bid:.2f}, Thr: {arb_threshold})"
                    )
                    current_position += qty_to_buy
            elif best_basket_bid > theo_ask + arb_threshold:
                if allowed_sell > 0:
                    sell_volume = abs(basket_depth.buy_orders[best_basket_bid])
                    qty_to_sell = min(sell_volume, allowed_sell)
                    orders.append(
                        Order(product_name, int(best_basket_bid), -qty_to_sell)
                    )
                    logger.print(
                        f"ARB SELL {product_name}: {qty_to_sell} @ {best_basket_bid} (TheoAsk: {theo_ask:.2f}, Thr: {arb_threshold})"
                    )
                    current_position -= qty_to_sell
        except ValueError:
            logger.print(
                f"WARN ({product_name}): Error getting best bid/ask for basket."
            )
        return orders, current_position

    def basket_good_arbitrage(
        self,
        state: TradingState,
        current_position: int,
        basket1_pos: int,
        basket2_pos: int,
        croissant_pos: int,
        jams_pos: int,
        djembes_pos: int,
    ) -> tuple[List[Order], int]:
        """Arbitrage strategy for basket goods like PICNIC_BASKET1."""
        orders = []

        # Get basket configurations with position limits
        basket1_config = {
            "name": "PICNIC_BASKET1",
            "components": {"CROISSANTS": 6, "JAMS": 3, "DJEMBES": 1},
            "pos_limit": 60
        }
        basket2_config = {
            "name": "PICNIC_BASKET2",
            "components": {"CROISSANTS": 4, "JAMS": 2},
            "pos_limit": 100
        }

        # Component position limits
        component_limits = {
            "CROISSANTS": 250,
            "JAMS": 350,
            "DJEMBES": 60
        }

        # Calculate total component needs
        total_component_needs = {}
        for comp, qty in basket1_config["components"].items():
            total_component_needs[comp] = -qty * basket1_pos
        for comp, qty in basket2_config["components"].items():
            total_component_needs[comp] -= qty * basket2_pos


        # Get current positions of all components
        component_positions = {
            "CROISSANTS": croissant_pos,
            "JAMS": jams_pos,
            "DJEMBES": djembes_pos
        }

        # Calculate position differences
        position_diffs = {}
        for comp, need in total_component_needs.items():
            current_pos = component_positions[comp]
            pos_limit = component_limits[comp]

            # Calculate how much we can actually adjust
            if need > 0:  # Need to buy
                max_adjust = pos_limit - current_pos
                position_diffs[comp] = min(need, max_adjust)
            else:  # Need to sell
                max_adjust = pos_limit + current_pos
                position_diffs[comp] = max(need, -max_adjust)

        # Process each component
        for comp, diff in position_diffs.items():
            if diff == 0:
                continue

            comp_depth = state.order_depths.get(comp)
            if not comp_depth:
                continue

            if diff > 0:  # Need to buy components
                # Sort sell orders by price (ascending)
                sell_orders = sorted(comp_depth.sell_orders.items())
                remaining_qty = diff

                for price, volume in sell_orders:
                    if remaining_qty <= 0:
                        break

                    qty_to_buy = min(remaining_qty, abs(volume))
                    orders.append(Order(comp, int(price), qty_to_buy))
                    remaining_qty -= qty_to_buy

            else:  # Need to sell components
                # Sort buy orders by price (descending)
                buy_orders = sorted(
                    comp_depth.buy_orders.items(), reverse=True)
                remaining_qty = abs(diff)

                for price, volume in buy_orders:
                    if remaining_qty <= 0:
                        break

                    qty_to_sell = min(remaining_qty, abs(volume))
                    orders.append(Order(comp, int(price), -qty_to_sell))
                    remaining_qty -= qty_to_sell

        return orders, current_position

    # MODIFIED: Main run loop updated to handle mean_reversion fv_method

    def run(self, state: TradingState) -> tuple[dict[Symbol, list[Order]], int, str]:
        """Main trading function called by the exchange"""
        # logger.print(f"\n--- Timestamp: {state.timestamp} ---")

        # --- Load Trader State ---
        self.trader_data = {"sma_history": {}, "wma_history": {}}
        if state.traderData:
            try:
                loaded_data = json.loads(state.traderData)
                if (
                    isinstance(loaded_data, dict)
                    and "sma_history" in loaded_data
                    and "wma_history" in loaded_data
                ):
                    self.trader_data = loaded_data
                    # logger.print("Loaded previous trader data.")
                else:
                    logger.print(
                        "WARN: traderData format invalid, using default.")
            except Exception as e:
                logger.print(
                    f"ERROR loading traderData: {e}. Using default state.")
        for prod_conf in self.products:  # Ensure history keys exist
            name = prod_conf["name"]
            if (
                prod_conf.get("sma_window")
                and name not in self.trader_data["sma_history"]
            ):
                self.trader_data["sma_history"][name] = []
            if (
                prod_conf.get("wma_weights")
                and name not in self.trader_data["wma_history"]
            ):
                self.trader_data["wma_history"][name] = []

        # --- Main Logic Loop ---
        result: Dict[str, List[Order]] = {}
        current_positions = state.position.copy()

        for product_config_orig in self.products:
            product_name = product_config_orig["name"]
            if product_name not in state.order_depths:
                result[product_name] = []
                continue

            product_type = product_config_orig.get("type", "standard")
            product_config = product_config_orig.copy()

            # --- Calculate Fair Value / Theoretical Range ---
            calculated_fv = None
            theo_bid, theo_ask = None, None
            fv_method = product_config.get(
                "fv_method", "sma"
            )  # Default to SMA if not specified

            if product_type == "standard":
                if product_name == ProductData.RAINFOREST_RESIN["name"]:
                    calculated_fv = product_config["fair_value"]  # Fixed value
                elif fv_method == "sma":
                    calculated_fv = self.calculate_sma_fair_value(
                        state, product_name, product_config["sma_window"]
                    )
                elif fv_method == "wma":
                    calculated_fv = self.calculate_wma_fair_value(
                        state, product_name, product_config["wma_weights"]
                    )
                # NEW: Handle mean reversion calculation
                elif fv_method == "mean_reversion":
                    calculated_fv = self.calculate_mean_reversion_fair_value(
                        state,
                        product_name,
                        product_config["sma_window"],
                        product_config["reversion_strength"],
                    )

                if calculated_fv is not None:
                    # Update config copy
                    product_config["fair_value"] = calculated_fv
            elif product_type == "basket":
                theo_bid, theo_ask = self.calculate_basket_theo_range(
                    state, product_config
                )
                # Store for basket_arbitrage
                product_config["theo_bid"] = theo_bid
                product_config["theo_ask"] = theo_ask

            # --- Apply Strategy ---
            current_pos = current_positions.get(product_name, 0)
            product_orders = []

            if product_type == "standard":
                if calculated_fv is not None:
                    if product_name == ProductData.RAINFOREST_RESIN["name"] or product_name == ProductData.KELP["name"]:
                        new_orders = self.old_market_make(
                            state, product_name, product_config, current_positions.get(
                                product_name, 0)
                        )
                        product_orders.extend(new_orders)
                    # elif product_name == ProductData.SQUID_INK["name"]:
                    #     squid_orders = self.simple_squid_ink_strategy(
                    #         state, product_config
                    #     )
                    #     product_orders.extend(squid_orders)
                    else:
                        take_orders, pos_after_take = self.market_take(
                            state, product_name, product_config, current_pos
                        )
                        product_orders.extend(take_orders)
                        make_orders = self.market_make(
                            product_name, product_config, pos_after_take
                        )
                        product_orders.extend(make_orders)
                else:
                    logger.print(
                        f"WARN ({product_name}): Skipping standard trading, failed FV calc."
                    )
            elif product_type == "basket":

                # Check if theoretical range was successfully calculated
                theo_bid_calc = product_config.get("theo_bid")
                theo_ask_calc = product_config.get("theo_ask")
                if theo_bid_calc is not None and theo_ask_calc is not None:
                    arb_orders, _ = self.basket_arbitrage(
                        state,
                        product_name,
                        product_config,
                        current_pos,
                        theo_bid_calc,
                        theo_ask_calc,
                    )
                    product_orders.extend(arb_orders)
                else:
                    logger.print(
                        f"WARN ({product_name}): Skipping basket trading, failed theo range calc."
                    )

            #So right I check for JAM because the one loop does logic for all symbls inside the basket
            elif product_name == ProductData.JAMS["name"]:
                # Get total basket orders and current position
                # based on basket1 and basket2 orders and current position find how many compoents i need to buy or sell to remain neutral
                #
                arb_orders, _ = self.basket_good_arbitrage(
                    state, 
                    current_pos,
                    current_positions.get("PICNIC_BASKET1", 0),
                    current_positions.get("PICNIC_BASKET2", 0),
                    current_positions.get("CROISSANTS", 0),
                    current_positions.get("JAMS", 0),
                    current_positions.get("DJEMBES", 0),
                )
                product_orders.extend(arb_orders)

            result[product_name] = product_orders

        # --- Prepare Return Values ---
        conversions = 0
        trader_data_out = "{}"
        try:
            trader_data_out = json.dumps(
                self.trader_data, separators=(",", ":"), cls=ProsperityEncoder
            )
        except Exception as e:
            logger.print(f"ERROR encoding traderData: {e}.")

        logger.flush(state, result, conversions, trader_data_out)
        return result, conversions, trader_data_out
