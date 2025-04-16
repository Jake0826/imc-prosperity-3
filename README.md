import json
from typing import Dict, List, Any, Optional, Tuple
from abc import abstractmethod
from collections import deque
import math
import statistics

# Assuming datamodel classes are imported or defined globally

from datamodel import (
Listing, Observation, Order, OrderDepth, ProsperityEncoder, Symbol, Trade,
TradingState, Time, Product, Position, UserId, ObservationValue
)

JSON = Any # Use Any for broader compatibility

# --- Black-Scholes Placeholder Functions ---

# IMPORTANT: These are placeholders based on formulas.

# You NEED to implement functional versions, especially norm_cdf and a root-finding method for IV.

# Consider using approximations or numerical methods suitable for the platform constraints.

def norm_cdf(x):
"""Placeholder: Cumulative Distribution Function for Normal Distribution.""" # Using math.erf approximation
return (1.0 + math.erf(x / math.sqrt(2.0))) / 2.0

def norm_pdf(x):
"""Placeholder: Probability Density Function for Normal Distribution."""
return math.exp(-x*x/2.0) / math.sqrt(2.0 * math.pi)

def calculate_bs_price(St, K, TTE, r, vol):
"""Placeholder: Black-Scholes Option Pricing (Call Option).""" # Ensure inputs are floats for calculations
St, K, TTE, r, vol = map(float, [St, K, TTE, r, vol])

    if vol <= 1e-6 or TTE <= 1e-6: # Check for near-zero vol or TTE
        # Option price is intrinsic value if expired or vol is zero
        return max(0.0, St - K) # Intrinsic value of a call

    # Handle potential domain errors for log and sqrt
    if St <= 0 or K <= 0:
        # logger.print(f"WARN: Invalid St ({St}) or K ({K}) for BS price calculation.")
        return None # Cannot calculate with non-positive S or K

    try:
        d1 = (math.log(St / K) + (r + 0.5 * vol**2) * TTE) / (vol * math.sqrt(TTE))
        d2 = d1 - vol * math.sqrt(TTE)
        price = (St * norm_cdf(d1) - K * math.exp(-r * TTE) * norm_cdf(d2))
        return price
    except (ValueError, OverflowError, TypeError) as e:
        # logger.print(f"WARN: BS Price calculation error: {e} for S={St},K={K},T={TTE},v={vol}")
        return None # Indicate failure

def calculate_vega(St, K, TTE, r, vol):
"""Placeholder: Black-Scholes Vega.""" # Ensure inputs are floats
St, K, TTE, r, vol = map(float, [St, K, TTE, r, vol])

    if vol <= 1e-6 or TTE <= 1e-6: return 0.0

    # Handle potential domain errors
    if St <= 0 or K <= 0: return 0.0

    try:
        d1 = (math.log(St / K) + (r + 0.5 * vol**2) * TTE) / (vol * math.sqrt(TTE))
        vega = St * norm_pdf(d1) * math.sqrt(TTE)
        return vega
    except (ValueError, OverflowError, TypeError):
        return 0.0 # Or None

def calculate_iv(St, Vt, K, TTE, r=0, max_iterations=50, tolerance=1e-3):
"""Placeholder: Black-Scholes Implied Volatility (using Newton-Raphson).""" # Ensure inputs are floats
St, Vt, K, TTE, r = map(float, [St, Vt, K, TTE, r])

    # Check for expired option or price below intrinsic value
    min_price = max(0.0, St - K * math.exp(-r * TTE))
    if TTE <= 1e-6: return None # Expired
    if Vt < min_price - tolerance: # Allow for slight tolerance
        # logger.print(f"WARN: Option price {Vt:.2f} below intrinsic {min_price:.2f} for S={St}, K={K}. Cannot calc IV.")
        return None

    vol = 0.5 # Initial guess

    for _ in range(max_iterations):
        price = calculate_bs_price(St, K, TTE, r, vol)
        vega = calculate_vega(St, K, TTE, r, vol)

        if price is None or vega is None: return None # Calculation failed
        if vega < 1e-8: return None # Avoid division by zero / unstable results

        diff = price - Vt
        if abs(diff) < tolerance:
            return max(0.0, vol) # Ensure IV is non-negative

        vol = vol - diff / vega
        # Basic bounds check
        if vol <= 0: vol = tolerance # Reset to small positive

    # logger.print(f"WARN: IV calculation did not converge for S={St}, V={Vt}, K={K}, T={TTE}")
    return None # Did not converge

# --- Logger Class ---

class Logger: # (Unchanged)
def **init**(self) -> None: self.logs = ""; self.max_log_length = 3750
def print(self, _objects: Any, sep: str = " ", end: str = "\n") -> None: self.logs += sep.join(map(str, objects)) + end
def flush(self, state: TradingState, orders: dict[Symbol, list[Order]], conversions: int, trader_data: str) -> None:
try:
compressed_state_no_trader_data = self.compress_state(state, "")
base_length = len(self.to_json([ compressed_state_no_trader_data, self.compress_orders(orders), conversions, "", "", ]))
max_item_length = max(0, (self.max_log_length - base_length) // 3)
log_output_list = [ self.compress_state(state, self.truncate(state.traderData, max_item_length)), self.compress_orders(orders), conversions, self.truncate(trader_data, max_item_length), self.truncate(self.logs, max_item_length), ]
import sys; print(self.to_json(log_output_list), file=sys.stdout)
except Exception as e: print(f"ERROR in logger.flush: {e}"); print(f"Fallback Log: State TS={getattr(state, 'timestamp', 'N/A')}, Orders Keys={list(orders.keys()) if orders else 'N/A'}, Conversions={conversions}, TraderData Len={len(trader_data)}, Logs Len={len(self.logs)}")
self.logs = ""
def compress_state(self, state: TradingState, trader_data: str) -> list[Any]:
ts = getattr(state, 'timestamp', None); listings = getattr(state, 'listings', {}); order_depths = getattr(state, 'order_depths', {}); own_trades = getattr(state, 'own_trades', {}); market_trades = getattr(state, 'market_trades', {}); position = getattr(state, 'position', {}); observations = getattr(state, 'observations', None)
obs_data = self.compress_observations(observations) if observations else [{}, {}]
return [ts, trader_data, self.compress_listings(listings), self.compress_order_depths(order_depths), self.compress_trades(own_trades), self.compress_trades(market_trades), position, obs_data]
def compress_listings(self, listings: dict[Symbol, Listing]) -> list[list[Any]]:
compressed = [];
if listings:
for listing in listings.values(): symbol = getattr(listing, 'symbol', None); product = getattr(listing, 'product', None); denomination = getattr(listing, 'denomination', None); compressed.append([symbol, product, denomination])
return compressed
def compress_order_depths(self, order_depths: dict[Symbol, OrderDepth]) -> dict[Symbol, list[Any]]:
compressed = {};
if order_depths:
for symbol, order_depth in order_depths.items(): buy_orders = getattr(order_depth, 'buy_orders', {}); sell_orders = getattr(order_depth, 'sell_orders', {}); compressed[symbol] = [buy_orders, sell_orders]
return compressed
def compress_trades(self, trades: dict[Symbol, list[Trade]]) -> list[list[Any]]:
compressed = [];
if trades:
for arr in trades.values():
for trade in arr: symbol = getattr(trade, 'symbol', None); price = getattr(trade, 'price', None); quantity = getattr(trade, 'quantity', None); buyer = getattr(trade, 'buyer', None); seller = getattr(trade, 'seller', None); timestamp = getattr(trade, 'timestamp', None); compressed.append([symbol, price, quantity, buyer, seller, timestamp])
return compressed
def compress_observations(self, observations: Observation) -> list[Any]:
plain_obs = getattr(observations, 'plainValueObservations', {})
conv_obs_compressed = {}
conversion_observations = getattr(observations, 'conversionObservations', {})
if conversion_observations:
for product, observation in conversion_observations.items():
if observation: conv_obs_compressed[product] = [ getattr(observation, 'bidPrice', None), getattr(observation, 'askPrice', None), getattr(observation, 'transportFees', None), getattr(observation, 'exportTariff', None), getattr(observation, 'importTariff', None), ]
else: conv_obs_compressed[product] = [None] _ 5
return [plain_obs, conv_obs_compressed]
def compress_orders(self, orders: dict[Symbol, list[Order]]) -> list[list[Any]]:
compressed = [];
if orders:
for arr in orders.values():
for order in arr: symbol = getattr(order, 'symbol', None); price = getattr(order, 'price', None); quantity = getattr(order, 'quantity', None); compressed.append([symbol, price, quantity])
return compressed
def to_json(self, value: Any) -> str:
global logger;
try: return json.dumps(value, cls=ProsperityEncoder, separators=(",", ":"), default=str)
except Exception as e: print(f"WARN: Error in to_json: {e}"); return "{}"
def truncate(self, value: str, max_length: int) -> str:
if not isinstance(value, str):
try: value = str(value)
except Exception: return ""
if len(value) <= max_length: return value
if max_length < 3: return value[:max_length]
return value[: max_length - 3] + "..."

logger = Logger()
try: from datamodel import ProsperityEncoder
except ImportError:
class ProsperityEncoder(json.JSONEncoder):
def default(self, o):
if isinstance(o, deque): return list(o)
if hasattr(o, "**dict**"): return o.**dict**
try: return json.JSONEncoder.default(self, o)
except TypeError: return str(o)

# --- Product Configurations (Combined R1, R2, R3) ---

class ProductData:
"""Namespace for product configurations""" # R1 Products
RAINFOREST_RESIN = { 'name': "RAINFOREST_RESIN", 'type': 'standard', 'pos_limit': 50, 'fair_value': 9998, 'base_edge': 2, 'extreme_edge': 4, 'zero_edge': 0, 'position_threshold': 0.5, 'max_order_size': 15, 'position_reduction_threshold': 0.5 }
KELP = { 'name': "KELP", 'type': 'standard', 'pos_limit': 50, 'fair_value': None, 'sma_window': 15, 'fv_method': 'sma', 'base_edge': 1, 'extreme_edge': 3, 'zero_edge': 0, 'position_threshold': 0.5, 'max_order_size': 20, 'position_reduction_threshold': 0.6 }
SQUID_INK = { 'name': "SQUID_INK", 'type': 'standard', 'pos_limit': 50, 'fair_value': None, 'wma_weights': [4.52e-18, 7.789e-02, 9.221e-01], 'fv_method': 'wma', 'base_edge': 1, 'extreme_edge': 4, 'zero_edge': 0, 'position_threshold': 0.5, 'max_order_size': 15, 'position_reduction_threshold': 0.5, } # R2 Components
CROISSANTS = { 'name': "CROISSANTS", 'type': 'standard', 'pos_limit': 250, 'fair_value': None, 'sma_window': 20, 'fv_method': 'mean_reversion', 'reversion_strength': 0.4, 'base_edge': 1, 'extreme_edge': 2, 'zero_edge': 0, 'position_threshold': 0.7, 'max_order_size': 30, 'position_reduction_threshold': 0.8 }
JAMS = { 'name': "JAMS", 'type': 'standard', 'pos_limit': 350, 'fair_value': None, 'sma_window': 25, 'fv_method': 'mean_reversion', 'reversion_strength': 0.35, 'base_edge': 1, 'extreme_edge': 2, 'zero_edge': 0, 'position_threshold': 0.7, 'max_order_size': 40, 'position_reduction_threshold': 0.8 }
DJEMBES = { 'name': "DJEMBES", 'type': 'standard', 'pos_limit': 60, 'fair_value': None, 'sma_window': 10, 'fv_method': 'sma', 'base_edge': 1, 'extreme_edge': 3, 'zero_edge': 0, 'position_threshold': 0.5, 'max_order_size': 10, 'position_reduction_threshold': 0.6 } # R2 Baskets (Simple Arb)
PICNIC_BASKET1 = { 'name': "PICNIC_BASKET1", 'type': 'basket', 'pos_limit': 60, 'components': {"CROISSANTS": 6, "JAMS": 3, "DJEMBES": 1}, 'arb_threshold': 40 }
PICNIC_BASKET2 = { 'name': "PICNIC_BASKET2", 'type': 'basket', 'pos_limit': 100, 'components': {"CROISSANTS": 4, "JAMS": 2}, 'arb_threshold': 40 } # R3 Products
VOLCANIC_ROCK = { 'name': "VOLCANIC_ROCK", 'type': 'standard', 'pos_limit': 400, 'fair_value': None, 'sma_window': 10, 'fv_method': 'sma', 'base_edge': 2, 'extreme_edge': 4, 'zero_edge': 1, 'position_threshold': 0.5, 'max_order_size': 50, 'position_reduction_threshold': 0.7 }
VOLCANIC_ROCK_VOUCHER_9500 = { 'name': "VOLCANIC_ROCK_VOUCHER_9500", 'type': 'option', 'pos_limit': 200, 'strike': 9500, 'expiry_days': 7, 'option_threshold': 2.0, 'max_order_size': 20 } # Added max_order_size
VOLCANIC_ROCK_VOUCHER_9750 = { 'name': "VOLCANIC_ROCK_VOUCHER_9750", 'type': 'option', 'pos_limit': 200, 'strike': 9750, 'expiry_days': 7, 'option_threshold': 2.0, 'max_order_size': 20 }
VOLCANIC_ROCK_VOUCHER_10000 = { 'name': "VOLCANIC_ROCK_VOUCHER_10000", 'type': 'option', 'pos_limit': 200, 'strike': 10000, 'expiry_days': 7, 'option_threshold': 2.0, 'max_order_size': 20 }
VOLCANIC_ROCK_VOUCHER_10250 = { 'name': "VOLCANIC_ROCK_VOUCHER_10250", 'type': 'option', 'pos_limit': 200, 'strike': 10250, 'expiry_days': 7, 'option_threshold': 2.0, 'max_order_size': 20 }
VOLCANIC_ROCK_VOUCHER_10500 = { 'name': "VOLCANIC_ROCK_VOUCHER_10500", 'type': 'option', 'pos_limit': 200, 'strike': 10500, 'expiry_days': 7, 'option_threshold': 2.0, 'max_order_size': 20 }

# --- Trader Class ---

class Trader:
"""Main trading class implementing strategies based on product config"""

    def __init__(self):
        """Initialize the trader"""
        # Define ALL products to be traded or used in calculations
        self.products = [
            ProductData.RAINFOREST_RESIN, ProductData.KELP, ProductData.SQUID_INK,
            ProductData.CROISSANTS, ProductData.JAMS, ProductData.DJEMBES,
            ProductData.PICNIC_BASKET1, ProductData.PICNIC_BASKET2,
            ProductData.VOLCANIC_ROCK, # R3 Underlying
            ProductData.VOLCANIC_ROCK_VOUCHER_9500, ProductData.VOLCANIC_ROCK_VOUCHER_9750, # R3 Options
            ProductData.VOLCANIC_ROCK_VOUCHER_10000, ProductData.VOLCANIC_ROCK_VOUCHER_10250,
            ProductData.VOLCANIC_ROCK_VOUCHER_10500,
        ]
        # Initialize state storage
        self.trader_data = {"sma_history": {}, "wma_history": {}}
        for product_config in self.products:
            name = product_config["name"]
            if product_config.get("sma_window"): self.trader_data["sma_history"][name] = list()
            if product_config.get("wma_weights"): self.trader_data["wma_history"][name] = list()
        logger.print("Trader Initialized. Trading:", [p["name"] for p in self.products])

    # --- Helper Methods for Pricing ---
    def _get_best_bid_ask_mid(
        self, state: TradingState, product_name: str
    ) -> Tuple[Optional[int], Optional[int], Optional[float]]:
        order_depth = state.order_depths.get(product_name)
        if not order_depth: return None, None, None
        best_bid = max(order_depth.buy_orders.keys()) if order_depth.buy_orders else None
        best_ask = min(order_depth.sell_orders.keys()) if order_depth.sell_orders else None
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
        if current_mid_price is None:
            if history: sma = sum(history) / len(history); return int(round(sma))
            else: return None
        history.append(current_mid_price)
        while len(history) > window_size: history.pop(0)
        self.trader_data["sma_history"][product_name] = history
        if history: sma = sum(history) / len(history); return int(round(sma))
        else: return None

    def calculate_wma_fair_value(
        self, state: TradingState, product_name: str, weights: List[float]
    ) -> int | None:
        _, _, current_mid_price = self._get_best_bid_ask_mid(state, product_name)
        if current_mid_price is None: return None
        history = self.trader_data["wma_history"].get(product_name, [])
        history.append(current_mid_price)
        while len(history) > len(weights): history.pop(0)
        self.trader_data["wma_history"][product_name] = history
        n_hist = len(history); fair_value = None
        try:
            if n_hist == 3: fair_value = (weights[0] * history[0] + weights[1] * history[1] + weights[2] * history[2])
            elif n_hist == 2: weight_sum = weights[1] + weights[2]; fair_value = ((weights[1] * history[0] + weights[2] * history[1]) / weight_sum if weight_sum > 1e-9 else history[-1])
            elif n_hist == 1: fair_value = history[0]
        except IndexError as e: logger.print(f"ERROR ({product_name}) WMA index error: {e}"); return None
        return int(round(fair_value)) if fair_value is not None else None

    def calculate_mean_reversion_fair_value(
        self, state: TradingState, product_name: str, window_size: int, reversion_strength: float,
    ) -> int | None:
        _, _, current_mid_price = self._get_best_bid_ask_mid(state, product_name)
        history = self.trader_data["sma_history"].get(product_name, []) # Uses SMA history
        if current_mid_price is None: return None
        history.append(current_mid_price)
        while len(history) > window_size: history.pop(0)
        self.trader_data["sma_history"][product_name] = history
        min_points = max(5, window_size // 2)
        if len(history) < min_points: return None
        sma = sum(history) / len(history)
        deviation = current_mid_price - sma
        fair_value = current_mid_price - (deviation * reversion_strength)
        return int(round(fair_value))

    def calculate_basket_theo_mid(
        self, state: TradingState, basket_config: Dict
    ) -> Optional[float]:
        theoretical_value = 0.0; components = basket_config.get("components", {});
        if not components: return None
        for comp_sym, comp_qty in components.items():
            _, _, mid_price = self._get_best_bid_ask_mid(state, comp_sym)
            if mid_price is None: return None
            theoretical_value += mid_price * comp_qty
        return theoretical_value

    # --- Trading Logic Methods ---
    def market_take(
        self, state: TradingState, product_name: str, product_config: Dict, current_position: int,
    ) -> tuple[List[Order], int]:
        # (Unchanged)
        orders = []; max_buy = 0; max_sell = 0
        order_depth = state.order_depths.get(product_name);
        if not order_depth or product_config.get("fair_value") is None: return orders, current_position
        fair_value = product_config["fair_value"]; position_limit = product_config["pos_limit"]; position_reduction_threshold = product_config.get("position_reduction_threshold", 0.5)
        sell_orders_sorted = sorted(order_depth.sell_orders.items())
        for price, volume in sell_orders_sorted:
            if price < fair_value: max_buy = min(abs(volume), position_limit - current_position);
            if max_buy > 0: orders.append(Order(product_name, price, max_buy)); current_position += max_buy
            else: break
        buy_orders_sorted = sorted(order_depth.buy_orders.items(), reverse=True)
        for price, volume in buy_orders_sorted:
             if price > fair_value: max_sell = min(abs(volume), position_limit + current_position);
             if max_sell > 0: orders.append(Order(product_name, price, -max_sell)); current_position -= max_sell
             else: break
        if abs(current_position) > position_limit * position_reduction_threshold:
            if current_position > 0 and fair_value in order_depth.buy_orders: available_vol = order_depth.buy_orders[fair_value]; max_sell = min(available_vol, current_position); max_sell = min(max_sell, position_limit + state.position.get(product_name, 0));
            if max_sell > 0: orders.append(Order(product_name, fair_value, -max_sell)); current_position -= max_sell
            elif current_position < 0 and fair_value in order_depth.sell_orders: available_vol = abs(order_depth.sell_orders[fair_value]); max_buy = min(available_vol, abs(current_position)); max_buy = min(max_buy, position_limit - state.position.get(product_name, 0));
            if max_buy > 0: orders.append(Order(product_name, fair_value, max_buy)); current_position += max_buy
        return orders, current_position

    def market_make(
        self, product_name: str, product_config: Dict, current_position: int
    ) -> List[Order]:
        # (Unchanged)
        orders = [];
        if product_config.get("fair_value") is None: return orders
        fair_value = product_config["fair_value"]; base_edge = product_config.get("base_edge", 1); extreme_edge = product_config.get("extreme_edge", 3); zero_edge = product_config.get("zero_edge", 0); position_limit = product_config["pos_limit"]; position_threshold = product_config.get("position_threshold", 0.5); max_order_size = product_config.get("max_order_size", 10)
        threshold_limit = position_limit * position_threshold; max_buy_size = position_limit - current_position; max_sell_size = position_limit + current_position
        if max_buy_size > 0:
            bid_edge = base_edge;
            if abs(current_position) > threshold_limit: bid_edge = extreme_edge if current_position > 0 else zero_edge
            bid_price = fair_value - bid_edge; bid_size = min(max_buy_size, max_order_size); orders.append(Order(product_name, bid_price, bid_size))
        if max_sell_size > 0:
            ask_edge = base_edge;
            if abs(current_position) > threshold_limit: ask_edge = extreme_edge if current_position < 0 else zero_edge
            ask_price = fair_value + ask_edge; ask_size = min(max_sell_size, max_order_size); orders.append(Order(product_name, ask_price, -ask_size))
        return orders

    def basket_arbitrage(
        self, state: TradingState, product_name: str, product_config: Dict, current_position: int,
    ) -> tuple[List[Order], int]:
        # (Unchanged - Simple Arb based on Theo Mid)
        orders = []; theoretical_mid = product_config.get("fair_value");
        if theoretical_mid is None: return orders, current_position
        basket_depth = state.order_depths.get(product_name);
        if not basket_depth or not basket_depth.buy_orders or not basket_depth.sell_orders: return orders, current_position
        position_limit = product_config["pos_limit"]; arb_threshold = product_config.get("arb_threshold", 1); allowed_buy = position_limit - current_position; allowed_sell = position_limit + current_position
        try:
            best_basket_ask = min(basket_depth.sell_orders.keys()); best_basket_bid = max(basket_depth.buy_orders.keys())
            if best_basket_ask < theoretical_mid - arb_threshold:
                if allowed_buy > 0: buy_volume = abs(basket_depth.sell_orders[best_basket_ask]); qty_to_buy = min(buy_volume, allowed_buy); orders.append(Order(product_name, int(best_basket_ask), qty_to_buy)); current_position += qty_to_buy
            elif best_basket_bid > theoretical_mid + arb_threshold:
                if allowed_sell > 0: sell_volume = abs(basket_depth.buy_orders[best_basket_bid]); qty_to_sell = min(sell_volume, allowed_sell); orders.append(Order(product_name, int(best_basket_bid), -qty_to_sell)); current_position -= qty_to_sell
        except ValueError: logger.print(f"WARN ({product_name}): Error getting best bid/ask for basket.")
        return orders, current_position

    # --- NEW: Option Trading Logic ---
    def option_vol_trading(
        self, state: TradingState, product_name: str, product_config: Dict, current_position: int,
        underlying_price: float, time_to_expiry: float, average_iv: float
        ) -> List[Order]: # Return only orders
        """Trades options based on deviation from average implied volatility."""
        orders = []
        # Check if essential inputs are valid
        if underlying_price is None or time_to_expiry is None or time_to_expiry <= 1e-6 or average_iv is None or average_iv <= 0:
            # logger.print(f"WARN ({product_name}): Skipping option trading due to missing input (S={underlying_price}, TTE={time_to_expiry}, AvgIV={average_iv})")
            return orders

        option_depth = state.order_depths.get(product_name)
        if not option_depth or not option_depth.buy_orders or not option_depth.sell_orders:
            return orders # Cannot trade if option book empty

        strike_price = product_config['strike']
        threshold = product_config.get('option_threshold', 1.0) # Threshold for mispricing vs theoretical
        position_limit = product_config['pos_limit']
        allowed_buy = position_limit - current_position
        allowed_sell = position_limit + current_position
        # Use max_order_size from config, default if missing
        max_order_size = product_config.get('max_order_size', 20)

        # Calculate theoretical price using the average IV
        theoretical_price = calculate_bs_price(underlying_price, strike_price, time_to_expiry, 0, average_iv)

        if theoretical_price is None:
            # logger.print(f"WARN ({product_name}): Skipping option trading, failed theoretical price calc.")
            return orders

        # logger.print(f"INFO ({product_name}): S={underlying_price:.1f}, K={strike_price}, TTE={time_to_expiry:.4f}, AvgIV={average_iv:.3f}, TheoP={theoretical_price:.1f}")

        # --- Aggressive Taking based on mispricing vs Average IV ---
        try:
            best_ask = min(option_depth.sell_orders.keys())
            best_bid = max(option_depth.buy_orders.keys())

            # Buy undervalued options (Market Ask < Theoretical Price - Threshold)
            if best_ask < theoretical_price - threshold:
                if allowed_buy > 0:
                    vol = abs(option_depth.sell_orders[best_ask])
                    qty = min(vol, allowed_buy, max_order_size)
                    if qty > 0: # Ensure quantity is positive
                        orders.append(Order(product_name, int(best_ask), qty))
                        logger.print(f"OPTION BUY {product_name}: {qty} @ {best_ask} (Theo: {theoretical_price:.1f}, AvgIV: {average_iv:.3f})")
                        # Note: We don't update current_position here, run loop uses state.position

            # Sell overvalued options (Market Bid > Theoretical Price + Threshold)
            elif best_bid > theoretical_price + threshold:
                if allowed_sell > 0:
                    vol = abs(option_depth.buy_orders[best_bid])
                    qty = min(vol, allowed_sell, max_order_size)
                    if qty > 0: # Ensure quantity is positive
                        orders.append(Order(product_name, int(best_bid), -qty))
                        logger.print(f"OPTION SELL {product_name}: {qty} @ {best_bid} (Theo: {theoretical_price:.1f}, AvgIV: {average_iv:.3f})")
                        # Note: We don't update current_position here

            # Optional: Add passive market making around theoretical_price if desired

        except ValueError:
            logger.print(f"WARN ({product_name}): Error getting best bid/ask for option.")

        return orders


    # --- Main Run Method (MODIFIED for Options) ---
    def run(self, state: TradingState) -> tuple[dict[Symbol, list[Order]], int, str]:
        """Main trading function called by the exchange"""
        # logger.print(f"\n--- Timestamp: {state.timestamp} ---")

        # --- Load Trader State ---
        self.trader_data = {"sma_history": {}, "wma_history": {}}
        if state.traderData:
            try:
                loaded_data = json.loads(state.traderData)
                if isinstance(loaded_data, dict) and "sma_history" in loaded_data and "wma_history" in loaded_data: self.trader_data = loaded_data
                else: logger.print("WARN: traderData format invalid, using default.")
            except Exception as e: logger.print(f"ERROR loading traderData: {e}. Using default state.")
        # Ensure history keys exist AFTER loading potentially valid data
        for prod_conf in self.products:
            name = prod_conf["name"]
            if prod_conf.get("sma_window") and name not in self.trader_data["sma_history"]: self.trader_data["sma_history"][name] = []
            if prod_conf.get("wma_weights") and name not in self.trader_data["wma_history"]: self.trader_data["wma_history"][name] = []

        # --- Pre-computation for Options ---
        option_products_config = [p for p in self.products if p.get('type') == 'option']
        underlying_symbol = "VOLCANIC_ROCK"
        avg_iv = None
        calculated_ivs = {}
        valid_iv_count = 0
        time_to_expiry = None
        underlying_price = None # This is St

        # Calculate Underlying Price (St) using its defined FV method (SMA)
        if underlying_symbol in state.order_depths:
            rock_config = ProductData.VOLCANIC_ROCK
            underlying_price = self.calculate_sma_fair_value(state, underlying_symbol, rock_config['sma_window'])
            if underlying_price: logger.print(f"Calculated Underlying Price (St) for {underlying_symbol}: {underlying_price}")
            else: logger.print(f"WARN: Failed to calculate underlying price for {underlying_symbol}")

        # Calculate Time To Expiry (TTE)
        if option_products_config: # Only calculate if options exist
             # Assumes expiry_days is set in config and represents initial days left
             # Assumes 1 day = 100,000 timestamps (adjust if different)
             # Assumes 252 trading days per year
             initial_days = option_products_config[0].get('expiry_days', 7) # Get from first option config
             day_length = 100000
             days_passed = state.timestamp / day_length
             trading_days_left = max(0, initial_days - days_passed)
             time_to_expiry = trading_days_left / 252.0 # TTE in years
             # logger.print(f"Calculated TTE: {time_to_expiry:.6f} years ({trading_days_left:.2f} days left)")

        # Calculate Average Market IV across all options
        if underlying_price is not None and time_to_expiry is not None and time_to_expiry > 1e-6:
            sum_iv = 0.0
            for prod_conf in option_products_config:
                prod_name = prod_conf['name']
                if prod_name in state.order_depths:
                    _, _, voucher_mid_price = self._get_best_bid_ask_mid(state, prod_name)
                    if voucher_mid_price is not None:
                        strike = prod_conf['strike']
                        # Use the calculate_iv function (needs implementation)
                        market_iv = calculate_iv(underlying_price, voucher_mid_price, strike, time_to_expiry)
                        if market_iv is not None:
                            calculated_ivs[prod_name] = market_iv
                            sum_iv += market_iv
                            valid_iv_count += 1
            if valid_iv_count > 0:
                avg_iv = sum_iv / valid_iv_count
                logger.print(f"Average Market IV across {valid_iv_count} options: {avg_iv:.4f}")
            # else: logger.print("WARN: Could not calculate IV for any option.")

        # --- Main Logic Loop ---
        result: Dict[str, List[Order]] = {}
        current_positions = state.position.copy() # Use start-of-tick positions for limit checks

        for product_config_orig in self.products:
            product_name = product_config_orig["name"]
            if product_name not in state.order_depths: result[product_name] = []; continue

            product_type = product_config_orig.get("type", "standard")
            product_config = product_config_orig.copy()
            current_pos = current_positions.get(product_name, 0) # Position at start of tick
            product_orders = []

            # --- Calculate Fair Value / Apply Strategy ---
            if product_type == "standard":
                calculated_fv = None
                fv_method = product_config.get("fv_method", "sma")
                if product_name == ProductData.RAINFOREST_RESIN["name"]: calculated_fv = product_config["fair_value"]
                elif fv_method == "sma": calculated_fv = self.calculate_sma_fair_value( state, product_name, product_config["sma_window"] )
                elif fv_method == "wma": calculated_fv = self.calculate_wma_fair_value( state, product_name, product_config["wma_weights"] )
                elif fv_method == "mean_reversion": calculated_fv = self.calculate_mean_reversion_fair_value( state, product_name, product_config["sma_window"], product_config["reversion_strength"], )

                if calculated_fv is not None:
                    product_config["fair_value"] = calculated_fv
                    # Pass current_pos from start of tick
                    take_orders, pos_after_take = self.market_take( state, product_name, product_config, current_pos )
                    product_orders.extend(take_orders)
                    # Pass pos_after_take to market_make
                    make_orders = self.market_make( product_name, product_config, pos_after_take )
                    product_orders.extend(make_orders)
                # else: logger.print(f"WARN ({product_name}): Skipping standard trading, failed FV calc.")

            elif product_type == "basket":
                calculated_fv = self.calculate_basket_theo_mid(state, product_config)
                if calculated_fv is not None:
                    product_config["fair_value"] = int(round(calculated_fv))
                    # Pass current_pos from start of tick
                    arb_orders, _ = self.basket_arbitrage( state, product_name, product_config, current_pos )
                    product_orders.extend(arb_orders)
                # else: logger.print(f"WARN ({product_name}): Skipping basket trading, failed theo mid calc.")

            elif product_type == "option":
                 # Pass pre-calculated values and current_pos from start of tick
                 option_orders = self.option_vol_trading(
                     state, product_name, product_config, current_pos,
                     underlying_price, time_to_expiry, avg_iv
                 )[0] # option_vol_trading returns (orders, updated_pos), just need orders
                 product_orders.extend(option_orders)

            result[product_name] = product_orders

        # --- Prepare Return Values ---
        conversions = 0
        trader_data_out = "{}"
        try: trader_data_out = json.dumps( self.trader_data, separators=(",", ":"), cls=ProsperityEncoder )
        except Exception as e: logger.print(f"ERROR encoding traderData: {e}.")

        logger.flush(state, result, conversions, trader_data_out)
        return result, conversions, trader_data_out
