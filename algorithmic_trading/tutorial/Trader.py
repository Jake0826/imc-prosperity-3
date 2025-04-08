from datamodel import OrderDepth, UserId, TradingState, Order
from typing import List, Dict
import string
import json
from typing import Dict, List, Any, TypeAlias 
from abc import abstractmethod
from collections import deque
import math
import jsonpickle

from datamodel import Listing, Observation, Order, OrderDepth, ProsperityEncoder, Symbol, Trade, TradingState

Symbol = str
Product = str 
Position = int
UserId = str
Time = int
ObservationValue = int

class Logger:
    def __init__(self) -> None:
        self.logs = ""
        self.max_log_length = 3750

    def print(self, *objects: Any, sep: str = " ", end: str = "\n") -> None:
        self.logs += sep.join(map(str, objects)) + end

    def flush(self, state: TradingState, orders: dict[Symbol, list[Order]], conversions: int, trader_data: str) -> None:
        base_length = len(
            self.to_json(
                [
                    self.compress_state(state, ""),
                    self.compress_orders(orders),
                    conversions,
                    "",
                    "",
                ]
            )
        )

        # We truncate state.traderData, trader_data, and self.logs to the same max. length to fit the log limit
        max_item_length = (self.max_log_length - base_length) // 3

        print(
            self.to_json(
                [
                    self.compress_state(state, self.truncate(state.traderData, max_item_length)),
                    self.compress_orders(orders),
                    conversions,
                    self.truncate(trader_data, max_item_length),
                    self.truncate(self.logs, max_item_length),
                ]
            )
        )

        self.logs = ""

    def compress_state(self, state: TradingState, trader_data: str) -> list[Any]:
        return [
            state.timestamp,
            trader_data,
            self.compress_listings(state.listings),
            self.compress_order_depths(state.order_depths),
            self.compress_trades(state.own_trades),
            self.compress_trades(state.market_trades),
            state.position,
            self.compress_observations(state.observations),
        ]

    def compress_listings(self, listings: dict[Symbol, Listing]) -> list[list[Any]]:
        compressed = []
        for listing in listings.values():
            compressed.append([listing.symbol, listing.product, listing.denomination])

        return compressed

    def compress_order_depths(self, order_depths: dict[Symbol, OrderDepth]) -> dict[Symbol, list[Any]]:
        compressed = {}
        for symbol, order_depth in order_depths.items():
            compressed[symbol] = [order_depth.buy_orders, order_depth.sell_orders]

        return compressed

    def compress_trades(self, trades: dict[Symbol, list[Trade]]) -> list[list[Any]]:
        compressed = []
        for arr in trades.values():
            for trade in arr:
                compressed.append(
                    [
                        trade.symbol,
                        trade.price,
                        trade.quantity,
                        trade.buyer,
                        trade.seller,
                        trade.timestamp,
                    ]
                )

        return compressed

    def compress_observations(self, observations: Observation) -> list[Any]:
        conversion_observations = {}
        for product, observation in observations.conversionObservations.items():
            conversion_observations[product] = [
                observation.bidPrice,
                observation.askPrice,
                observation.transportFees,
                observation.exportTariff,
                observation.importTariff,
                observation.sugarPrice,
                observation.sunlightIndex,
            ]

        return [observations.plainValueObservations, conversion_observations]

    def compress_orders(self, orders: dict[Symbol, list[Order]]) -> list[list[Any]]:
        compressed = []
        for arr in orders.values():
            for order in arr:
                compressed.append([order.symbol, order.price, order.quantity])

        return compressed

    def to_json(self, value: Any) -> str:
        return json.dumps(value, cls=ProsperityEncoder, separators=(",", ":"))

    def truncate(self, value: str, max_length: int) -> str:
        if len(value) <= max_length:
            return value

        return value[: max_length - 3] + "..."


logger = Logger()

    
class Listing:
    symbol: Symbol
    product: Product
    denomination: Product
    def __init__(self, symbol: Symbol = "", product: Product = "", denomination: Product = ""):
        self.symbol = symbol
        self.product = product
        self.denomination = denomination

class Order:
    symbol: Symbol
    price: int
    quantity: int
    def __init__(self, symbol: Symbol = "", price: int = 0, quantity: int = 0):
        self.symbol = symbol
        self.price = price
        self.quantity = quantity

class OrderDepth:
    buy_orders: Dict[int, int]
    sell_orders: Dict[int, int]
    def __init__(self):
        self.buy_orders = {}
        self.sell_orders = {}

class Trade:
    symbol: Symbol
    price: int
    quantity: int
    buyer: UserId
    seller: UserId
    timestamp: Time
    def __init__(self, symbol: Symbol = "", price: int = 0, quantity: int = 0, buyer: UserId = "", seller: UserId = "", timestamp: Time = 0):
        self.symbol = symbol
        self.price = price
        self.quantity = quantity
        self.buyer = buyer
        self.seller = seller
        self.timestamp = timestamp

class ConversionObservation:
    bidPrice: float = 0.0
    askPrice: float = 0.0
    transportFees: float = 0.0
    exportTariff: float = 0.0
    importTariff: float = 0.0
    # Add other fields like sugarPrice, sunlightIndex if they exist in the actual datamodel
    def __init__(self, bidPrice=0.0, askPrice=0.0, transportFees=0.0, exportTariff=0.0, importTariff=0.0):
         self.bidPrice = bidPrice
         self.askPrice = askPrice
         self.transportFees = transportFees
         self.exportTariff = exportTariff
         self.importTariff = importTariff

class Observation:
    plainValueObservations: Dict[Product, ObservationValue]
    conversionObservations: Dict[Product, ConversionObservation]
    def __init__(self, plainValueObservations=None, conversionObservations=None):
        self.plainValueObservations = plainValueObservations if plainValueObservations is not None else {}
        self.conversionObservations = conversionObservations if conversionObservations is not None else {}

class TradingState:
    traderData: str
    timestamp: Time
    listings: Dict[Symbol, Listing]
    order_depths: Dict[Symbol, OrderDepth]
    own_trades: Dict[Symbol, List[Trade]]
    market_trades: Dict[Symbol, List[Trade]]
    position: Dict[Product, Position]
    observations: Observation
    def __init__(self, traderData="", timestamp=0, listings=None, order_depths=None, own_trades=None, market_trades=None, position=None, observations=None):
        self.traderData = traderData
        self.timestamp = timestamp
        self.listings = listings if listings is not None else {}
        self.order_depths = order_depths if order_depths is not None else {}
        self.own_trades = own_trades if own_trades is not None else {}
        self.market_trades = market_trades if market_trades is not None else {}
        self.position = position if position is not None else {}
        self.observations = observations if observations is not None else Observation()

# Dummy ProsperityEncoder if not available from datamodel
try:
    # Attempt to import from the platform's datamodel first
    from datamodel import ProsperityEncoder
except ImportError:
    # Define a fallback if it's not available (e.g., for local testing)
    class ProsperityEncoder(json.JSONEncoder):
        def default(self, o):
            if isinstance(o, deque): # Handle deque serialization
                return list(o)
            if hasattr(o, '__dict__'):
                return o.__dict__
            # Add handling for other non-serializable types if necessary
            try:
                 return json.JSONEncoder.default(self, o)
            except TypeError:
                 return str(o) # Fallback to string representation

# Define JSON type alias for state saving/loading (use Any if TypeAlias is not supported)
# JSON: TypeAlias = dict[str, "JSON"] | list["JSON"] | str | int | float | bool | None
JSON = Any # Use Any for broader compatibility

# --- Logger Class (Unchanged from previous version) ---
class Logger:
    def __init__(self) -> None:
        self.logs = ""
        self.max_log_length = 3750

    def print(self, *objects: Any, sep: str = " ", end: str = "\n") -> None:
        self.logs += sep.join(map(str, objects)) + end

    def flush(self, state: TradingState, orders: dict[Symbol, list[Order]], conversions: int, trader_data: str) -> None:
        # (Flush logic remains the same as previous version - uses compress methods below)
        try:
            compressed_state_no_trader_data = self.compress_state(state, "")
            base_length = len(self.to_json([
                compressed_state_no_trader_data, self.compress_orders(orders), conversions, "", "",
            ]))
            max_item_length = max(0, (self.max_log_length - base_length) // 3)
            log_output_list = [
                self.compress_state(state, self.truncate(state.traderData, max_item_length)),
                self.compress_orders(orders), conversions,
                self.truncate(trader_data, max_item_length),
                self.truncate(self.logs, max_item_length),
            ]
            print(self.to_json(log_output_list))
        except Exception as e:
            print(f"ERROR in logger.flush: {e}")
            print(f"Fallback Log: State TS={getattr(state, 'timestamp', 'N/A')}, Orders Keys={list(orders.keys()) if orders else 'N/A'}, Conversions={conversions}, TraderData Len={len(trader_data)}, Logs Len={len(self.logs)}")
        self.logs = ""

    def compress_state(self, state: TradingState, trader_data: str) -> list[Any]:
        # (Compression logic remains the same)
        ts = getattr(state, 'timestamp', None)
        listings = getattr(state, 'listings', {})
        order_depths = getattr(state, 'order_depths', {})
        own_trades = getattr(state, 'own_trades', {})
        market_trades = getattr(state, 'market_trades', {})
        position = getattr(state, 'position', {})
        observations = getattr(state, 'observations', None)
        return [ts, trader_data, self.compress_listings(listings), self.compress_order_depths(order_depths),
                self.compress_trades(own_trades), self.compress_trades(market_trades), position,
                self.compress_observations(observations)]

    def compress_listings(self, listings: dict[Symbol, Listing]) -> list[list[Any]]:
        # (Compression logic remains the same - simplified access)
        compressed = []
        if listings:
             for listing in listings.values():
                  symbol = getattr(listing, 'symbol', None)
                  product = getattr(listing, 'product', None)
                  denomination = getattr(listing, 'denomination', None)
                  compressed.append([symbol, product, denomination])
        return compressed

    def compress_order_depths(self, order_depths: dict[Symbol, OrderDepth]) -> dict[Symbol, list[Any]]:
         # (Compression logic remains the same)
        compressed = {}
        if order_depths:
            for symbol, order_depth in order_depths.items():
                buy_orders = getattr(order_depth, 'buy_orders', {})
                sell_orders = getattr(order_depth, 'sell_orders', {})
                compressed[symbol] = [buy_orders, sell_orders]
        return compressed

    def compress_trades(self, trades: dict[Symbol, list[Trade]]) -> list[list[Any]]:
        # (Compression logic remains the same)
        compressed = []
        if trades:
            for arr in trades.values():
                for trade in arr:
                     symbol = getattr(trade, 'symbol', None)
                     price = getattr(trade, 'price', None)
                     quantity = getattr(trade, 'quantity', None)
                     buyer = getattr(trade, 'buyer', None)
                     seller = getattr(trade, 'seller', None)
                     timestamp = getattr(trade, 'timestamp', None)
                     compressed.append([symbol, price, quantity, buyer, seller, timestamp])
        return compressed

    def compress_observations(self, observations: Observation) -> list[Any]:
        # (Compression logic remains the same)
        if not observations: return [{}, {}]
        plain_obs = getattr(observations, 'plainValueObservations', {})
        conv_obs_compressed = {}
        conversion_observations = getattr(observations, 'conversionObservations', {})
        if conversion_observations:
             for product, observation in conversion_observations.items():
                 conv_obs_compressed[product] = [
                     getattr(observation, 'bidPrice', None), getattr(observation, 'askPrice', None),
                     getattr(observation, 'transportFees', None), getattr(observation, 'exportTariff', None),
                     getattr(observation, 'importTariff', None) ]
        return [plain_obs, conv_obs_compressed]

    def compress_orders(self, orders: dict[Symbol, list[Order]]) -> list[list[Any]]:
        # (Compression logic remains the same)
        compressed = []
        if orders:
            for arr in orders.values():
                for order in arr:
                     symbol = getattr(order, 'symbol', None)
                     price = getattr(order, 'price', None)
                     quantity = getattr(order, 'quantity', None)
                     compressed.append([symbol, price, quantity])
        return compressed

    def to_json(self, value: Any) -> str:
        # (Serialization logic remains the same)
        global logger
        try:
            if 'ProsperityEncoder' in globals():
                 return json.dumps(value, cls=ProsperityEncoder, separators=(",", ":"))
            else:
                 return json.dumps(value, default=str, separators=(",", ":"))
        except NameError:
             return json.dumps(value, default=str, separators=(",", ":"))
        except Exception as e:
             print(f"WARN: Error in to_json: {e}") # Use standard print for logger errors
             return "{}"

    def truncate(self, value: str, max_length: int) -> str:
        # (Truncation logic remains the same)
        if not isinstance(value, str):
             try: value = str(value)
             except Exception: return ""
        if len(value) <= max_length: return value
        if max_length < 3: return value[:max_length]
        return value[: max_length - 3] + "..."

# --- Global Logger Instance ---
logger = Logger()

# --- Strategy Pattern Implementation ---

class Strategy:
    """Abstract base class for a trading strategy for a single symbol."""
    def __init__(self, symbol: str, limit: int) -> None:
        self.symbol = symbol
        self.limit = limit
        self.orders: List[Order] = [] # Orders generated by this strategy in the current tick

    @abstractmethod
    def act(self, state: TradingState) -> None:
        """Contains the core logic to decide which orders to place."""
        # This method should call self.buy() or self.sell()
        raise NotImplementedError()

    def run(self, state: TradingState) -> list[Order]:
        """Runs the strategy logic and returns the generated orders."""
        self.orders = [] # Clear orders from previous tick
        try:
            self.act(state)
        except Exception as e:
            logger.print(f"ERROR in strategy {self.symbol}: {e}")
            # Decide if you want to return empty orders or potentially old orders on error
            # Returning empty is safer
            self.orders = []
        return self.orders

    def buy(self, price: int, quantity: int) -> None:
        """Helper method to create and store a buy order."""
        if quantity <= 0:
            logger.print(f"WARN: Attempted to buy non-positive quantity {quantity} for {self.symbol}")
            return
        self.orders.append(Order(self.symbol, price, quantity))

    def sell(self, price: int, quantity: int) -> None:
        """Helper method to create and store a sell order."""
        if quantity <= 0:
            logger.print(f"WARN: Attempted to sell non-positive quantity {quantity} for {self.symbol}")
            return
        self.orders.append(Order(self.symbol, price, -abs(quantity))) # Ensure quantity is negative

    # --- State Saving/Loading Hooks ---
    def save(self) -> JSON:
        """Returns JSON-serializable state for this strategy."""
        return None # Default: no state to save

    def load(self, data: JSON) -> None:
        """Loads state from previously saved data."""
        pass # Default: no state to load

class MarketMakingStrategy(Strategy):
    """Implements a market making strategy based on a 'true value'."""
    def __init__(self, symbol: Symbol, limit: int) -> None:
        super().__init__(symbol, limit)
        # Tracks if position limit was hit recently for liquidation logic
        self.window: deque[bool] = deque()
        self.window_size = 10 # How many ticks to look back for liquidation decisions

    @abstractmethod
    def get_true_value(self, state: TradingState) -> int | None:
        """Calculates the estimated fair value for the asset."""
        # Return None if true value cannot be determined
        raise NotImplementedError()

    def act(self, state: TradingState) -> None:
        """Market making logic based on true value and liquidation flags."""
        true_value = self.get_true_value(state)
        if true_value is None:
            logger.print(f"WARN: Could not determine true value for {self.symbol}. Skipping act.")
            return # Do nothing if we can't get a fair value

        order_depth = state.order_depths.get(self.symbol)
        if not order_depth:
            logger.print(f"WARN: No order depth found for {self.symbol}. Skipping act.")
            return

        # Sort orders for easier processing: bids high-to-low, asks low-to-high
        buy_orders = sorted(order_depth.buy_orders.items(), reverse=True)
        sell_orders = sorted(order_depth.sell_orders.items())

        position = state.position.get(self.symbol, 0)
        # Calculate remaining capacity to buy/sell
        to_buy_capacity = self.limit - position
        to_sell_capacity = self.limit + position # position is negative if short

        # --- Liquidation Logic ---
        # Update window tracking recent limit hits
        self.window.append(abs(position) >= self.limit * 0.95) # Trigger near limit
        if len(self.window) > self.window_size:
            self.window.popleft()

        # Determine liquidation flags based on window history
        soft_liquidate = False
        hard_liquidate = False
        if len(self.window) == self.window_size:
             limit_hits = sum(self.window)
             # Soft liquidate if limit hit often recently AND currently at limit
             soft_liquidate = limit_hits >= self.window_size / 2 and self.window[-1]
             # Hard liquidate if limit hit consistently
             hard_liquidate = limit_hits == self.window_size

        # --- Target Price Adjustment ---
        # Be more aggressive in quoting towards neutral if position is large
        # Buy below TV, Sell above TV normally
        max_buy_price = true_value - 1
        min_sell_price = true_value + 1
        # If very long, willing to buy only much lower / sell closer to TV
        if position > self.limit * 0.5:
             max_buy_price = true_value - 2 # Less eager to buy more
             min_sell_price = true_value     # More eager to sell
        # If very short, willing to sell only much higher / buy closer to TV
        elif position < self.limit * -0.5:
             max_buy_price = true_value     # More eager to buy
             min_sell_price = true_value + 2 # Less eager to sell more

        # --- Aggressive Taking ---
        current_buy_volume = 0
        current_sell_volume = 0

        # Take available asks below our max buy price
        if sell_orders:
            for price, volume in sell_orders:
                if to_buy_capacity > 0 and price <= max_buy_price:
                    quantity = min(to_buy_capacity, abs(volume))
                    self.buy(price, quantity)
                    to_buy_capacity -= quantity
                    current_buy_volume += quantity
                else:
                    break # Stop if price is too high or we have no capacity

        # Take available bids above our min sell price
        if buy_orders:
            for price, volume in buy_orders:
                if to_sell_capacity > 0 and price >= min_sell_price:
                    quantity = min(to_sell_capacity, abs(volume))
                    self.sell(price, quantity)
                    to_sell_capacity -= quantity
                    current_sell_volume += quantity
                else:
                    break # Stop if price is too low or we have no capacity

        # --- Liquidation Orders ---
        # Place orders at/near true value if liquidation flags are set
        if hard_liquidate:
            if to_buy_capacity > 0: # Need to buy (currently short)
                quantity = to_buy_capacity // 2
                self.buy(true_value, quantity)
                to_buy_capacity -= quantity
                current_buy_volume += quantity
            if to_sell_capacity > 0: # Need to sell (currently long)
                quantity = to_sell_capacity // 2
                self.sell(true_value, quantity)
                to_sell_capacity -= quantity
                current_sell_volume += quantity
        elif soft_liquidate: # Only place if not hard liquidating
             if to_buy_capacity > 0:
                 quantity = to_buy_capacity // 2
                 self.buy(true_value - 1, quantity) # Slightly more favorable price
                 to_buy_capacity -= quantity
                 current_buy_volume += quantity
             if to_sell_capacity > 0:
                 quantity = to_sell_capacity // 2
                 self.sell(true_value + 1, quantity) # Slightly more favorable price
                 to_sell_capacity -= quantity
                 current_sell_volume += quantity

        # --- Passive Making ---
        # Place remaining orders based on popular prices, capped by adjusted targets

        # Place remaining buy orders
        if to_buy_capacity > 0:
            target_buy_price = max_buy_price # Default target
            # Try to place near most popular bid, but not higher than our target
            if buy_orders:
                 popular_buy_price = max(buy_orders, key=lambda tup: tup[1])[0]
                 target_buy_price = min(max_buy_price, popular_buy_price + 1) # One tick better than popular bid
            # Ensure we don't place buy order at or above min sell price
            target_buy_price = min(target_buy_price, min_sell_price -1)
            if target_buy_price < min_sell_price: # Check again after adjustment
                 self.buy(target_buy_price, to_buy_capacity)

        # Place remaining sell orders
        if to_sell_capacity > 0:
            target_sell_price = min_sell_price # Default target
            # Try to place near most popular ask, but not lower than our target
            if sell_orders:
                 popular_sell_price = min(sell_orders, key=lambda tup: tup[1])[0]
                 target_sell_price = max(min_sell_price, popular_sell_price - 1) # One tick better than popular ask
            # Ensure we don't place sell order at or below max buy price
            target_sell_price = max(target_sell_price, max_buy_price + 1)
            if target_sell_price > max_buy_price: # Check again after adjustment
                 self.sell(target_sell_price, to_sell_capacity)


    # --- State Saving/Loading ---
    def save(self) -> JSON:
        """Save the liquidation window state."""
        return list(self.window) # Convert deque to list for JSON

    def load(self, data: JSON) -> None:
        """Load the liquidation window state."""
        if isinstance(data, list):
             # Ensure loaded data has correct types (bools)
             valid_data = [item for item in data if isinstance(item, bool)]
             self.window = deque(valid_data, maxlen=self.window_size)
        else:
             # Reset if loaded data is invalid
             self.window = deque(maxlen=self.window_size)


# --- Concrete Strategy Implementations ---

class ResinStrategy(MarketMakingStrategy):
    """Market making strategy for RAINFOREST_RESIN using a fixed true value."""
    def __init__(self, symbol: Symbol, limit: int) -> None:
        super().__init__(symbol, limit)
        # ** THIS IS A GUESS - ADJUST BASED ON SAMPLE DATA / OBSERVATION **
        self.fixed_fair_value = 10000 # Placeholder - MUST BE ADJUSTED

    def get_true_value(self, state: TradingState) -> int | None:
        """Returns the predefined fixed fair value."""
        # In a real scenario, you might adjust this based on observations
        # or very slow-moving averages if needed, but for tutorial, fixed is okay.
        return self.fixed_fair_value

class KelpStrategy(MarketMakingStrategy):
    """Market making strategy for KELP using mid-price of most popular bid/ask."""
    def get_true_value(self, state: TradingState) -> int | None:
        """Calculates true value based on the mid-point of the most popular bid/ask prices."""
        order_depth = state.order_depths.get(self.symbol)
        if not order_depth or not order_depth.buy_orders or not order_depth.sell_orders:
            logger.print(f"WARN: Empty buy or sell orders for {self.symbol}. Cannot calculate popular price FV.")
            return None # Cannot determine if order book is empty or one-sided

        try:
            # Find the price level with the highest volume (most popular)
            popular_buy_price = max(order_depth.buy_orders.items(), key=lambda item: item[1])[0]
            popular_sell_price = min(order_depth.sell_orders.items(), key=lambda item: abs(item[1]))[0] # Use abs for sell volume

            # Ensure spread is positive
            if popular_sell_price <= popular_buy_price:
                 logger.print(f"WARN: Popular sell price {popular_sell_price} <= popular buy price {popular_buy_price} for {self.symbol}. Using best bid/ask instead.")
                 # Fallback to best bid/ask mid-price if popular prices are crossed
                 best_ask = min(order_depth.sell_orders.keys())
                 best_bid = max(order_depth.buy_orders.keys())
                 if best_ask > best_bid:
                      return round((best_bid + best_ask) / 2)
                 else:
                      logger.print(f"WARN: Best bid {best_bid} >= best ask {best_ask}. Cannot calculate FV.")
                      return None # Still cannot determine

            # Calculate mid-point of popular prices
            return round((popular_buy_price + popular_sell_price) / 2)

        except Exception as e:
            logger.print(f"ERROR calculating popular price FV for {self.symbol}: {e}")
            return None # Return None on any error during calculation

# --- Main Trader Class (Refactored) ---
class Trader:
    def __init__(self) -> None:
        """Initializes strategies for each product."""
        # Define position limits for tutorial round products
        limits = {
            "RAINFOREST_RESIN": 50,
            "KELP": 50,
        }

        # Map symbols to their corresponding strategy classes
        self.strategies = {symbol: clazz(symbol, limits[symbol]) for symbol, clazz in {
            "RAINFOREST_RESIN": ResinStrategy,
            "KELP": KelpStrategy,
            # Add other products and strategies here for later rounds
        }.items() if symbol in limits} # Only initialize strategies for symbols with defined limits

        logger.print("Trader Initialized with Strategies:", list(self.strategies.keys()))

    def run(self, state: TradingState) -> tuple[dict[Symbol, list[Order]], int, str]:
        """
        Main entry point: loads state, runs strategies, saves state, flushes logs.
        """
        logger.print(f"--- Timestamp: {state.timestamp} ---")
        logger.print("Current Positions:", state.position)

        conversions = 0 # No conversions in tutorial logic
        orders: Dict[Symbol, list[Order]] = {}
        new_trader_data: Dict[Symbol, JSON] = {} # To store state from each strategy

        # --- Load State for Strategies ---
        old_trader_data: Dict[Symbol, JSON] = {}
        if state.traderData:
            try:
                old_trader_data = json.loads(state.traderData)
            except Exception as e:
                logger.print(f"ERROR loading traderData: {e}. Starting with empty state.")
                old_trader_data = {}

        # --- Run Each Strategy ---
        for symbol, strategy in self.strategies.items():
            # Load previous state for this strategy, if available
            strategy_state = old_trader_data.get(symbol, None)
            if strategy_state is not None:
                 try:
                     strategy.load(strategy_state)
                 except Exception as e:
                     logger.print(f"ERROR loading state for strategy {symbol}: {e}")

            # Run strategy only if the product is available in the current market state
            if symbol in state.order_depths:
                 logger.print(f"Running strategy for {symbol}...")
                 try:
                     # Get orders from the strategy's run method
                     orders[symbol] = strategy.run(state)
                     logger.print(f"  {symbol} Orders Generated: {len(orders[symbol])}")
                 except Exception as e:
                     logger.print(f"ERROR running strategy {symbol}: {e}")
                     orders[symbol] = [] # Submit no orders for this symbol if strategy fails
            else:
                 logger.print(f"Skipping strategy for {symbol} (not in order depths)")


            # Save state from this strategy for the next iteration
            try:
                 new_trader_data[symbol] = strategy.save()
            except Exception as e:
                 logger.print(f"ERROR saving state for strategy {symbol}: {e}")
                 new_trader_data[symbol] = None # Save None if saving fails


        # --- Prepare Outgoing Trader Data ---
        trader_data_out = ""
        try:
            # Use separators for compact JSON
            trader_data_out = json.dumps(new_trader_data, separators=(",", ":"), cls=ProsperityEncoder)
        except Exception as e:
             logger.print(f"ERROR encoding traderData: {e}. Sending empty state.")
             trader_data_out = "{}" # Send empty JSON object string on error


        # --- Flush Logs ---
        logger.flush(state, orders, conversions, trader_data_out)

        # Return orders, conversions, and the new trader data string
        return orders, conversions, trader_data_out


# class Trader:
#     def __init__(self):
#         """Initialize state variables."""
#         self.kelp_data_points: List[float] = [] # Store recent mid-prices for KELP
#         self.position_limit_resin = 50
#         self.position_limit_kelp = 50
#         logger.print("Trader Initialized") # Use logger.print

#     # --- Helper Function (from example, potentially useful for flattening positions) ---
#     def clear_position_order(self, orders: List[Order], order_depth: OrderDepth, position: int, position_limit: int, product: str, buy_order_volume: int, sell_order_volume: int, fair_value: float, width: int) -> (int, int):
#         """Tries to neutralize small residual positions by hitting orders near the fair value."""
#         # (Code is the same as in imc_tutorial_algo_v1, but uses logger.print for debug logs if uncommented)
#         position_after_take = position + buy_order_volume - sell_order_volume
#         fair_for_bid = math.floor(fair_value)
#         fair_for_ask = math.ceil(fair_value)

#         buy_capacity_before_clear = position_limit - (position + buy_order_volume)
#         sell_capacity_before_clear = position_limit + (position - sell_order_volume)

#         cleared_buy_volume = 0
#         cleared_sell_volume = 0

#         if position_after_take > 0:
#             if fair_for_ask in order_depth.buy_orders.keys():
#                 available_bid_volume = order_depth.buy_orders[fair_for_ask]
#                 clear_quantity_needed = position_after_take
#                 clear_quantity_possible = min(available_bid_volume, clear_quantity_needed)
#                 sent_quantity = min(sell_capacity_before_clear, clear_quantity_possible)
#                 if sent_quantity > 0:
#                     orders.append(Order(product, fair_for_ask, -abs(sent_quantity)))
#                     cleared_sell_volume += abs(sent_quantity)
#                     # logger.print(f"CLEARING LONG {product}: Selling {sent_quantity} @ {fair_for_ask}")

#         if position_after_take < 0:
#             if fair_for_bid in order_depth.sell_orders.keys():
#                 available_ask_volume = abs(order_depth.sell_orders[fair_for_bid])
#                 clear_quantity_needed = abs(position_after_take)
#                 clear_quantity_possible = min(available_ask_volume, clear_quantity_needed)
#                 sent_quantity = min(buy_capacity_before_clear, clear_quantity_possible)
#                 if sent_quantity > 0:
#                     orders.append(Order(product, fair_for_bid, abs(sent_quantity)))
#                     cleared_buy_volume += abs(sent_quantity)
#                     # logger.print(f"CLEARING SHORT {product}: Buying {sent_quantity} @ {fair_for_bid}")

#         return buy_order_volume + cleared_buy_volume, sell_order_volume + cleared_sell_volume


#     # --- Strategy for RAINFOREST_RESIN (Stable Value) ---
#     def resin_orders(self, order_depth: OrderDepth, fair_value: int, position: int) -> List[Order]:
#         """Generates orders for RAINFOREST_RESIN based on a fixed fair value."""
#         # (Code is the same as in imc_tutorial_algo_v1, but uses logger.print for debug logs if uncommented)
#         orders: List[Order] = []
#         product = "RAINFOREST_RESIN"
#         position_limit = self.position_limit_resin
#         market_make_width = 1

#         buy_order_volume_iteration = 0
#         sell_order_volume_iteration = 0

#         best_ask = min(order_depth.sell_orders.keys()) if len(order_depth.sell_orders) > 0 else None
#         best_bid = max(order_depth.buy_orders.keys()) if len(order_depth.buy_orders) > 0 else None

#         if best_ask is not None and best_ask < fair_value:
#             best_ask_amount = abs(order_depth.sell_orders[best_ask])
#             quantity_to_buy = min(best_ask_amount, position_limit - position)
#             if quantity_to_buy > 0:
#                 orders.append(Order(product, best_ask, quantity_to_buy))
#                 # logger.print(f"TAKE BUY {product}: {quantity_to_buy} @ {best_ask} (FV: {fair_value})")
#                 buy_order_volume_iteration += quantity_to_buy

#         if best_bid is not None and best_bid > fair_value:
#             best_bid_amount = order_depth.buy_orders[best_bid]
#             quantity_to_sell = min(best_bid_amount, position_limit + position)
#             if quantity_to_sell > 0:
#                 orders.append(Order(product, best_bid, -abs(quantity_to_sell)))
#                 # logger.print(f"TAKE SELL {product}: {quantity_to_sell} @ {best_bid} (FV: {fair_value})")
#                 sell_order_volume_iteration += quantity_to_sell

#         buy_order_volume_iteration, sell_order_volume_iteration = self.clear_position_order(
#             orders, order_depth, position, position_limit, product,
#             buy_order_volume_iteration, sell_order_volume_iteration, fair_value, market_make_width
#         )

#         current_pos_after_potential_trades = position + buy_order_volume_iteration - sell_order_volume_iteration
#         buy_capacity_remaining = position_limit - current_pos_after_potential_trades
#         sell_capacity_remaining = position_limit + current_pos_after_potential_trades

#         if buy_capacity_remaining > 0:
#             buy_price = fair_value - market_make_width
#             orders.append(Order(product, buy_price, buy_capacity_remaining))
#             # logger.print(f"MAKE BUY {product}: {buy_capacity_remaining} @ {buy_price}")

#         if sell_capacity_remaining > 0:
#             sell_price = fair_value + market_make_width
#             orders.append(Order(product, sell_price, -abs(sell_capacity_remaining)))
#             # logger.print(f"MAKE SELL {product}: {sell_capacity_remaining} @ {sell_price}")

#         return orders

#     # --- Strategy for KELP (Fluctuating Value) ---
#     def kelp_orders(self, order_depth: OrderDepth, timespan: int, position: int) -> List[Order]:
#         """Generates orders for KELP based on a dynamically calculated fair value."""
#         # (Code is the same as in imc_tutorial_algo_v1, but uses logger.print for debug logs if uncommented)
#         orders: List[Order] = []
#         product = "KELP"
#         position_limit = self.position_limit_kelp
#         market_make_width = 2
#         aggressive_take_width = 1

#         buy_order_volume_iteration = 0
#         sell_order_volume_iteration = 0

#         fair_value = None
#         if len(order_depth.sell_orders) > 0 and len(order_depth.buy_orders) > 0:
#             best_ask = min(order_depth.sell_orders.keys())
#             best_bid = max(order_depth.buy_orders.keys())
#             if best_ask > best_bid:
#                  mid_price = (best_ask + best_bid) / 2
#                  self.kelp_data_points.append(mid_price)
#                  if len(self.kelp_data_points) > timespan:
#                      self.kelp_data_points = self.kelp_data_points[-timespan:]
#                  if len(self.kelp_data_points) > 0:
#                      fair_value = sum(self.kelp_data_points) / len(self.kelp_data_points)
#                      # logger.print(f"KELP Fair Value Estimate: {fair_value:.2f}")
#             else:
#                  fair_value = (best_ask + best_bid) / 2
#                  # logger.print(f"Warning: KELP best bid {best_bid} >= best ask {best_ask}. Using mid: {fair_value}")

#         if fair_value is not None:
#             best_ask = min(order_depth.sell_orders.keys())
#             best_bid = max(order_depth.buy_orders.keys())

#             if best_ask <= fair_value - aggressive_take_width:
#                 best_ask_amount = abs(order_depth.sell_orders[best_ask])
#                 quantity_to_buy = min(best_ask_amount, position_limit - position)
#                 if quantity_to_buy > 0:
#                     orders.append(Order(product, best_ask, quantity_to_buy))
#                     # logger.print(f"TAKE BUY {product}: {quantity_to_buy} @ {best_ask} (FV: {fair_value:.2f})")
#                     buy_order_volume_iteration += quantity_to_buy

#             if best_bid >= fair_value + aggressive_take_width:
#                 best_bid_amount = order_depth.buy_orders[best_bid]
#                 quantity_to_sell = min(best_bid_amount, position_limit + position)
#                 if quantity_to_sell > 0:
#                     orders.append(Order(product, best_bid, -abs(quantity_to_sell)))
#                     # logger.print(f"TAKE SELL {product}: {quantity_to_sell} @ {best_bid} (FV: {fair_value:.2f})")
#                     sell_order_volume_iteration += quantity_to_sell

#             buy_order_volume_iteration, sell_order_volume_iteration = self.clear_position_order(
#                 orders, order_depth, position, position_limit, product,
#                 buy_order_volume_iteration, sell_order_volume_iteration, fair_value, market_make_width
#             )

#             current_pos_after_potential_trades = position + buy_order_volume_iteration - sell_order_volume_iteration
#             buy_capacity_remaining = position_limit - current_pos_after_potential_trades
#             sell_capacity_remaining = position_limit + current_pos_after_potential_trades

#             if buy_capacity_remaining > 0:
#                 buy_price = math.floor(fair_value - market_make_width)
#                 orders.append(Order(product, buy_price, buy_capacity_remaining))
#                 # logger.print(f"MAKE BUY {product}: {buy_capacity_remaining} @ {buy_price}")

#             if sell_capacity_remaining > 0:
#                 sell_price = math.ceil(fair_value + market_make_width)
#                 orders.append(Order(product, sell_price, -abs(sell_capacity_remaining)))
#                 # logger.print(f"MAKE SELL {product}: {sell_capacity_remaining} @ {sell_price}")

#         return orders

#     # --- Main Run Method ---
#     def run(self, state: TradingState) -> (Dict[str, List[Order]], int, str):
#         """
#         Main entry point for the trading logic called by the simulation.
#         Uses the custom logger for output.
#         """
#         # Use logger.print for any diagnostic information
#         logger.print(f"--- Timestamp: {state.timestamp} ---")

#         result: Dict[str, List[Order]] = {}

#         # --- Define Strategy Parameters ---
#         # ** THIS IS A GUESS - ADJUST BASED ON SAMPLE DATA / OBSERVATION **
#         resin_fair_value_estimate = 7500 # Placeholder - MUST BE ADJUSTED

#         kelp_moving_avg_timespan = 15 # Look at the last N mid-prices for fair value average

#         # --- Load Trader State ---
#         loaded_state = None
#         if state.traderData:
#             try:
#                 loaded_state = jsonpickle.decode(state.traderData)
#                 if isinstance(loaded_state, dict) and 'kelp_data_points' in loaded_state:
#                      self.kelp_data_points = loaded_state['kelp_data_points']
#                      if not isinstance(self.kelp_data_points, list):
#                          logger.print("Warning: Decoded kelp_data_points is not a list, resetting.")
#                          self.kelp_data_points = []
#                 else:
#                     logger.print(f"Warning: traderData has unexpected format or missing keys: {state.traderData}")
#                     self.kelp_data_points = []
#             except Exception as e:
#                 logger.print(f"Error decoding traderData '{state.traderData}': {e}. Resetting state.")
#                 self.kelp_data_points = []
#         else:
#              self.kelp_data_points = []
#              logger.print("traderData is empty, initializing state.")

#         # --- Process Each Product ---
#         for product in state.order_depths:
#             order_depth = state.order_depths[product]
#             position = state.position.get(product, 0)
#             logger.print(f"Processing {product}: Current Position = {position}")

#             if product == "RAINFOREST_RESIN":
#                 resin_orders_list = self.resin_orders(order_depth, resin_fair_value_estimate, position)
#                 result[product] = resin_orders_list
#                 logger.print(f"  RESIN Orders Generated: {len(resin_orders_list)}")

#             elif product == "KELP":
#                 kelp_orders_list = self.kelp_orders(order_depth, kelp_moving_avg_timespan, position)
#                 result[product] = kelp_orders_list
#                 logger.print(f"  KELP Orders Generated: {len(kelp_orders_list)}")

#         # --- Prepare Trader State for Next Iteration ---
#         trader_state_to_save = {'kelp_data_points': self.kelp_data_points}
#         traderData_out = jsonpickle.encode(trader_state_to_save)

#         # --- Set Conversions ---
#         conversions = 0 # No conversion logic for tutorial

#         # --- Flush Logs ---
#         # This is the crucial step: call logger.flush at the end.
#         # It will print the compressed/truncated JSON log string to standard output.
#         logger.flush(state, result, conversions, traderData_out)

#         # The return statement remains the same
#         return result, conversions, traderData_out

