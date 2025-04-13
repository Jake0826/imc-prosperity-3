import json
from typing import Dict, List, Any, Optional, Tuple

# Removed TypeAlias for broader compatibility if needed
# from typing import TypeAlias
from abc import abstractmethod
from collections import deque
import math
import statistics  # Needed for standard deviation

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
            # Calculate base length without the potentially long strings
            base_length = len(
                self.to_json(
                    [
                        compressed_state_no_trader_data,  # State without traderData
                        self.compress_orders(orders),
                        conversions,
                        "",  # Placeholder for outgoing trader_data
                        "",  # Placeholder for logs
                    ]
                )
            )

            # Calculate remaining space and distribute it among the three long strings
            max_item_length = max(0, (self.max_log_length - base_length) // 3)

            # Prepare the final list with truncated data
            log_output_list = [
                self.compress_state(
                    state, self.truncate(state.traderData, max_item_length)
                ),  # Compress state with truncated input traderData
                self.compress_orders(orders),
                conversions,
                self.truncate(
                    trader_data, max_item_length
                ),  # Truncated output trader_data
                self.truncate(self.logs, max_item_length),  # Truncated internal logs
            ]

            # Ensure print goes to stdout for the platform
            import sys

            print(self.to_json(log_output_list), file=sys.stdout)

        except Exception as e:
            # Fallback print if logging fails (might exceed limits)
            print(f"ERROR in logger.flush: {e}")
            print(
                f"Fallback Log: State TS={getattr(state, 'timestamp', 'N/A')}, Orders Keys={list(orders.keys()) if orders else 'N/A'}, Conversions={conversions}, TraderData Len={len(trader_data)}, Logs Len={len(self.logs)}"
            )

        self.logs = ""  # Reset internal logs for the next iteration

    # --- Compression Helper Methods ---
    def compress_state(self, state: TradingState, trader_data: str) -> list[Any]:
        # Convert TradingState object into a more compact list format for logging
        ts = getattr(state, "timestamp", None)
        listings = getattr(state, "listings", {})
        order_depths = getattr(state, "order_depths", {})
        own_trades = getattr(state, "own_trades", {})
        market_trades = getattr(state, "market_trades", {})
        position = getattr(state, "position", {})
        observations = getattr(
            state, "observations", None
        )  # Observations might be None or an object
        # Ensure observations is handled correctly if it might be None
        obs_data = (
            self.compress_observations(observations) if observations else [{}, {}]
        )
        return [
            ts,
            trader_data,  # Use the potentially truncated trader_data passed in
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
        # Ensure observations and its attributes exist before access
        plain_obs = getattr(observations, "plainValueObservations", {})
        conv_obs_compressed = {}
        conversion_observations = getattr(
            observations, "conversionObservations", {}
        )  # Now safe due to check in compress_state
        if conversion_observations:
            for product, observation in conversion_observations.items():
                # Check if observation is not None and has attributes
                if observation:
                    conv_obs_compressed[product] = [
                        getattr(observation, "bidPrice", None),
                        getattr(observation, "askPrice", None),
                        getattr(observation, "transportFees", None),
                        getattr(observation, "exportTariff", None),
                        getattr(observation, "importTariff", None),
                        # Add other fields if they exist, using getattr
                        # getattr(observation, 'sugarPrice', None),
                        # getattr(observation, 'sunlightIndex', None)
                    ]
                else:
                    conv_obs_compressed[product] = [None] * 5  # Or some placeholder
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

    # --- Utility Methods ---
    def to_json(self, value: Any) -> str:
        """Serializes value to a compact JSON string."""
        global logger  # Access global logger for logging within this method if needed
        try:
            # Use default=str for wider compatibility if ProsperityEncoder isn't perfect
            return json.dumps(
                value, cls=ProsperityEncoder, separators=(",", ":"), default=str
            )
        except Exception as e:
            print(
                f"WARN: Error in to_json: {e}"
            )  # Use standard print for logger errors
            return "{}"  # Return empty object on error

    def truncate(self, value: str, max_length: int) -> str:
        """Truncates a string if it exceeds max_length."""
        if not isinstance(value, str):  # Ensure input is a string
            # Attempt conversion, handle potential errors
            try:
                value = str(value)
            except Exception:
                return ""  # Return empty string if conversion fails
        if len(value) <= max_length:
            return value
        # Ensure max_length is sufficient for ellipsis
        if max_length < 3:
            # Return truncated beginning if space is too small for ellipsis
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


# --- Product Configurations ---
class ProductData:
    """Namespace for product configurations"""

    RAINFOREST_RESIN = {
        "name": "RAINFOREST_RESIN",
        "type": "standard",
        "pos_limit": 50,
        "fair_value": 9998,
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
        "sma_window": 20,
        "fv_method": "sma",
        "base_edge": 1,
        "extreme_edge": 4,
        "zero_edge": 0,
        "position_threshold": 0.5,
        "max_order_size": 15,
        "position_reduction_threshold": 0.5,
    }  # Changed back to SMA
    CROISSANTS = {
        "name": "CROISSANTS",
        "type": "standard",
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
        "type": "standard",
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
        "type": "standard",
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
        "type": "basket_spread",
        "pos_limit": 60,
        "components": {"CROISSANTS": 6, "JAMS": 3, "DJEMBES": 1},
        "spread_window": 100,
        "entry_std_dev": 1.2,
        "exit_std_dev": 0.2,
    }
    PICNIC_BASKET2 = {
        "name": "PICNIC_BASKET2",
        "type": "basket_spread",
        "pos_limit": 100,
        "components": {"CROISSANTS": 4, "JAMS": 2},
        "spread_window": 100,
        "entry_std_dev": 1.2,
        "exit_std_dev": 0.2,
    }


# --- Base Strategy Classes ---
class Strategy:
    """Abstract base class for a trading strategy for a single symbol."""

    def __init__(self, symbol: str, limit: int) -> None:
        self.symbol = symbol
        self.limit = limit
        self.orders: List[Order] = (
            []
        )  # Orders generated by this strategy in the current tick

    @abstractmethod
    def act(self, state: TradingState) -> None:
        """Contains the core logic to decide which orders to place."""
        raise NotImplementedError()

    def run(self, state: TradingState) -> list[Order]:
        """Runs the strategy logic and returns the generated orders."""
        self.orders = []  # Clear orders from previous tick
        try:
            self.act(state)
        except Exception as e:
            logger.print(f"ERROR in strategy {self.symbol}: {e}")
            self.orders = []
        return self.orders

    def buy(self, price: Any, quantity: int) -> None:
        """Helper method to create and store a buy order, ensuring price is int."""
        if quantity <= 0:
            # logger.print(f"WARN: Attempted to buy non-positive quantity {quantity} for {self.symbol}")
            return
        try:
            int_price = int(
                round(price)
            )  # Round before casting to handle .5 cases if necessary
            self.orders.append(Order(self.symbol, int_price, quantity))
        except (ValueError, TypeError) as e:
            logger.print(
                f"ERROR: Invalid price '{price}' for buy order {self.symbol}. Error: {e}"
            )

    def sell(self, price: Any, quantity: int) -> None:
        """Helper method to create and store a sell order, ensuring price is int."""
        if quantity <= 0:
            # logger.print(f"WARN: Attempted to sell non-positive quantity {quantity} for {self.symbol}")
            return
        try:
            int_price = int(round(price))  # Round before casting
            self.orders.append(Order(self.symbol, int_price, -abs(quantity)))
        except (ValueError, TypeError) as e:
            logger.print(
                f"ERROR: Invalid price '{price}' for sell order {self.symbol}. Error: {e}"
            )

    def save(self) -> JSON:
        """Returns JSON-serializable state for this strategy."""
        return None  # Default: no state to save

    def load(self, data: JSON) -> None:
        """Loads state from previously saved data."""
        pass  # Default: no state to load


class MarketMakingStrategy(Strategy):
    """Implements a market making strategy based on a 'true value'."""

    def __init__(self, symbol: str, limit: int) -> None:
        super().__init__(symbol, limit)
        self.window: deque[bool] = deque(maxlen=10)

    @abstractmethod
    def get_true_value(self, state: TradingState) -> int | None:
        """Calculates the estimated fair value for the asset."""
        raise NotImplementedError()

    def act(self, state: TradingState) -> None:
        """Market making logic based on true value and liquidation flags."""
        true_value = self.get_true_value(state)
        if true_value is None:
            return
        order_depth = state.order_depths.get(self.symbol)
        if not order_depth:
            return
        buy_orders_sorted = sorted(order_depth.buy_orders.items(), reverse=True)
        sell_orders_sorted = sorted(order_depth.sell_orders.items())
        position = state.position.get(self.symbol, 0)
        allowed_buy_volume = self.limit - position
        allowed_sell_volume = self.limit + position
        committed_buy_volume = 0
        committed_sell_volume = 0
        self.window.append(abs(position) >= self.limit * 0.95)
        soft_liquidate = False
        hard_liquidate = False
        if len(self.window) == self.window.maxlen:
            limit_hits = sum(self.window)
            soft_liquidate = limit_hits >= self.window.maxlen / 2 and self.window[-1]
            hard_liquidate = limit_hits == self.window.maxlen
        max_buy_price = true_value - 1
        min_sell_price = true_value + 1
        if position > self.limit * 0.5:
            max_buy_price = true_value - 2
            min_sell_price = true_value
        elif position < self.limit * -0.5:
            max_buy_price = true_value
            min_sell_price = true_value + 2
        desired_agg_buys = []
        desired_agg_sells = []
        temp_allowed_buy = allowed_buy_volume
        if sell_orders_sorted:
            for price, volume in sell_orders_sorted:
                if temp_allowed_buy > 0 and price <= max_buy_price:
                    qty = min(temp_allowed_buy, abs(volume))
                    desired_agg_buys.append((price, qty))
                    temp_allowed_buy -= qty
                else:
                    break
        temp_allowed_sell = allowed_sell_volume
        if buy_orders_sorted:
            for price, volume in buy_orders_sorted:
                if temp_allowed_sell > 0 and price >= min_sell_price:
                    qty = min(temp_allowed_sell, abs(volume))
                    desired_agg_sells.append((price, qty))
                    temp_allowed_sell -= qty
                else:
                    break

        # --- Aggressive Taking Execution (with fix) ---
        actual_vol = 0  # Initialize before loop
        for price, volume in desired_agg_buys:
            actual_vol = min(volume, allowed_buy_volume - committed_buy_volume)
            if actual_vol > 0:
                self.buy(price, actual_vol)
                committed_buy_volume += actual_vol

        actual_vol = 0  # Initialize before loop
        for price, volume in desired_agg_sells:
            actual_vol = min(volume, allowed_sell_volume - committed_sell_volume)
            if actual_vol > 0:
                self.sell(price, actual_vol)
                committed_sell_volume += actual_vol

        # --- Liquidation Orders ---
        desired_liq_buy_qty = 0
        desired_liq_sell_qty = 0
        liq_buy_price = true_value
        liq_sell_price = true_value
        rem_buy_allow_1 = allowed_buy_volume - committed_buy_volume
        rem_sell_allow_1 = allowed_sell_volume - committed_sell_volume
        if hard_liquidate:
            if rem_buy_allow_1 > 0:
                desired_liq_buy_qty = rem_buy_allow_1 // 2
            if rem_sell_allow_1 > 0:
                desired_liq_sell_qty = rem_sell_allow_1 // 2
        elif soft_liquidate:
            if rem_buy_allow_1 > 0:
                desired_liq_buy_qty = rem_buy_allow_1 // 2
                liq_buy_price = true_value - 1
            if rem_sell_allow_1 > 0:
                desired_liq_sell_qty = rem_sell_allow_1 // 2
                liq_sell_price = true_value + 1
        actual_liq_buy_qty = min(desired_liq_buy_qty, rem_buy_allow_1)
        if actual_liq_buy_qty > 0:
            self.buy(liq_buy_price, actual_liq_buy_qty)
            committed_buy_volume += actual_liq_buy_qty
        actual_liq_sell_qty = min(desired_liq_sell_qty, rem_sell_allow_1)
        if actual_liq_sell_qty > 0:
            self.sell(liq_sell_price, actual_liq_sell_qty)
            committed_sell_volume += actual_liq_sell_qty

        # --- Passive Making ---
        rem_buy_allow_2 = allowed_buy_volume - committed_buy_volume
        rem_sell_allow_2 = allowed_sell_volume - committed_sell_volume
        desired_passive_buy_qty = rem_buy_allow_2
        desired_passive_sell_qty = rem_sell_allow_2
        passive_buy_price = max_buy_price
        passive_sell_price = min_sell_price
        if buy_orders_sorted:
            try:
                popular_buy_price = max(buy_orders_sorted, key=lambda tup: tup[1])[0]
            except ValueError:
                popular_buy_price = max_buy_price
            passive_buy_price = min(max_buy_price, popular_buy_price + 1)
        passive_buy_price = min(passive_buy_price, min_sell_price - 1)
        if sell_orders_sorted:
            try:
                popular_sell_price = min(
                    sell_orders_sorted, key=lambda tup: abs(tup[1])
                )[0]
            except ValueError:
                popular_sell_price = min_sell_price
            passive_sell_price = max(min_sell_price, popular_sell_price - 1)
        passive_sell_price = max(passive_sell_price, max_buy_price + 1)
        actual_passive_buy_qty = min(desired_passive_buy_qty, rem_buy_allow_2)
        if actual_passive_buy_qty > 0 and passive_buy_price < passive_sell_price:
            self.buy(passive_buy_price, actual_passive_buy_qty)
        actual_passive_sell_qty = min(desired_passive_sell_qty, rem_sell_allow_2)
        if actual_passive_sell_qty > 0 and passive_sell_price > passive_buy_price:
            self.sell(passive_sell_price, actual_passive_sell_qty)

    def save(self) -> JSON:
        return list(self.window)

    def load(self, data: JSON) -> None:
        maxlen = self.window.maxlen if hasattr(self.window, "maxlen") else 10
        if isinstance(data, list):
            valid_data = [item for item in data if isinstance(item, bool)]
            self.window = deque(valid_data, maxlen=maxlen)
        else:
            self.window = deque(maxlen=maxlen)


# --- Concrete Strategy Implementations ---
class ResinStrategy(MarketMakingStrategy):
    def __init__(self, symbol: str, limit: int) -> None:
        super().__init__(symbol, limit)
        self.fixed_fair_value = 9998
        logger.print(f"ResinStrategy Initialized. Fair Value: {self.fixed_fair_value}")
        assert isinstance(self.fixed_fair_value, int)

    def get_true_value(self, state: TradingState) -> int | None:
        return self.fixed_fair_value


class KelpStrategy(MarketMakingStrategy):
    def __init__(self, symbol: str, limit: int) -> None:
        super().__init__(symbol, limit)
        self.sma_window_size = 15
        self.mid_price_history: deque[float] = deque(maxlen=self.sma_window_size)
        logger.print(f"KelpStrategy Initialized. SMA Window: {self.sma_window_size}")

    def get_true_value(self, state: TradingState) -> int | None:
        order_depth = state.order_depths.get(self.symbol)
        if not order_depth or not order_depth.buy_orders or not order_depth.sell_orders:
            return None
        best_ask = min(order_depth.sell_orders.keys())
        best_bid = max(order_depth.buy_orders.keys())
        if best_ask <= best_bid:
            return None
        current_mid_price = (best_ask + best_bid) / 2
        self.mid_price_history.append(current_mid_price)
        if len(self.mid_price_history) < max(5, self.sma_window_size // 2):
            return None
        sma_value = sum(self.mid_price_history) / len(self.mid_price_history)
        return int(round(sma_value))

    def save(self) -> JSON:
        return {
            "window": list(self.window),
            "mid_price_history": list(self.mid_price_history),
        }

    def load(self, data: JSON) -> None:
        maxlen_win = self.window.maxlen if hasattr(self.window, "maxlen") else 10
        if (
            isinstance(data, dict)
            and "window" in data
            and isinstance(data["window"], list)
        ):
            valid_window_data = [
                item for item in data["window"] if isinstance(item, bool)
            ]
            self.window = deque(valid_window_data, maxlen=maxlen_win)
        else:
            self.window = deque(maxlen=maxlen_win)
        maxlen_hist = (
            self.mid_price_history.maxlen
            if hasattr(self.mid_price_history, "maxlen")
            else self.sma_window_size
        )
        if (
            isinstance(data, dict)
            and "mid_price_history" in data
            and isinstance(data["mid_price_history"], list)
        ):
            valid_price_data = [
                item
                for item in data["mid_price_history"]
                if isinstance(item, (int, float))
            ]
            self.mid_price_history = deque(valid_price_data, maxlen=maxlen_hist)
        else:
            self.mid_price_history = deque(maxlen=maxlen_hist)


class SquidInkStrategy(MarketMakingStrategy):
    def __init__(self, symbol: str, limit: int) -> None:
        super().__init__(symbol, limit)
        self.sma_window_size = 20
        self.mid_price_history: deque[float] = deque(maxlen=self.sma_window_size)
        logger.print(
            f"SquidInkStrategy Initialized. SMA Window: {self.sma_window_size}"
        )

    def get_true_value(
        self, state: TradingState
    ) -> int | None:  # Using SMA logic like Kelp
        order_depth = state.order_depths.get(self.symbol)
        if not order_depth or not order_depth.buy_orders or not order_depth.sell_orders:
            return None
        best_ask = min(order_depth.sell_orders.keys())
        best_bid = max(order_depth.buy_orders.keys())
        if best_ask <= best_bid:
            return None
        current_mid_price = (best_ask + best_bid) / 2
        self.mid_price_history.append(current_mid_price)
        if len(self.mid_price_history) < max(5, self.sma_window_size // 2):
            return None
        sma_value = sum(self.mid_price_history) / len(self.mid_price_history)
        return int(round(sma_value))

    def save(self) -> JSON:
        return {
            "window": list(self.window),
            "mid_price_history": list(self.mid_price_history),
        }

    def load(self, data: JSON) -> None:  # Same load logic as Kelp
        maxlen_win = self.window.maxlen if hasattr(self.window, "maxlen") else 10
        if (
            isinstance(data, dict)
            and "window" in data
            and isinstance(data["window"], list)
        ):
            valid_window_data = [
                item for item in data["window"] if isinstance(item, bool)
            ]
            self.window = deque(valid_window_data, maxlen=maxlen_win)
        else:
            self.window = deque(maxlen=maxlen_win)
        maxlen_hist = (
            self.mid_price_history.maxlen
            if hasattr(self.mid_price_history, "maxlen")
            else self.sma_window_size
        )
        if (
            isinstance(data, dict)
            and "mid_price_history" in data
            and isinstance(data["mid_price_history"], list)
        ):
            valid_price_data = [
                item
                for item in data["mid_price_history"]
                if isinstance(item, (int, float))
            ]
            self.mid_price_history = deque(valid_price_data, maxlen=maxlen_hist)
        else:
            self.mid_price_history = deque(maxlen=maxlen_hist)


class CroissantStrategy(MarketMakingStrategy):
    def __init__(self, symbol: str, limit: int) -> None:
        super().__init__(symbol, limit)
        self.sma_window_size = 20
        self.reversion_strength = 0.4
        self.mid_price_history: deque[float] = deque(maxlen=self.sma_window_size)
        logger.print(
            f"CroissantStrategy Initialized. SMA Win: {self.sma_window_size}, Rev Str: {self.reversion_strength}"
        )

    def get_true_value(self, state: TradingState) -> int | None:
        # Replicate mean reversion logic locally
        order_depth = state.order_depths.get(self.symbol)
        if not order_depth:
            return None
        # Need helper or copy logic for _get_best_bid_ask_mid
        best_bid = (
            max(order_depth.buy_orders.keys()) if order_depth.buy_orders else None
        )
        best_ask = (
            min(order_depth.sell_orders.keys()) if order_depth.sell_orders else None
        )
        current_mid_price = None
        if best_bid is not None and best_ask is not None and best_ask > best_bid:
            current_mid_price = (best_ask + best_bid) / 2.0

        if current_mid_price is None:
            return None
        self.mid_price_history.append(current_mid_price)
        min_points = max(5, self.sma_window_size // 2)
        if len(self.mid_price_history) < min_points:
            return None  # Return None if not enough history
        sma = sum(self.mid_price_history) / len(self.mid_price_history)
        deviation = current_mid_price - sma
        fair_value = current_mid_price - (deviation * self.reversion_strength)
        return int(round(fair_value))

    def save(self) -> JSON:
        return {
            "window": list(self.window),
            "mid_price_history": list(self.mid_price_history),
        }

    def load(self, data: JSON) -> None:
        maxlen_win = self.window.maxlen if hasattr(self.window, "maxlen") else 10
        if (
            isinstance(data, dict)
            and "window" in data
            and isinstance(data["window"], list)
        ):
            valid_window_data = [
                item for item in data["window"] if isinstance(item, bool)
            ]
            self.window = deque(valid_window_data, maxlen=maxlen_win)
        else:
            self.window = deque(maxlen=maxlen_win)
        maxlen_hist = (
            self.mid_price_history.maxlen
            if hasattr(self.mid_price_history, "maxlen")
            else self.sma_window_size
        )
        if (
            isinstance(data, dict)
            and "mid_price_history" in data
            and isinstance(data["mid_price_history"], list)
        ):
            valid_price_data = [
                item
                for item in data["mid_price_history"]
                if isinstance(item, (int, float))
            ]
            self.mid_price_history = deque(valid_price_data, maxlen=maxlen_hist)
        else:
            self.mid_price_history = deque(maxlen=maxlen_hist)


class JamStrategy(MarketMakingStrategy):
    def __init__(self, symbol: str, limit: int) -> None:
        super().__init__(symbol, limit)
        self.sma_window_size = 25
        self.reversion_strength = 0.35
        self.mid_price_history: deque[float] = deque(maxlen=self.sma_window_size)
        logger.print(
            f"JamStrategy Initialized. SMA Win: {self.sma_window_size}, Rev Str: {self.reversion_strength}"
        )

    def get_true_value(
        self, state: TradingState
    ) -> int | None:  # Uses mean reversion logic
        order_depth = state.order_depths.get(self.symbol)
        if not order_depth:
            return None
        best_bid = (
            max(order_depth.buy_orders.keys()) if order_depth.buy_orders else None
        )
        best_ask = (
            min(order_depth.sell_orders.keys()) if order_depth.sell_orders else None
        )
        current_mid_price = None
        if best_bid is not None and best_ask is not None and best_ask > best_bid:
            current_mid_price = (best_ask + best_bid) / 2.0

        if current_mid_price is None:
            return None
        self.mid_price_history.append(current_mid_price)
        min_points = max(5, self.sma_window_size // 2)
        if len(self.mid_price_history) < min_points:
            return None  # Return None if not enough history
        sma = sum(self.mid_price_history) / len(self.mid_price_history)
        deviation = current_mid_price - sma
        fair_value = current_mid_price - (deviation * self.reversion_strength)
        return int(round(fair_value))

    def save(self) -> JSON:
        return {
            "window": list(self.window),
            "mid_price_history": list(self.mid_price_history),
        }

    def load(self, data: JSON) -> None:
        maxlen_win = self.window.maxlen if hasattr(self.window, "maxlen") else 10
        if (
            isinstance(data, dict)
            and "window" in data
            and isinstance(data["window"], list)
        ):
            valid_window_data = [
                item for item in data["window"] if isinstance(item, bool)
            ]
            self.window = deque(valid_window_data, maxlen=maxlen_win)
        else:
            self.window = deque(maxlen=maxlen_win)
        maxlen_hist = (
            self.mid_price_history.maxlen
            if hasattr(self.mid_price_history, "maxlen")
            else self.sma_window_size
        )
        if (
            isinstance(data, dict)
            and "mid_price_history" in data
            and isinstance(data["mid_price_history"], list)
        ):
            valid_price_data = [
                item
                for item in data["mid_price_history"]
                if isinstance(item, (int, float))
            ]
            self.mid_price_history = deque(valid_price_data, maxlen=maxlen_hist)
        else:
            self.mid_price_history = deque(maxlen=maxlen_hist)


class DjembeStrategy(MarketMakingStrategy):
    def __init__(self, symbol: str, limit: int) -> None:
        super().__init__(symbol, limit)
        self.sma_window_size = 10
        self.mid_price_history: deque[float] = deque(maxlen=self.sma_window_size)
        logger.print(f"DjembeStrategy Initialized. SMA Window: {self.sma_window_size}")

    def get_true_value(self, state: TradingState) -> int | None:  # Uses SMA logic
        order_depth = state.order_depths.get(self.symbol)
        if not order_depth or not order_depth.buy_orders or not order_depth.sell_orders:
            return None
        best_ask = min(order_depth.sell_orders.keys())
        best_bid = max(order_depth.buy_orders.keys())
        if best_ask <= best_bid:
            return None
        current_mid_price = (best_ask + best_bid) / 2
        self.mid_price_history.append(current_mid_price)
        # Use stricter min history check for shorter window
        if len(self.mid_price_history) < max(3, self.sma_window_size // 2):
            return None
        sma_value = sum(self.mid_price_history) / len(self.mid_price_history)
        return int(round(sma_value))

    def save(self) -> JSON:
        return {
            "window": list(self.window),
            "mid_price_history": list(self.mid_price_history),
        }

    def load(self, data: JSON) -> None:
        maxlen_win = self.window.maxlen if hasattr(self.window, "maxlen") else 10
        if (
            isinstance(data, dict)
            and "window" in data
            and isinstance(data["window"], list)
        ):
            valid_window_data = [
                item for item in data["window"] if isinstance(item, bool)
            ]
            self.window = deque(valid_window_data, maxlen=maxlen_win)
        else:
            self.window = deque(maxlen=maxlen_win)
        maxlen_hist = (
            self.mid_price_history.maxlen
            if hasattr(self.mid_price_history, "maxlen")
            else self.sma_window_size
        )
        if (
            isinstance(data, dict)
            and "mid_price_history" in data
            and isinstance(data["mid_price_history"], list)
        ):
            valid_price_data = [
                item
                for item in data["mid_price_history"]
                if isinstance(item, (int, float))
            ]
            self.mid_price_history = deque(valid_price_data, maxlen=maxlen_hist)
        else:
            self.mid_price_history = deque(maxlen=maxlen_hist)


# --- Basket Spread Trading Strategy ---
class BasketSpreadTradingStrategy(Strategy):
    def __init__(
        self,
        symbol: str,
        limit: int,
        components: Dict[str, int],
        window: int,
        entry_std: float,
        exit_std: float,
    ):
        super().__init__(symbol, limit)
        self.components = components
        self.spread_history: deque[float] = deque(maxlen=window)
        self.entry_threshold_std_dev = entry_std
        self.exit_threshold_std_dev = exit_std
        logger.print(
            f"BasketSpreadStrategy Initialized for {symbol}. Window: {window}, Entry: {entry_std}*std, Exit: {exit_std}*std"
        )

    # Needs access to _get_component_mid_price, maybe pass Trader instance or make static?
    # Making it static requires passing state.
    @staticmethod
    def _get_component_mid_price(
        state: TradingState, component_symbol: str
    ) -> float | None:
        comp_depth = state.order_depths.get(component_symbol)
        if not comp_depth or not comp_depth.buy_orders or not comp_depth.sell_orders:
            return None
        try:
            # Attempt to find the lowest ask price and highest bid price
            comp_best_ask = min(comp_depth.sell_orders.keys())
            comp_best_bid = max(comp_depth.buy_orders.keys())

            # Check if the market spread is valid (ask > bid)
            if comp_best_ask > comp_best_bid:
                # If valid, calculate and return the mid-price
                return (comp_best_ask + comp_best_bid) / 2.0
            else:
                # If spread is zero or negative (crossed book), mid-price is invalid
                return None
        except ValueError:
            # If min() or max() fails (e.g., buy_orders or sell_orders is empty),
            # return None because we can't calculate the mid-price.
            return None

    def _calculate_replication_price(self, state: TradingState) -> float | None:
        replication_price = 0.0
        for comp_sym, comp_qty in self.components.items():
            # Call static method
            mid_price = BasketSpreadTradingStrategy._get_component_mid_price(
                state, comp_sym
            )
            if mid_price is None:
                return None
                replication_price += mid_price * comp_qty
        return replication_price

    def act(self, state: TradingState) -> None:
        position = state.position.get(self.symbol, 0)
        allowed_buy = self.limit - position
        allowed_sell = self.limit + position
        # Call static method for basket mid price
        basket_best_bid, basket_best_ask, basket_mid_price = (
            Trader._get_best_bid_ask_mid(state, self.symbol)
        )

        replication_price = self._calculate_replication_price(state)
        if basket_mid_price is None or replication_price is None:
            return
        current_spread = basket_mid_price - replication_price
        self.spread_history.append(current_spread)
        min_history = self.spread_history.maxlen // 2
        if len(self.spread_history) < min_history:
            return
        spread_mean = statistics.mean(self.spread_history)
        spread_stdev = (
            statistics.stdev(self.spread_history)
            if len(self.spread_history) >= 2
            else 0
        )
        if spread_stdev < 1e-6:
            return  # Avoid trading if spread is flat
        upper_entry_band = spread_mean + self.entry_threshold_std_dev * spread_stdev
        lower_entry_band = spread_mean - self.entry_threshold_std_dev * spread_stdev
        upper_exit_band = spread_mean + self.exit_threshold_std_dev * spread_stdev
        lower_exit_band = spread_mean - self.exit_threshold_std_dev * spread_stdev

        basket_depth = state.order_depths.get(
            self.symbol
        )  # Already checked essentially

        if current_spread > upper_entry_band and allowed_sell > 0:
            if basket_best_bid is not None:  # Check if best bid exists
                volume = abs(basket_depth.buy_orders[basket_best_bid])
                qty_to_sell = min(volume, allowed_sell)
                self.sell(basket_best_bid, qty_to_sell)
                # logger.print(f"SPREAD SELL ENTRY {self.symbol}: {qty_to_sell} @ {basket_best_bid} (Spr={current_spread:.2f}, Upr={upper_entry_band:.2f})")
        elif current_spread < lower_entry_band and allowed_buy > 0:
            if basket_best_ask is not None:  # Check if best ask exists
                volume = abs(basket_depth.sell_orders[basket_best_ask])
                qty_to_buy = min(volume, allowed_buy)
                self.buy(basket_best_ask, qty_to_buy)
                # logger.print(f"SPREAD BUY ENTRY {self.symbol}: {qty_to_buy} @ {basket_best_ask} (Spr={current_spread:.2f}, Lwr={lower_entry_band:.2f})")
        elif position < 0 and current_spread <= upper_exit_band:
            if allowed_buy > 0 and basket_best_ask is not None:
                volume = abs(basket_depth.sell_orders[basket_best_ask])
                qty_to_buy = min(volume, abs(position), allowed_buy)
                self.buy(basket_best_ask, qty_to_buy)
                # logger.print(f"SPREAD SHORT EXIT {self.symbol}: {qty_to_buy} @ {basket_best_ask} (Spr={current_spread:.2f}, UprX={upper_exit_band:.2f})")
        elif position > 0 and current_spread >= lower_exit_band:
            if allowed_sell > 0 and basket_best_bid is not None:
                volume = abs(basket_depth.buy_orders[basket_best_bid])
                qty_to_sell = min(volume, abs(position), allowed_sell)
                self.sell(basket_best_bid, qty_to_sell)
                # logger.print(f"SPREAD LONG EXIT {self.symbol}: {qty_to_sell} @ {best_bid} (Spr={current_spread:.2f}, LwrX={lower_exit_band:.2f})")

    def save(self) -> JSON:
        return {"spread_history": list(self.spread_history)}

    def load(self, data: JSON) -> None:
        maxlen = (
            self.spread_history.maxlen
            if hasattr(self.spread_history, "maxlen")
            else 100
        )
        if (
            isinstance(data, dict)
            and "spread_history" in data
            and isinstance(data["spread_history"], list)
        ):
            valid_data = [
                item
                for item in data["spread_history"]
                if isinstance(item, (int, float))
            ]
            self.spread_history = deque(valid_data, maxlen=maxlen)
        else:
            self.spread_history = deque(maxlen=maxlen)


# --- Main Trader Class ---
class Trader:
    def __init__(self) -> None:
        """Initializes strategies for all products."""
        limits = {
            "RAINFOREST_RESIN": 50,
            "KELP": 50,
            "SQUID_INK": 50,
            "CROISSANTS": 250,
            "JAMS": 350,
            "DJEMBES": 60,
            "PICNIC_BASKET1": 60,
            "PICNIC_BASKET2": 100,
        }
        self.strategies: Dict[str, Strategy] = {}
        for prod_config in [
            ProductData.RAINFOREST_RESIN,
            ProductData.KELP,
            ProductData.SQUID_INK,
            ProductData.CROISSANTS,
            ProductData.JAMS,
            ProductData.DJEMBES,
            ProductData.PICNIC_BASKET1,
            ProductData.PICNIC_BASKET2,
        ]:
            name = prod_config["name"]
            limit = limits[name]
            prod_type = prod_config.get("type", "standard")

            # Map product name to strategy class
            if name == "RAINFOREST_RESIN":
                self.strategies[name] = ResinStrategy(name, limit)
            elif name == "KELP":
                self.strategies[name] = KelpStrategy(name, limit)
            elif name == "SQUID_INK":
                self.strategies[name] = SquidInkStrategy(name, limit)
            elif name == "CROISSANTS":
                self.strategies[name] = CroissantStrategy(name, limit)
            elif name == "JAMS":
                self.strategies[name] = JamStrategy(name, limit)
            elif name == "DJEMBES":
                self.strategies[name] = DjembeStrategy(name, limit)
            elif prod_type == "basket_spread":
                self.strategies[name] = BasketSpreadTradingStrategy(
                    name,
                    limit,
                    prod_config["components"],
                    prod_config["spread_window"],
                    prod_config["entry_std_dev"],
                    prod_config["exit_std_dev"],
                )

        # Initialize trader_data structure based on strategies
        self.trader_data = {}  # Store state per strategy symbol
        for symbol, strategy in self.strategies.items():
            # Initialize state using strategy's save method (which returns None if no state)
            self.trader_data[symbol] = strategy.save()

        logger.print(
            "Trader Initialized with Strategies:", list(self.strategies.keys())
        )
        # logger.print("Initial Trader Data:", self.trader_data) # Can be very long

    # --- Helper Method ---
    # Made static as it doesn't use self
    @staticmethod
    def _get_best_bid_ask_mid(
        state: TradingState, product_name: str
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

    # Note: Fair value calculations are now within Strategy classes

    # --- Run Method (Simplified - delegates to strategies) ---
    def run(self, state: TradingState) -> tuple[dict[Symbol, list[Order]], int, str]:
        """Main entry point: loads state, runs strategies, saves state, flushes logs."""
        conversions = 0
        orders: Dict[str, list[Order]] = {}
        new_trader_data: Dict[str, JSON] = {}
        old_trader_data: Dict[str, JSON] = {}
        if state.traderData:
            try:
                old_trader_data = json.loads(state.traderData)
            except Exception as e:
                logger.print(f"ERROR loading traderData: {e}.")

        # Run strategies for all registered products
        for symbol, strategy in self.strategies.items():
            strategy_state = old_trader_data.get(symbol, None)
            # Load state into strategy instance
            if strategy_state is not None:
                try:
                    strategy.load(strategy_state)
                except Exception as e:
                    logger.print(f"ERROR loading state for {symbol}: {e}")

            # Run strategy logic only if market data exists
            if symbol in state.order_depths:
                try:
                    # Strategy's run method calls its act method and returns orders
                    orders[symbol] = strategy.run(state)
                except Exception as e:
                    logger.print(f"ERROR running strategy {symbol}: {e}")
                    orders[symbol] = []
            else:
                orders[symbol] = []  # Ensure empty list if no market data

            # Save state from the strategy instance
            try:
                new_trader_data[symbol] = strategy.save()
            except Exception as e:
                logger.print(f"ERROR saving state for {symbol}: {e}")
                new_trader_data[symbol] = None

        # Prepare outgoing trader data
        trader_data_out = "{}"
        try:
            trader_data_out = json.dumps(
                new_trader_data, separators=(",", ":"), cls=ProsperityEncoder
            )
        except Exception as e:
            logger.print(f"ERROR encoding traderData: {e}.")

        logger.flush(state, orders, conversions, trader_data_out)
        return orders, conversions, trader_data_out
