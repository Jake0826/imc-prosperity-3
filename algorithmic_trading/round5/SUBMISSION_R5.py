import numpy as np
from typing import Dict, List, Tuple
import json
from typing import Dict, List, Any, Optional, Tuple

# Removed TypeAlias for broader compatibility if needed
# from typing import TypeAlias
from collections import deque
import math
from statistics import NormalDist
import pandas as pd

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

            # Ensure output to stdout
            print(self.to_json(log_output_list), file=sys.stdout)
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
        "arb_threshold": 70,
    }
    # TODO i feel like the arb threshold should be lower for this basket since less components but 40
    # seems to work well
    PICNIC_BASKET2 = {
        "name": "PICNIC_BASKET2",
        "type": "basket",
        "pos_limit": 100,
        "components": {"CROISSANTS": 4, "JAMS": 2},
        "arb_threshold": 35,
    }

    VOLCANIC_ROCK_VOUCHER_9500 = {
        "name": "VOLCANIC_ROCK_VOUCHER_9500",
        "type": "option",
        "fair_value": None,
        "pos_limit": 200,
        "position_reduction_threshold": 1,
        "base_edge": 1,
        "extreme_edge": 2,
        "zero_edge": 0,
        #"position_threshold": 0.75,
        "max_order_size": 25,
        "expiry": 2 / 252,  # 5 days in trading days, 252 trading days in a year
    }
    VOLCANIC_ROCK_VOUCHER_9750 = {
        "name": "VOLCANIC_ROCK_VOUCHER_9750",
        "type": "option",
        "pos_limit": 200,
        "base_edge": 1,
        "extreme_edge": 2,
        "zero_edge": 0,
       #"position_threshold": 0.75,
        "max_order_size": 25,
        "position_reduction_threshold": 1,
        "fair_value": None,
        "expiry": 2 / 252,
    }
    VOLCANIC_ROCK_VOUCHER_10000 = {
        "name": "VOLCANIC_ROCK_VOUCHER_10000",
        "type": "option",
        "fair_value": None,
        "pos_limit": 200,
        "position_reduction_threshold": 1,
        "base_edge": 1,
        "extreme_edge": 3,
        "zero_edge": 0,
       # "position_threshold": 0.75,
        "max_order_size": 25,
        "expiry": 2 / 252,
    }
    VOLCANIC_ROCK_VOUCHER_10250 = {
        "name": "VOLCANIC_ROCK_VOUCHER_10250",
        "type": "option",
        "fair_value": None,
        "pos_limit": 200,
        "position_reduction_threshold": 1,
        "base_edge": 1,
        "extreme_edge": 3,
        "zero_edge": 0,
        #"position_threshold": 0.75,
        "max_order_size": 25,
        "expiry": 2 / 252,
    }
    VOLCANIC_ROCK_VOUCHER_10500 = {
        "name": "VOLCANIC_ROCK_VOUCHER_10500",
        "type": "option",
        "fair_value": None,
        "pos_limit": 200,
        "position_reduction_threshold": 1,
        "base_edge": 1,
        "extreme_edge": 3,
        "zero_edge": 0,
        #"position_threshold": 0.75,
        "max_order_size": 25,
        "expiry": 2 / 252,
    }
    VOLCANIC_ROCK = {
        "name": "VOLCANIC_ROCK",
        "type": "VOLCANIC_ROCK",
        "pos_limit": 400,
        "expiry": 2 / 252,
    }

    MAGNIFICENT_MACARONS = {
        "name": "MAGNIFICENT_MACARONS",
        "type": "standard",
        "pos_limit": 75,
        "fair_value": None,
        "sma_window": 50,
        "fv_method": "mean_reversion",
        "reversion_strength": 0.96,
        "base_edge": 1,
        "extreme_edge": 2,
        "zero_edge": 0,
        "position_threshold": 0.7,
        "max_order_size": 5,
        "position_reduction_threshold": 0.8,
    }


class OptionsTrading:
    def __init__(self):
        self.default_iv = 0.16  # Starting IV
        self.iv_histories = {}  # {strike: deque} for each option's IV history
        self.current_ma_ivs = {}  # {strike: current_ma_iv} for each option
        self.underlying_price = None
        self.last_timestamp = None
        self.risk_free_rate = 0.0  # Set risk-free rate to 0 consistently

        # For volatility curve fitting
        # List of (moneyness, iv) pairs for curve fitting
        self.moneyness_iv_pairs = []
        self.max_curve_points = 35  # Maximum number of points to keep for curve fitting
        self.vol_curve_params = None  # Parameters for the fitted volatility curve
        # History of base IVs (at-the-money)
        self.base_iv_history = deque(maxlen=35)

        # For delta hedging
        self.option_positions = {}  # {strike: position}
        self.option_deltas = {}  # {strike: delta}
        self.underlying_position = 0  # Current position in VOLCANIC_ROCK

    def calculate_bs_price(
        self, St: float, K: float, TTE: float, r: float, vol: float
    ) -> float:
        """Calculate Black-Scholes price for a European call option"""
        # Always use our class-level risk-free rate
        r = self.risk_free_rate

        if vol <= 1e-6 or TTE <= 1e-6:
            return max(0.0, St - K)
        if St <= 0 or K <= 0:
            return None
        try:
            d1 = (math.log(St / K) + (r + 0.5 * vol * vol) * TTE) / (
                vol * math.sqrt(TTE)
            )
            d2 = d1 - vol * math.sqrt(TTE)
            return St * NormalDist().cdf(d1) - K * math.exp(
                -r * TTE
            ) * NormalDist().cdf(d2)
        except:
            return None

    def calculate_vega(
        self, St: float, K: float, TTE: float, r: float, vol: float
    ) -> float:
        """Calculate Black-Scholes Vega"""
        # Always use our class-level risk-free rate
        r = self.risk_free_rate

        if vol <= 1e-6 or TTE <= 1e-6 or St <= 0 or K <= 0:
            return 0.0
        try:
            d1 = (math.log(St / K) + (r + 0.5 * vol * vol) * TTE) / (
                vol * math.sqrt(TTE)
            )
            vega = St * NormalDist().pdf(d1) * math.sqrt(TTE)
            return vega
        except:
            return 0.0

    def calculate_iv(
        self,
        St: float,
        Vt: float,
        K: float,
        TTE: float,
        r: float = None,
        max_iter: int = 50,
        tol: float = 1e-3,
    ) -> float:
        """Calculate implied volatility using Newton-Raphson method"""
        # Always use our class-level risk-free rate
        r = self.risk_free_rate

        St, Vt, K, TTE = map(float, [St, Vt, K, TTE])
        min_price = max(0.0, St - K * math.exp(-r * TTE))
        if TTE <= 1e-6 or Vt < (min_price - tol):
            return None
        vol = 0.5
        for _ in range(max_iter):
            price = self.calculate_bs_price(St, K, TTE, r, vol)
            vega = self.calculate_vega(St, K, TTE, r, vol)
            if price is None or vega < 1e-9:
                return None
            diff = price - Vt
            if abs(diff) < tol:
                return max(vol, 0.0)
            old_vol = vol
            vol -= diff / vega
            vol = max(1e-4, min(vol, 5.0))
            if abs(vol - old_vol) < (tol * 0.1):
                break
        return None

    def update_iv(self, strike: float, new_iv: float):
        """Update the IV history and calculate new moving average for specific strike"""
        if strike not in self.iv_histories:
            self.iv_histories[strike] = deque(maxlen=35)
            self.current_ma_ivs[strike] = self.default_iv

        self.iv_histories[strike].append(new_iv)
        if len(self.iv_histories[strike]) > 0:
            self.current_ma_ivs[strike] = sum(self.iv_histories[strike]) / len(
                self.iv_histories[strike]
            )
        else:
            self.current_ma_ivs[strike] = self.default_iv

    def get_ma_iv(self, strike: float) -> float:
        """Get moving average IV for specific strike"""
        return self.current_ma_ivs.get(strike, self.default_iv)

    def vol_curve_function(self, m, a, b, c):
        """Parabolic function for volatility curve: a + b*m + c*m^2"""
        return a + b * m + c * m**2

    def calculate_moneyness(self, S, K, TTE):
        """Calculate moneyness as per the hint: m_t = log(K/S)/sqrt(TTE)"""
        return math.log(K / S) / math.sqrt(TTE)

    def update_vol_curve(self, moneyness: float, iv: float):
        """Add a new point to the volatility curve data and refit the curve"""
        # Add new point
        self.moneyness_iv_pairs.append((moneyness, iv))

        # Keep only the most recent points
        if len(self.moneyness_iv_pairs) > self.max_curve_points:
            self.moneyness_iv_pairs.pop(0)

        # Fit curve if we have enough points
        if len(self.moneyness_iv_pairs) >= 3:
            try:
                # Convert to pandas DataFrame for easier manipulation
                df = pd.DataFrame(self.moneyness_iv_pairs,
                                  columns=["moneyness", "iv"])

                # Create polynomial features
                df["moneyness_squared"] = df["moneyness"] ** 2

                # Fit linear regression (equivalent to polynomial fit)
                X = df[["moneyness", "moneyness_squared"]]
                y = df["iv"]

                # Add constant term
                X = np.column_stack([np.ones(len(X)), X])

                # Solve normal equations
                beta = np.linalg.inv(X.T @ X) @ X.T @ y

                # Extract coefficients
                a, b, c = beta[0], beta[1], beta[2]
                self.vol_curve_params = (a, b, c)

                # Update base IV (at-the-money, m=0)
                base_iv = a  # a + b*0 + c*0^2 = a
                self.base_iv_history.append(base_iv)

                logger.print(
                    f"Fitted volatility curve: IV = {a:.4f} + {b:.4f}*m + {c:.4f}*m^2"
                )
                logger.print(f"Base IV (ATM): {base_iv:.4f}")
            except Exception as e:
                logger.print(f"Error fitting volatility curve: {e}")

    def get_iv_from_curve(self, moneyness):
        """Get implied volatility from the fitted curve for a given moneyness"""
        if self.vol_curve_params is not None:
            a, b, c = self.vol_curve_params
            return self.vol_curve_function(moneyness, a, b, c)
        return self.default_iv

    def get_current_base_iv(self):
        """Get the current base IV (at-the-money)"""
        if len(self.base_iv_history) > 0:
            return sum(self.base_iv_history) / len(self.base_iv_history)
        return self.default_iv

    def get_fair_value(
        self,
        state: TradingState,
        product_name: str,
        product_config: Dict,
        current_position: int,
    ) -> float:
        """Calculate fair value for an option using market-implied volatility and vol curve"""
        # Get underlying price using highest volume bid/ask
        if "VOLCANIC_ROCK" not in state.order_depths:
            return None

        underlying_depth = state.order_depths["VOLCANIC_ROCK"]
        if not underlying_depth.buy_orders or not underlying_depth.sell_orders:
            return None

        # Get highest volume bid/ask for underlying
        highest_vol_bid = max(underlying_depth.buy_orders.items(), key=lambda x: x[1])[
            0
        ]
        highest_vol_ask = min(underlying_depth.sell_orders.items(), key=lambda x: x[1])[
            0
        ]
        underlying_price = (highest_vol_bid + highest_vol_ask) / 2

        # Extract strike price from symbol
        try:
            strike = float(product_name.split("_")[-1])
        except:
            return None

        # Get voucher price using highest volume bid/ask
        voucher_depth = state.order_depths[product_name]
        if not voucher_depth.buy_orders or not voucher_depth.sell_orders:
            return None

        highest_vol_bid = max(
            voucher_depth.buy_orders.items(), key=lambda x: x[1])[0]
        highest_vol_ask = min(
            voucher_depth.sell_orders.items(), key=lambda x: x[1])[0]
        voucher_price = (highest_vol_bid + highest_vol_ask) / 2

        # Calculate time to expiry (5 trading days)
        T = product_config["expiry"]
        # First calculate implied volatility from market price
        iv = self.calculate_iv(underlying_price, voucher_price, strike, T)

        if iv is not None:
            # Calculate moneyness
            moneyness = self.calculate_moneyness(underlying_price, strike, T)

            # Update volatility curve with new data point
            self.update_vol_curve(moneyness, iv)

            # Update the rolling average IV for this specific strike
            self.update_iv(strike, iv)

            # Get the rolling average IV for this strike
            rolling_iv = self.get_ma_iv(strike)

            # Calculate fair value using rolling average IV as requested
            fair_value = self.calculate_bs_price(
                underlying_price, strike, T, self.risk_free_rate, rolling_iv
            )

            if fair_value is not None:
                curve_iv = self.get_iv_from_curve(moneyness)
                logger.print(f"Strike: {strike}, Moneyness: {moneyness:.4f}")
                logger.print(
                    f"Market Price: {voucher_price:.2f}, Fair Value: {fair_value:.2f}"
                )
                logger.print(
                    f"Market IV: {iv:.4f}, Rolling IV: {rolling_iv:.4f}, Curve IV: {curve_iv:.4f}"
                )
                return round(fair_value)

        return None

    def calculate_delta(self, St: float, K: float, TTE: float, vol: float) -> float:
        """Calculate the delta of a European call option using Black-Scholes formula"""
        if vol <= 1e-6 or TTE <= 1e-6 or St <= 0 or K <= 0:
            return 1.0 if St > K else 0.0

        try:
            d1 = (math.log(St / K) + (self.risk_free_rate + 0.5 * vol * vol) * TTE) / (
                vol * math.sqrt(TTE)
            )
            return NormalDist().cdf(d1)
        except:
            return None

    def update_option_positions(self, state: TradingState):
        """Update option positions from state"""
        self.option_positions = {}
        for product_name, position in state.position.items():
            if product_name.startswith("VOLCANIC_ROCK_VOUCHER_"):
                try:
                    strike = float(product_name.split("_")[-1])
                    self.option_positions[strike] = position
                except:
                    continue

        # Update underlying position
        self.underlying_position = state.position.get("VOLCANIC_ROCK", 0)

    def calculate_total_delta(self, state: TradingState, prod_conf: Dict) -> float:
        """Calculate total delta exposure across all options"""
        total_delta = 0.0

        # Get underlying price
        if "VOLCANIC_ROCK" not in state.order_depths:
            return 0.0

        underlying_depth = state.order_depths["VOLCANIC_ROCK"]
        if not underlying_depth.buy_orders or not underlying_depth.sell_orders:
            return 0.0

        # Get highest volume bid/ask for underlying
        highest_vol_bid = max(underlying_depth.buy_orders.items(), key=lambda x: x[1])[
            0
        ]
        highest_vol_ask = min(underlying_depth.sell_orders.items(), key=lambda x: x[1])[
            0
        ]
        underlying_price = (highest_vol_bid + highest_vol_ask) / 2

        # Calculate time to expiry
        T = prod_conf["expiry"]

        # Calculate delta for each option position
        for strike, position in self.option_positions.items():
            # Get IV for this strike
            iv = self.get_ma_iv(strike)
            if iv is None:
                continue

            # Calculate delta
            delta = self.calculate_delta(underlying_price, strike, T, iv)
            if delta is not None:
                # Add to total delta (position * delta)
                total_delta += position * delta

        return total_delta

    def delta_hedge(self, state: TradingState, prod_conf: Dict) -> List[Order]:
        """Generate orders to delta hedge the options portfolio"""
        orders = []

        # Update positions
        self.update_option_positions(state)

        # Calculate total delta exposure
        total_delta = self.calculate_total_delta(state, prod_conf)

        # Calculate target underlying position (negative of total delta)
        target_position = -round(total_delta)

        # Calculate position difference
        position_diff = target_position - self.underlying_position

        if position_diff == 0:
            return orders

        # Get order book
        if "VOLCANIC_ROCK" not in state.order_depths:
            return orders

        order_depth = state.order_depths["VOLCANIC_ROCK"]

        # Take orders to reach target position
        if position_diff > 0:  # Need to buy
            # Sort sell orders by price (ascending)
            sell_orders = sorted(order_depth.sell_orders.items())
            for price, volume in sell_orders:
                if position_diff <= 0:
                    break
                volume = abs(volume)  # Make sure volume is positive
                quantity = min(position_diff, volume)
                orders.append(Order("VOLCANIC_ROCK", price, quantity))
                position_diff -= quantity

        else:  # Need to sell
            # Sort buy orders by price (descending)
            buy_orders = sorted(order_depth.buy_orders.items(), reverse=True)
            for price, volume in buy_orders:
                if position_diff >= 0:
                    break
                quantity = min(abs(position_diff), volume)
                orders.append(Order("VOLCANIC_ROCK", price, -quantity))
                position_diff += quantity

        logger.print(
            f"Delta Hedge: Total Delta={total_delta:.2f}, Current Position={self.underlying_position}, Target={target_position}, Orders={len(orders)}"
        )
        return orders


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
            # Good of baskets need to go after bsket due to the fact that i dont know how to code
            ProductData.CROISSANTS,
            ProductData.JAMS,
            ProductData.DJEMBES,  # trding DJEMBES is negative EV rn now, just ignore it
            ProductData.VOLCANIC_ROCK_VOUCHER_9500,
            ProductData.VOLCANIC_ROCK_VOUCHER_9750,
            ProductData.VOLCANIC_ROCK_VOUCHER_10000,
            ProductData.VOLCANIC_ROCK_VOUCHER_10250,
            ProductData.VOLCANIC_ROCK_VOUCHER_10500,
            # ProductData.VOLCANIC_ROCK,  # DO NOT TRADE
            # ProductData.MAGNIFICENT_MACARONS,
        ]
        self.trader_data = {
            "sma_history": {},
            "wma_history": {},
            "squid_ink_history": [],
        }
        self.resin_window = deque(maxlen=10)
        self.kelp_window = deque(maxlen=10)
        self.volcanic_9500_window = deque(maxlen=10)
        self.volcanic_9750_window = deque(maxlen=10)
        self.volcanic_10000_window = deque(maxlen=10)
        self.volcanic_10250_window = deque(maxlen=10)
        self.volcanic_10500_window = deque(maxlen=10)
        self.options_trading = OptionsTrading()  # Initialize options trading
        self.macaron_CSI = 55  # your critical sunlight index (tune me!)
        self.macaron_low_sun_thresh = (
            3  # # consecutive periods below CSI before "trend" kicks in
        )
        self.macaron_low_sun_count = 0  # running counter
        self.pending_conversions = 0
        self.sugar_window = 20
        self.sugar_trend_thresh = 2.0
        self.sugar_alpha = 0.5
        self.sugar_hist = deque(maxlen=self.sugar_window)
        self.prev_macaron_mid = None

        # For magnificent macarons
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
            if not hasattr(self, "resin_window"):
                window = deque(maxlen=10)
            else:
                window = self.resin_window
        elif product_name == ProductData.KELP["name"]:
            if not hasattr(self, "kelp_window"):
                window = deque(maxlen=10)
            else:
                window = self.kelp_window
        elif product_name == ProductData.VOLCANIC_ROCK_VOUCHER_9500["name"]:
            window = self.volcanic_9500_window
        elif product_name == ProductData.VOLCANIC_ROCK_VOUCHER_9750["name"]:
            window = self.volcanic_9750_window
        elif product_name == ProductData.VOLCANIC_ROCK_VOUCHER_10000["name"]:
            window = self.volcanic_10000_window
        elif product_name == ProductData.VOLCANIC_ROCK_VOUCHER_10250["name"]:
            window = self.volcanic_10250_window

        else:
            return orders, current_position

        # Update position tracking window
        window.append(abs(current_position) >= position_limit * 0.95)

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
                        Order(product_name, target_buy_price, to_buy_capacity)
                    )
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
                        Order(product_name, target_sell_price, -to_sell_capacity)
                    )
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
        print()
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

    def _get_highest_volume_bid_ask(
        self, state: TradingState, symbol: str
    ) -> Tuple[Optional[float], Optional[float]]:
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
            state, product_config)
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
            "pos_limit": 60,
        }
        basket2_config = {
            "name": "PICNIC_BASKET2",
            "components": {"CROISSANTS": 4, "JAMS": 2},
            "pos_limit": 100,
        }

        # Component position limits
        component_limits = {"CROISSANTS": 250, "JAMS": 350, "DJEMBES": 60}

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
            "DJEMBES": djembes_pos,
        }

        # Calculate position differences
        position_diffs = {}
        for comp, need in total_component_needs.items():
            current_pos = component_positions[comp]
            pos_limit = component_limits[comp]

            # Calculate how much we can actually adjust
            if need > 0:  # Need to buy
                # Can't buy more than remaining position limit
                max_adjust = pos_limit - current_pos
                position_diffs[comp] = min(need, max_adjust)
            else:  # Need to sell
                # Can't sell more than what we have (plus allowed short)
                max_adjust = current_pos + pos_limit  # How much we can sell in total
                # Negative values represent selling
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
                    # Use actual price, not price+1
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
                    # Use actual price, not price-1
                    orders.append(Order(comp, int(price), -qty_to_sell))
                    remaining_qty -= qty_to_sell

        return orders, current_position

    def handle_magnificent_macarons(
        self,
        state: TradingState,
        product_name: str,
        product_config: Dict,
        current_pos: int,
    ) -> List[Order]:
        """Two‑regime logic for MAGNIFICENT_MACARONS with sugar‐tilt."""
        orders: List[Order] = []

        # 1) grab sugar price and update sugar‐SMA
        sugar = None
        if state.observations and state.observations.plainValueObservations:
            sugar = state.observations.plainValueObservations.get(
                "SUGAR", None)
        if sugar is not None:
            self.sugar_hist.append(sugar)
        sugar_sma = (
            sum(self.sugar_hist) / len(self.sugar_hist)
            if self.sugar_hist
            else sugar or 0.0
        )
        sugar_dev = (sugar - sugar_sma) if sugar is not None else 0.0

        # 2) grab conversion observation & sunlight
        conv_obs = None
        if state.observations and state.observations.conversionObservations:
            conv_obs = state.observations.conversionObservations.get(
                product_name)
        sunlight = (
            conv_obs.sunlightIndex
            if conv_obs and hasattr(conv_obs, "sunlightIndex")
            else None
        )

        # 3) update low‑sun streak
        if sunlight is not None and sunlight < self.macaron_CSI:
            self.macaron_low_sun_count += 1
        else:
            self.macaron_low_sun_count = 0

        depth = state.order_depths.get(product_name)

        # 4a) low‑sun + sugar‐momentum regime → convert & flip
        if (
            self.macaron_low_sun_count >= self.macaron_low_sun_thresh
            and sugar_dev > self.sugar_trend_thresh
            and conv_obs
            and depth
            and depth.buy_orders
        ):
            cost = conv_obs.askPrice + conv_obs.transportFees + conv_obs.importTariff
            best_bid = max(depth.buy_orders.keys())
            if best_bid > cost:
                cap = min(
                    product_config.get("conversion_limit", 10),
                    product_config["pos_limit"] - current_pos,
                )
                if cap > 0:
                    self.pending_conversions += cap
                    orders.append(Order(product_name, best_bid, -cap))
                    current_pos += cap

        # 4b) high‑sun regime: split sugar‐momentum vs sugar‐tilted mean‑reversion
        else:
            if depth and depth.buy_orders and depth.sell_orders:
                best_bid = max(depth.buy_orders.keys())
                best_ask = min(depth.sell_orders.keys())
                mid = (best_bid + best_ask) / 2

                # (i) sugar‐driven momentum
                if (
                    self.prev_macaron_mid is not None
                    and sugar_dev > self.sugar_trend_thresh
                ):
                    qty = product_config.get("max_order_size", 1)
                    if mid > self.prev_macaron_mid:
                        orders.append(Order(product_name, mid, qty))
                    elif mid < self.prev_macaron_mid:
                        orders.append(Order(product_name, mid, -qty))

                # (ii) otherwise mean‑revert + market make, tilted by sugar_dev
                else:
                    fv = self.calculate_mean_reversion_fair_value(
                        state,
                        product_name,
                        product_config["sma_window"],
                        product_config["reversion_strength"],
                    )
                    if fv is not None:
                        fv_tilted = fv + self.sugar_alpha * sugar_dev
                        product_config["fair_value"] = int(round(fv_tilted))
                        take, pos_after = self.market_take(
                            state, product_name, product_config, current_pos
                        )
                        orders.extend(take)
                        make = self.market_make(
                            product_name, product_config, pos_after)
                        orders.extend(make)

                # remember for next tick
                self.prev_macaron_mid = mid

        return orders

    def run(self, state: TradingState) -> tuple[dict[Symbol, list[Order]], int, str]:
        """Main trading function called by the exchange"""
        # logger.print(f"\n--- Timestamp: {state.timestamp} ---")

        # --- Load Trader State ---
        self.pending_conversions = 0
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
            fv_method = product_config.get("fv_method", "sma")

            if product_type == "standard":
                if product_name == ProductData.RAINFOREST_RESIN["name"]:
                    calculated_fv = product_config["fair_value"]
                elif product_name == ProductData.MAGNIFICENT_MACARONS["name"]:
                    current_pos = current_positions.get(product_name, 0)
                    result[product_name] = self.handle_magnificent_macarons(
                        state, product_name, product_config, current_pos
                    )
                    continue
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
                    if (
                        product_name == ProductData.RAINFOREST_RESIN["name"]
                        or product_name == ProductData.KELP["name"]
                    ):
                        new_orders = self.old_market_make(
                            state,
                            product_name,
                            product_config,
                            current_positions.get(product_name, 0),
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
            # product_type == "basket":
            elif (
                product_name == ProductData.PICNIC_BASKET2["name"]
                or product_name == ProductData.PICNIC_BASKET1["name"]
            ):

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

            # So right I check for JAM because the one loop does logic for all symbls inside the basket
            elif product_name == ProductData.DJEMBES["name"]:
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
                for order in arb_orders:
                    if order.symbol not in result:
                        result[order.symbol] = []
                    result[order.symbol].append(order)

                # Add empty list for JAMS if no orders were generated
                if product_name not in result:
                    result[product_name] = []
            elif product_type == "option":
                # Handle option trading using IV mean reversion
                if product_name.startswith("VOLCANIC_ROCK_VOUCHER_"):
                    product_config["fair_value"] = self.options_trading.get_fair_value(
                        state, product_name, product_config, current_pos
                    )
                    if product_config["fair_value"] is not None:
                        # Use market_take for options instead of old_market_make
                        option_orders, pos_after_take = self.market_take(
                            state, product_name, product_config, current_pos
                        )
                        # print(option_orders)
                        product_orders.extend(option_orders)
                        make_orders = self.market_make(
                            product_name, product_config, pos_after_take
                        )
                        product_orders.extend(make_orders)
            elif product_type == "VOLCANIC_ROCK":
                # Generate delta hedging orders
                hedge_orders = self.options_trading.delta_hedge(
                    state, prod_conf)
                product_orders.extend(hedge_orders)

            if product_name != ProductData.DJEMBES["name"]:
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

        # print(result)i
        conversions = self.pending_conversions

        logger.flush(state, result, conversions, trader_data_out)

        return result, conversions, trader_data_out
