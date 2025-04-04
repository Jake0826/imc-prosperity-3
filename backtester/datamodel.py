"""
Data Model Module

This module defines the core data structures used throughout the backtesting engine.
It includes classes for representing orders, trades, order books, and trading state.
These classes form the foundation of the trading simulation system.
"""

import json
from typing import Dict, List
from json import JSONEncoder
import jsonpickle

# Type aliases for better code readability
Time = int
Symbol = str
Product = str
Position = int
UserId = str
ObservationValue = int


class Listing:
    """
    Represents a tradable product listing.

    Contains information about a product that can be traded, including
    its symbol, product type, and denomination currency.
    """

    def __init__(self, symbol: Symbol, product: Product, denomination: Product):
        """
        Initialize a product listing.

        Args:
            symbol (Symbol): Trading symbol for the product
            product (Product): Product identifier
            denomination (Product): Currency or unit of denomination
        """
        self.symbol = symbol
        self.product = product
        self.denomination = denomination


class ConversionObservation:
    """
    Represents market observations for product conversion opportunities.

    Contains various market metrics that affect product conversion
    profitability, such as prices, fees, and market conditions.
    """

    def __init__(self, bidPrice: float, askPrice: float, transportFees: float, exportTariff: float, importTariff: float, sugarPrice: float, sunlightIndex: float):
        """
        Initialize conversion market observations.

        Args:
            bidPrice (float): Current bid price
            askPrice (float): Current ask price
            transportFees (float): Cost of transporting goods
            exportTariff (float): Tariff for exporting goods
            importTariff (float): Tariff for importing goods
            sugarPrice (float): Current sugar price
            sunlightIndex (float): Index measuring sunlight conditions
        """
        self.bidPrice = bidPrice
        self.askPrice = askPrice
        self.transportFees = transportFees
        self.exportTariff = exportTariff
        self.importTariff = importTariff
        self.sugarPrice = sugarPrice
        self.sunlightIndex = sunlightIndex


class Observation:
    """
    Container for all market observations.

    Combines plain value observations and conversion observations
    into a single structure for easy access.
    """

    def __init__(self, plainValueObservations: Dict[Product, ObservationValue], conversionObservations: Dict[Product, ConversionObservation]) -> None:
        """
        Initialize market observations.

        Args:
            plainValueObservations (Dict[Product, ObservationValue]): Simple value observations
            conversionObservations (Dict[Product, ConversionObservation]): Conversion-related observations
        """
        self.plainValueObservations = plainValueObservations
        self.conversionObservations = conversionObservations

    def __str__(self) -> str:
        """Return a string representation of the observations."""
        return "(plainValueObservations: " + jsonpickle.encode(self.plainValueObservations) + ", conversionObservations: " + jsonpickle.encode(self.conversionObservations) + ")"


class Order:
    """
    Represents a trading order.

    Contains all necessary information for placing an order,
    including symbol, price, and quantity.
    """

    def __init__(self, symbol: Symbol, price: int, quantity: int) -> None:
        """
        Initialize a trading order.

        Args:
            symbol (Symbol): Trading symbol
            price (int): Order price
            quantity (int): Order quantity (positive for buy, negative for sell)
        """
        self.symbol = symbol
        self.price = price
        self.quantity = quantity

    def __str__(self) -> str:
        """Return a string representation of the order."""
        return "(" + self.symbol + ", " + str(self.price) + ", " + str(self.quantity) + ")"

    def __repr__(self) -> str:
        """Return a detailed string representation of the order."""
        return "(" + self.symbol + ", " + str(self.price) + ", " + str(self.quantity) + ")"


class OrderDepth:
    """
    Represents the current state of an order book.

    Maintains separate dictionaries for buy and sell orders,
    with prices as keys and quantities as values.
    """

    def __init__(self):
        """Initialize an empty order book."""
        self.buy_orders: Dict[int, int] = {}
        self.sell_orders: Dict[int, int] = {}


class Trade:
    """
    Represents an executed trade.

    Contains complete information about a trade, including
    participants, price, quantity, and timing.
    """

    def __init__(self, symbol: Symbol, price: int, quantity: int, buyer: UserId = None, seller: UserId = None, timestamp: int = 0) -> None:
        """
        Initialize a trade record.

        Args:
            symbol (Symbol): Trading symbol
            price (int): Trade price
            quantity (int): Trade quantity
            buyer (UserId, optional): Buyer's identifier
            seller (UserId, optional): Seller's identifier
            timestamp (int, optional): Time of trade execution
        """
        self.symbol = symbol
        self.price: int = price
        self.quantity: int = quantity
        self.buyer = buyer
        self.seller = seller
        self.timestamp = timestamp

    def __str__(self) -> str:
        """Return a string representation of the trade."""
        return "(" + self.symbol + ", " + self.buyer + " << " + self.seller + ", " + str(self.price) + ", " + str(self.quantity) + ", " + str(self.timestamp) + ")"

    def __repr__(self) -> str:
        """Return a detailed string representation of the trade."""
        return "(" + self.symbol + ", " + self.buyer + " << " + self.seller + ", " + str(self.price) + ", " + str(self.quantity) + ", " + str(self.timestamp) + ")"


class TradingState(object):
    """
    Represents the complete state of the trading environment.

    Contains all information needed for trading decisions,
    including order books, trades, positions, and market observations.
    """

    def __init__(self,
                 traderData: str,
                 timestamp: Time,
                 listings: Dict[Symbol, Listing],
                 order_depths: Dict[Symbol, OrderDepth],
                 own_trades: Dict[Symbol, List[Trade]],
                 market_trades: Dict[Symbol, List[Trade]],
                 position: Dict[Product, Position],
                 observations: Observation):
        """
        Initialize the trading state.

        Args:
            traderData (str): Trader-specific data
            timestamp (Time): Current simulation time
            listings (Dict[Symbol, Listing]): Available product listings
            order_depths (Dict[Symbol, OrderDepth]): Current order books
            own_trades (Dict[Symbol, List[Trade]]): Our executed trades
            market_trades (Dict[Symbol, List[Trade]]): All market trades
            position (Dict[Product, Position]): Current positions
            observations (Observation): Market observations
        """
        self.traderData = traderData
        self.timestamp = timestamp
        self.listings = listings
        self.order_depths = order_depths
        self.own_trades = own_trades
        self.market_trades = market_trades
        self.position = position
        self.observations = observations

    def toJSON(self):
        """Convert the trading state to a JSON string."""
        return json.dumps(self, default=lambda o: o.__dict__, sort_keys=True)


class ProsperityEncoder(JSONEncoder):
    """
    Custom JSON encoder for Prosperity trading objects.

    Handles serialization of trading-specific objects to JSON format.
    """

    def default(self, o):
        """Convert an object to its dictionary representation."""
        return o.__dict__
