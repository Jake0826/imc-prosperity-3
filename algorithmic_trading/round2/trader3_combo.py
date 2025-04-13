import json
from typing import Dict, List, Any, Optional, Tuple
from abc import abstractmethod
from collections import deque
import math
import statistics  # Needed for standard deviation (though not used in final basket logic)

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

            print(self.to_json(log_output_list), file=sys.stdout)
        except Exception as e:
            print(f"ERROR in logger.flush: {e}")
            print(
                f"Fallback Log: State TS={getattr(state, 'timestamp', 'N/A')}, Orders Keys={list(orders.keys()) if orders else 'N/A'}, Conversions={conversions}, TraderData Len={len(trader_data)}, Logs Len={len(self.logs)}"
            )
        self.logs = ""

    # --- Compression Helper Methods ---
    def compress_state(self, state: TradingState, trader_data: str) -> list[Any]:
        ts = getattr(state, "timestamp", None)
        listings = getattr(state, "listings", {})
        order_depths = getattr(state, "order_depths", {})
        own_trades = getattr(state, "own_trades", {})
        market_trades = getattr(state, "market_trades", {})
        position = getattr(state, "position", {})
        observations = getattr(state, "observations", None)
        obs_data = (
            self.compress_observations(observations) if observations else [{}, {}]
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
        conversion_observations = getattr(observations, "conversionObservations", {})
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


# --- Global Logger Instance ---
logger = Logger()
try:
    from datamodel import ProsperityEncoder
except ImportError:

    class ProsperityEncoder(json.JSONEncoder):  # Fallback encoder
        def default(self, o):
            if isinstance(o, deque):
                return list(o)
            if hasattr(o, "__dict__"):
                return o.__dict__
            try:
                return json.JSONEncoder.default(self, o)
            except TypeError:
                return str(o)


# --- Product Configurations (Reflecting desired strategies) ---
class ProductData:
    """Namespace for product configurations"""

    # Strategy from Canvas V8
    RAINFOREST_RESIN = {
        "name": "RAINFOREST_RESIN",
        "type": "standard",
        "pos_limit": 50,
        "fair_value": 9998,  # Fixed value (Adjust based on offline analysis)
        "base_edge": 2,
        "extreme_edge": 4,
        "zero_edge": 0,
        "position_threshold": 0.5,
        "max_order_size": 15,
        "position_reduction_threshold": 0.5,
    }
    # Strategy from Canvas V8
    KELP = {
        "name": "KELP",
        "type": "standard",
        "pos_limit": 50,
        "fair_value": None,
        "sma_window": 15,
        "fv_method": "sma",  # SMA Fair Value
        "base_edge": 1,
        "extreme_edge": 3,
        "zero_edge": 0,
        "position_threshold": 0.5,
        "max_order_size": 20,
        "position_reduction_threshold": 0.6,
    }
    # Strategy from User Snippet
    SQUID_INK = {
        "name": "SQUID_INK",
        "type": "standard",
        "pos_limit": 50,
        "fair_value": None,
        "wma_weights": [4.52e-18, 7.789e-02, 9.221e-01],
        "fv_method": "wma",  # WMA Fair Value
        "base_edge": 1,
        "extreme_edge": 4,
        "zero_edge": 0,
        "position_threshold": 0.5,
        "max_order_size": 15,
        "position_reduction_threshold": 0.5,
    }
    # Strategy from Canvas V8 (Mean Reversion)
    CROISSANTS = {
        "name": "CROISSANTS",
        "type": "standard",
        "pos_limit": 250,
        "fair_value": None,
        "sma_window": 20,
        "fv_method": "mean_reversion",
        "reversion_strength": 0.4,  # Mean Reversion FV
        "base_edge": 1,
        "extreme_edge": 2,
        "zero_edge": 0,
        "position_threshold": 0.7,
        "max_order_size": 30,
        "position_reduction_threshold": 0.8,
    }
    # Strategy from Canvas V8
    JAMS = {
        "name": "JAMS",
        "type": "standard",
        "pos_limit": 350,
        "fair_value": None,
        "sma_window": 25,
        "fv_method": "mean_reversion",
        "reversion_strength": 0.35,  # Mean Reversion FV
        "base_edge": 1,
        "extreme_edge": 2,
        "zero_edge": 0,
        "position_threshold": 0.7,
        "max_order_size": 40,
        "position_reduction_threshold": 0.8,
    }
    # Strategy from User Snippet (SMA)
    DJEMBES = {
        "name": "DJEMBES",
        "type": "standard",
        "pos_limit": 60,
        "fair_value": None,
        "sma_window": 10,
        "fv_method": "sma",  # SMA Fair Value
        "base_edge": 1,
        "extreme_edge": 3,
        "zero_edge": 0,
        "position_threshold": 0.5,
        "max_order_size": 10,
        "position_reduction_threshold": 0.6,
    }
    # Strategy from User Snippet (Simple Basket Arb)
    PICNIC_BASKET1 = {
        "name": "PICNIC_BASKET1",
        "type": "basket",
        "pos_limit": 60,
        "components": {"CROISSANTS": 6, "JAMS": 3, "DJEMBES": 1},
        "arb_threshold": 4,
    }
    # Strategy from User Snippet (Simple Basket Arb)
    PICNIC_BASKET2 = {
        "name": "PICNIC_BASKET2",
        "type": "basket",
        "pos_limit": 100,
        "components": {"CROISSANTS": 4, "JAMS": 2},
        "arb_threshold": 3,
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
            ProductData.CROISSANTS,
            ProductData.JAMS,
            ProductData.DJEMBES,
            ProductData.PICNIC_BASKET1,
            ProductData.PICNIC_BASKET2,
        ]
        # Initialize trader_data structure for storing state
        self.trader_data = {"sma_history": {}, "wma_history": {}}
        for product_config in self.products:
            name = product_config["name"]
            # Initialize SMA history for SMA and Mean Reversion methods
            if product_config.get("sma_window"):
                self.trader_data["sma_history"][name] = list()
            # Initialize WMA history
            elif product_config.get("wma_weights"):
                self.trader_data["wma_history"][name] = list()
        logger.print("Trader Initialized. Trading:", [p["name"] for p in self.products])
        # logger.print("Initial Trader Data:", self.trader_data) # Can be long

    # --- Helper Methods for Pricing ---
    def _get_best_bid_ask_mid(
        self, state: TradingState, product_name: str
    ) -> Tuple[Optional[int], Optional[int], Optional[float]]:
        order_depth = state.order_depths.get(product_name)
        if not order_depth:
            return None, None, None
        best_bid = (
            max(order_depth.buy_orders.keys()) if order_depth.buy_orders else None
        )
        best_ask = (
            min(order_depth.sell_orders.keys()) if order_depth.sell_orders else None
        )
        mid_price = None
        if best_bid is not None and best_ask is not None and best_ask > best_bid:
            mid_price = (best_ask + best_bid) / 2.0
        return best_bid, best_ask, mid_price

    # --- Fair Value Calculation Methods ---
    def calculate_sma_fair_value(
        self, state: TradingState, product_name: str, window_size: int
    ) -> int | None:
        _, _, current_mid_price = self._get_best_bid_ask_mid(state, product_name)
        history = self.trader_data["sma_history"].get(product_name, [])
        # Return average of existing history if current mid is unavailable but history exists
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
        # Calculate SMA using all available history points (at least 1)
        if history:
            sma = sum(history) / len(history)
            return int(round(sma))
        else:
            return None  # Should not happen if current_mid_price was valid

    def calculate_wma_fair_value(
        self, state: TradingState, product_name: str, weights: List[float]
    ) -> int | None:
        _, _, current_mid_price = self._get_best_bid_ask_mid(state, product_name)
        if current_mid_price is None:
            return None  # Need current price to update WMA state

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
                    (weights[1] * history[0] + weights[2] * history[1]) / weight_sum
                    if weight_sum > 1e-9
                    else history[-1]
                )
            elif n_hist == 1:
                fair_value = history[0]
        except IndexError as e:
            logger.print(f"ERROR ({product_name}) WMA index error: {e}")
            return None
        return int(round(fair_value)) if fair_value is not None else None

    def calculate_mean_reversion_fair_value(
        self,
        state: TradingState,
        product_name: str,
        window_size: int,
        reversion_strength: float,
    ) -> int | None:
        """Calculates fair value based on mean reversion logic."""
        _, _, current_mid_price = self._get_best_bid_ask_mid(state, product_name)
        history = self.trader_data["sma_history"].get(
            product_name, []
        )  # Uses SMA history

        if current_mid_price is None:
            return None  # Cannot calculate without current price

        history.append(current_mid_price)
        while len(history) > window_size:
            history.pop(0)
        self.trader_data["sma_history"][product_name] = history

        min_points = max(5, window_size // 2)
        if len(history) < min_points:
            return None  # Wait for enough data for stable SMA

        sma = sum(history) / len(history)
        deviation = current_mid_price - sma
        fair_value = current_mid_price - (deviation * reversion_strength)
        return int(round(fair_value))

    def calculate_basket_theo_mid(
        self, state: TradingState, basket_config: Dict
    ) -> Optional[float]:
        """Calculates theoretical fair value for a basket based on component mid-prices."""
        theoretical_value = 0.0
        components = basket_config.get("components", {})
        if not components:
            return None
        for comp_sym, comp_qty in components.items():
            _, _, mid_price = self._get_best_bid_ask_mid(state, comp_sym)  # Use helper
            if mid_price is None:
                return None
            theoretical_value += mid_price * comp_qty
        return theoretical_value

    # --- Trading Logic Methods ---
    def market_take(
        self,
        state: TradingState,
        product_name: str,
        product_config: Dict,
        current_position: int,
    ) -> tuple[List[Order], int]:
        # (Unchanged - uses fixed initialization)
        orders = []
        max_buy = 0
        max_sell = 0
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
        buy_orders_sorted = sorted(order_depth.buy_orders.items(), reverse=True)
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
                    max_sell, position_limit + state.position.get(product_name, 0)
                )
            if max_sell > 0:
                orders.append(Order(product_name, fair_value, -max_sell))
                current_position -= max_sell
            elif current_position < 0 and fair_value in order_depth.sell_orders:
                available_vol = abs(order_depth.sell_orders[fair_value])
                max_buy = min(available_vol, abs(current_position))
                max_buy = min(
                    max_buy, position_limit - state.position.get(product_name, 0)
                )
            if max_buy > 0:
                orders.append(Order(product_name, fair_value, max_buy))
                current_position += max_buy
        return orders, current_position

    def market_make(
        self, product_name: str, product_config: Dict, current_position: int
    ) -> List[Order]:
        # (Unchanged)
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

    # Note: Using simple basket arbitrage based on theoretical mid-price (as per user's code)
    def basket_arbitrage(
        self,
        state: TradingState,
        product_name: str,
        product_config: Dict,
        current_position: int,
    ) -> tuple[List[Order], int]:
        """Executes simple arbitrage strategy for baskets based on theoretical mid-price."""
        orders = []
        theoretical_mid = product_config.get(
            "fair_value"
        )  # Uses FV calculated in run()
        if theoretical_mid is None:
            return orders, current_position

        basket_depth = state.order_depths.get(product_name)
        if (
            not basket_depth
            or not basket_depth.buy_orders
            or not basket_depth.sell_orders
        ):
            return orders, current_position

        position_limit = product_config["pos_limit"]
        arb_threshold = product_config.get("arb_threshold", 1)
        allowed_buy = position_limit - current_position
        allowed_sell = position_limit + current_position

        try:
            best_basket_ask = min(basket_depth.sell_orders.keys())
            best_basket_bid = max(basket_depth.buy_orders.keys())

            if best_basket_ask < theoretical_mid - arb_threshold:
                if allowed_buy > 0:
                    buy_volume = abs(basket_depth.sell_orders[best_basket_ask])
                    qty_to_buy = min(buy_volume, allowed_buy)
                    orders.append(Order(product_name, int(best_basket_ask), qty_to_buy))
                    # logger.print(f"ARB BUY {product_name}: {qty_to_buy} @ {best_basket_ask} (TheoMid: {theoretical_mid:.2f}, Thr: {arb_threshold})")
                    current_position += qty_to_buy
            elif best_basket_bid > theoretical_mid + arb_threshold:
                if allowed_sell > 0:
                    sell_volume = abs(basket_depth.buy_orders[best_basket_bid])
                    qty_to_sell = min(sell_volume, allowed_sell)
                    orders.append(
                        Order(product_name, int(best_basket_bid), -qty_to_sell)
                    )
                    # logger.print(f"ARB SELL {product_name}: {qty_to_sell} @ {best_basket_bid} (TheoMid: {theoretical_mid:.2f}, Thr: {arb_threshold})")
                    current_position -= qty_to_sell
        except ValueError:
            logger.print(
                f"WARN ({product_name}): Error getting best bid/ask for basket."
            )
        return orders, current_position

    # --- Main Run Method ---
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
                else:
                    logger.print("WARN: traderData format invalid, using default.")
            except Exception as e:
                logger.print(f"ERROR loading traderData: {e}. Using default state.")
        # Ensure history keys exist AFTER loading potentially valid data
        for prod_conf in self.products:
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
            product_config = product_config_orig.copy()  # Operate on a copy

            # --- Calculate Fair Value / Theoretical Mid ---
            calculated_fv = None
            if product_type == "standard":
                fv_method = product_config.get("fv_method", "sma")  # Default to SMA
                if product_name == ProductData.RAINFOREST_RESIN["name"]:
                    calculated_fv = product_config["fair_value"]
                elif fv_method == "sma":
                    calculated_fv = self.calculate_sma_fair_value(
                        state, product_name, product_config["sma_window"]
                    )
                elif fv_method == "wma":
                    calculated_fv = self.calculate_wma_fair_value(
                        state, product_name, product_config["wma_weights"]
                    )
                elif fv_method == "mean_reversion":
                    calculated_fv = self.calculate_mean_reversion_fair_value(
                        state,
                        product_name,
                        product_config["sma_window"],
                        product_config["reversion_strength"],
                    )
                if calculated_fv is not None:
                    product_config["fair_value"] = calculated_fv  # Update config copy
            elif product_type == "basket":
                calculated_fv = self.calculate_basket_theo_mid(state, product_config)
                if calculated_fv is not None:
                    product_config["fair_value"] = int(
                        round(calculated_fv)
                    )  # Store as int FV

            # --- Apply Strategy ---
            current_pos = current_positions.get(product_name, 0)
            product_orders = []

            # Check if fair value was calculated for this product type
            if product_config.get("fair_value") is None:
                # logger.print(f"WARN ({product_name}): Skipping trading, failed FV calc.")
                result[product_name] = []
                continue  # Skip product if no valid FV

            if product_type == "standard":
                take_orders, pos_after_take = self.market_take(
                    state, product_name, product_config, current_pos
                )
                product_orders.extend(take_orders)
                make_orders = self.market_make(
                    product_name, product_config, pos_after_take
                )
                product_orders.extend(make_orders)
            elif product_type == "basket":
                arb_orders, _ = self.basket_arbitrage(
                    state, product_name, product_config, current_pos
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
