import json
import math
from typing import Any, Dict, List, Optional, Tuple
from collections import deque

# Really not good


def norm_cdf(x: float) -> float:
    """Approximate standard normal CDF."""
    return (1.0 + math.erf(x / math.sqrt(2.0))) / 2.0


def norm_pdf(x: float) -> float:
    """Approximate standard normal PDF."""
    return math.exp(-x * x / 2.0) / math.sqrt(2.0 * math.pi)


def calculate_bs_price(St, K, TTE, r, vol):
    """Black–Scholes price for a European call option (placeholder)."""
    St, K, TTE, r, vol = map(float, [St, K, TTE, r, vol])
    if vol <= 1e-6 or TTE <= 1e-6:
        return max(0.0, St - K)
    if St <= 0 or K <= 0:
        return None
    try:
        d1 = (math.log(St / K) + (r + 0.5 * vol * vol) * TTE) / (vol * math.sqrt(TTE))
        d2 = d1 - vol * math.sqrt(TTE)
        return St * norm_cdf(d1) - K * math.exp(-r * TTE) * norm_cdf(d2)
    except:
        return None


def calculate_vega(St, K, TTE, r, vol):
    """Black–Scholes Vega."""
    St, K, TTE, r, vol = map(float, [St, K, TTE, r, vol])
    if vol <= 1e-6 or TTE <= 1e-6 or St <= 0 or K <= 0:
        return 0.0
    try:
        d1 = (math.log(St / K) + (r + 0.5 * vol * vol) * TTE) / (vol * math.sqrt(TTE))
        return St * norm_pdf(d1) * math.sqrt(TTE)
    except:
        return 0.0


def calculate_iv(St, Vt, K, TTE, r=0.0, max_iter=50, tol=1e-3):
    """
    Newton–Raphson implied vol for a European call.
    Returns None if it fails or if Vt < intrinsic value.
    """
    St, Vt, K, TTE, r = map(float, [St, Vt, K, TTE, r])
    min_price = max(0.0, St - K * math.exp(-r * TTE))
    if TTE <= 1e-6 or Vt < (min_price - tol):
        return None
    vol = 0.5
    for _ in range(max_iter):
        price = calculate_bs_price(St, K, TTE, r, vol)
        vega = calculate_vega(St, K, TTE, r, vol)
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


##############################################################################
#                                  Logger                                    #
##############################################################################


class Logger:
    """Lightweight logger that flushes in JSON at end of run()."""

    def __init__(self):
        self.logs = ""
        self.max_log_length = 3750

    def print(self, *objs, sep=" ", end="\n"):
        self.logs += sep.join(map(str, objs)) + end

    def flush(self, state, orders, conversions, trader_data):
        import json, sys

        try:
            out = [
                {"ts": getattr(state, "timestamp", None)},
                self._compress_orders(orders),
                conversions,
                trader_data,
                self.truncate(self.logs, self.max_log_length),
            ]
            print(json.dumps(out), file=sys.stdout)
        except Exception as e:
            print(f"LOGGER ERROR: {e}", file=sys.stderr)
        self.logs = ""

    def _compress_orders(self, orders):
        flattened = []
        for sym, arr in orders.items():
            for o in arr:
                flattened.append([sym, o.price, o.quantity])
        return flattened

    def truncate(self, txt, limit):
        if len(txt) <= limit:
            return txt
        return txt[: limit - 3] + "..."


logger = Logger()


class ProductData:
    """
    All product definitions. We skip the two highest-strike vouchers
    (10250, 10500), and we give 9500/9750/10000 bigger thresholds & smaller sizes.
    """

    RAINFOREST_RESIN = {
        "name": "RAINFOREST_RESIN",
        "type": "standard",
        "pos_limit": 50,
        "fair_value": 9998,  # from snippet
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
        "wma_weights": [0.03, 0.1, 0.87],  # example
        "fv_method": "wma",
        "base_edge": 1,
        "extreme_edge": 4,
        "zero_edge": 0,
        "position_threshold": 0.5,
        "max_order_size": 15,
        "position_reduction_threshold": 0.5,
    }

    PICNIC_BASKET1 = {
        "name": "PICNIC_BASKET1",
        "type": "basket",
        "pos_limit": 60,
        "components": {"CROISSANTS": 6, "JAMS": 3, "DJEMBES": 1},
        "arb_threshold": 40,
    }
    PICNIC_BASKET2 = {
        "name": "PICNIC_BASKET2",
        "type": "basket",
        "pos_limit": 100,
        "components": {"CROISSANTS": 4, "JAMS": 2},
        "arb_threshold": 40,
    }

    # Volcanic Rock “underlying”
    VOLCANIC_ROCK = {
        "name": "VOLCANIC_ROCK",
        "type": "standard",
        "pos_limit": 400,
        "fair_value": None,
        "sma_window": 10,
        "fv_method": "sma",
        "base_edge": 2,
        "extreme_edge": 4,
        "zero_edge": 1,
        "position_threshold": 0.5,
        "max_order_size": 50,
        "position_reduction_threshold": 0.7,
    }

    # The “options” we keep (9500, 9750, 10000):
    VOLCANIC_ROCK_VOUCHER_9500 = {
        "name": "VOLCANIC_ROCK_VOUCHER_9500",
        "type": "option",
        "pos_limit": 200,
        "strike": 9500,
        "expiry_days": 7,
        "option_threshold": 3.0,  # bigger threshold
        "max_order_size": 10,  # smaller trade size
    }
    VOLCANIC_ROCK_VOUCHER_9750 = {
        "name": "VOLCANIC_ROCK_VOUCHER_9750",
        "type": "option",
        "pos_limit": 200,
        "strike": 9750,
        "expiry_days": 7,
        "option_threshold": 3.0,
        "max_order_size": 10,
    }
    VOLCANIC_ROCK_VOUCHER_10000 = {
        "name": "VOLCANIC_ROCK_VOUCHER_10000",
        "type": "option",
        "pos_limit": 200,
        "strike": 10000,
        "expiry_days": 7,
        "option_threshold": 3.0,
        "max_order_size": 10,
    }
    # We omit 10250 & 10500


##############################################################################
#                               Trader Class                                 #
##############################################################################


class Trader:
    """
    A single class that:
     • Uses the snippet's "old_market_make" for RAINFOREST_RESIN
     • Trades the specified vouchers, skipping 10250 & 10500
     • Uses bigger thresholds for vouchers
     • Standard/basket logic for others
    """

    def __init__(self):
        # We only keep the 3 vouchers we want, skip 10250 & 10500:
        self.products = [
            ProductData.RAINFOREST_RESIN,
            ProductData.KELP,
            ProductData.SQUID_INK,
            ProductData.PICNIC_BASKET1,
            ProductData.PICNIC_BASKET2,
            ProductData.VOLCANIC_ROCK,
            ProductData.VOLCANIC_ROCK_VOUCHER_9500,
            ProductData.VOLCANIC_ROCK_VOUCHER_9750,
            ProductData.VOLCANIC_ROCK_VOUCHER_10000,
        ]

        # We'll store SMA/WMA histories, plus a deque for RAINFOREST “limit-hits”
        self.trader_data = {"sma_history": {}, "wma_history": {}}
        # We add a ring buffer for the resin logic
        self.resin_window = deque(maxlen=10)

        for pconf in self.products:
            nm = pconf["name"]
            if pconf.get("sma_window"):
                self.trader_data["sma_history"][nm] = []
            if pconf.get("wma_weights"):
                self.trader_data["wma_history"][nm] = []

        logger.print("Trader init with products:", [p["name"] for p in self.products])

    # --------------------- Book & Price Helpers --------------------- #
    def _best_bid_ask_mid(self, state, product_name):
        od = state.order_depths.get(product_name)
        if not od:
            return None, None, None
        best_bid = max(od.buy_orders) if od.buy_orders else None
        best_ask = min(od.sell_orders) if od.sell_orders else None
        mid_price = None
        if best_bid is not None and best_ask is not None and best_ask > best_bid:
            mid_price = 0.5 * (best_bid + best_ask)
        return best_bid, best_ask, mid_price

    # ---------------------- RAINFOREST LOGIC ------------------------ #
    def old_market_make(self, state, product_name, product_config, current_position):
        """
        The custom logic from your snippet for RAINFOREST_RESIN:
         - uses self.resin_window to track if we’re near limit
         - tries ‘liquidation’ or ‘passive making’ accordingly.
        """
        orders = []
        od = state.order_depths.get(product_name)
        if not od:
            return orders, current_position

        fair_value = product_config["fair_value"]  # e.g. 10000
        pos_limit = product_config["pos_limit"]

        # Update ring buffer with whether we’re near limit
        self.resin_window.append(abs(current_position) >= pos_limit * 0.95)

        # Basic condition checks
        soft_liquidate = False
        hard_liquidate = False
        if len(self.resin_window) == 10:
            hits = sum(self.resin_window)
            soft_liquidate = (
                hits >= 5 and self.resin_window[-1]
            )  # many hits recently & currently at limit
            hard_liquidate = hits == 10  # always at limit

        # Capacities
        to_buy_cap = pos_limit - current_position
        to_sell_cap = pos_limit + current_position

        # Base reference for “making”
        max_buy_price = fair_value - 1
        min_sell_price = fair_value + 1

        # Adjust edges if large position
        half_limit = pos_limit * 0.5
        if current_position > half_limit:
            max_buy_price = fair_value - 2
            min_sell_price = fair_value
        elif current_position < -half_limit:
            max_buy_price = fair_value
            min_sell_price = fair_value + 2

        # Sort sells ascending, buys descending
        sells = sorted(od.sell_orders.items())
        buys = sorted(od.buy_orders.items(), key=lambda x: x[0], reverse=True)

        # “Market-take” if profitable
        for pr, vol in sells:
            if to_buy_cap > 0 and pr <= max_buy_price:
                qty = min(to_buy_cap, abs(vol))
                orders.append(Order(product_name, pr, qty))
                to_buy_cap -= qty
                current_position += qty
            else:
                break
        for pr, vol in buys:
            if to_sell_cap > 0 and pr >= min_sell_price:
                qty = min(to_sell_cap, abs(vol))
                orders.append(Order(product_name, pr, -qty))
                to_sell_cap -= qty
                current_position -= qty
            else:
                break

        # Liquidation if needed
        if hard_liquidate:
            # forcibly flatten
            if to_buy_cap > 0:
                q = to_buy_cap
                orders.append(Order(product_name, fair_value, q))
                current_position += q
            if to_sell_cap > 0:
                q = to_sell_cap
                orders.append(Order(product_name, fair_value, -q))
                current_position -= q
        elif soft_liquidate:
            # partial flatten
            if to_buy_cap > 0:
                q = to_buy_cap
                orders.append(Order(product_name, fair_value - 1, q))
                current_position += q
            if to_sell_cap > 0:
                q = to_sell_cap
                orders.append(Order(product_name, fair_value + 1, -q))
                current_position -= q
        else:
            # Passive making
            if to_buy_cap > 0:
                bid_px = min(max_buy_price, min_sell_price - 1)
                if bid_px < min_sell_price:
                    orders.append(Order(product_name, bid_px, to_buy_cap))
                    current_position += to_buy_cap
            if to_sell_cap > 0:
                ask_px = max(min_sell_price, max_buy_price + 1)
                if ask_px > max_buy_price:
                    orders.append(Order(product_name, ask_px, -to_sell_cap))
                    current_position -= to_sell_cap

        return orders, current_position

    # --------------------- Basic SMA / WMA / MR  -------------------- #
    def calc_sma(self, state, product_name, window):
        bb, ba, mid = self._best_bid_ask_mid(state, product_name)
        hist = self.trader_data["sma_history"][product_name]
        if mid is None:
            if hist:
                return round(sum(hist) / len(hist))
            return None
        hist.append(mid)
        while len(hist) > window:
            hist.pop(0)
        return round(sum(hist) / len(hist))

    def calc_wma(self, state, product_name, weights):
        bb, ba, mid = self._best_bid_ask_mid(state, product_name)
        if mid is None:
            return None
        hist = self.trader_data["wma_history"][product_name]
        hist.append(mid)
        while len(hist) > len(weights):
            hist.pop(0)
        # Weighted sum
        if len(hist) == 0:
            return None
        val = 0.0
        if len(hist) == 3:
            val = weights[0] * hist[0] + weights[1] * hist[1] + weights[2] * hist[2]
        elif len(hist) == 2:
            ws = weights[1] + weights[2]
            val = (weights[1] * hist[0] + weights[2] * hist[1]) / (ws or 1)
        elif len(hist) == 1:
            val = hist[0]
        return round(val)

    def calc_mean_reversion(self, state, product_name, window, reversion):
        bb, ba, mid = self._best_bid_ask_mid(state, product_name)
        if mid is None:
            return None
        hist = self.trader_data["sma_history"][product_name]
        hist.append(mid)
        while len(hist) > window:
            hist.pop(0)
        if len(hist) < max(5, window // 2):
            return None
        sma = sum(hist) / len(hist)
        dev = mid - sma
        fv = mid - reversion * dev
        return round(fv)

    # --------------------- Standard Market-Take & Make ------------- #
    def market_take(self, state, product_name, pconf, curr_pos):
        orders = []
        od = state.order_depths.get(product_name)
        if not od:
            return orders, curr_pos
        fv = pconf.get("fair_value")
        if fv is None:
            return orders, curr_pos
        limit = pconf["pos_limit"]
        # Buy from asks if ask<fv
        asks = sorted(od.sell_orders.items())
        for pr, vol in asks:
            if pr >= fv:
                break
            can_buy = limit - curr_pos
            if can_buy <= 0:
                break
            size = min(can_buy, abs(vol))
            if size > 0:
                orders.append(Order(product_name, pr, size))
                curr_pos += size

        # Sell to bids if bid>fv
        bids = sorted(od.buy_orders.items(), reverse=True)
        for pr, vol in bids:
            if pr <= fv:
                break
            can_sell = limit + curr_pos
            if can_sell <= 0:
                break
            size = min(can_sell, abs(vol))
            if size > 0:
                orders.append(Order(product_name, pr, -size))
                curr_pos -= size

        return orders, curr_pos

    def market_make(self, product_name, pconf, curr_pos):
        orders = []
        fv = pconf.get("fair_value")
        if fv is None:
            return orders
        base_edge = pconf.get("base_edge", 1)
        extreme_edge = pconf.get("extreme_edge", 3)
        zero_edge = pconf.get("zero_edge", 0)
        limit = pconf["pos_limit"]
        pos_thresh = pconf.get("position_threshold", 0.5)
        max_size = pconf.get("max_order_size", 10)
        thresh_limit = limit * pos_thresh

        can_buy = limit - curr_pos
        can_sell = limit + curr_pos

        # If we’re large long/short, widen the quote
        if can_buy > 0:
            bid_edge = base_edge
            if abs(curr_pos) > thresh_limit:
                bid_edge = extreme_edge if curr_pos > 0 else zero_edge
            bid_px = fv - bid_edge
            size = min(can_buy, max_size)
            if size > 0:
                orders.append(Order(product_name, bid_px, size))

        if can_sell > 0:
            ask_edge = base_edge
            if abs(curr_pos) > thresh_limit:
                ask_edge = extreme_edge if curr_pos < 0 else zero_edge
            ask_px = fv + ask_edge
            size = min(can_sell, max_size)
            if size > 0:
                orders.append(Order(product_name, ask_px, -size))

        return orders

    # --------------------- Basket Pricing & Arb --------------------- #
    def basket_theo_range(self, state, basket_conf):
        comps = basket_conf.get("components", {})
        if not comps:
            return None, None
        # We'll build a “best guess” for the basket’s min (bid) & max (ask)
        total_bid, total_ask = 0.0, 0.0
        for sym, qty in comps.items():
            od = state.order_depths.get(sym)
            if not od or not od.buy_orders or not od.sell_orders:
                return None, None
            best_sym_bid = max(od.buy_orders)
            best_sym_ask = min(od.sell_orders)
            # Weighted by qty:
            total_bid += best_sym_bid * qty
            total_ask += best_sym_ask * qty
        return total_bid, total_ask

    def basket_arbitrage(
        self, state, basket_name, basket_conf, curr_pos, best_bid, best_ask
    ):
        """
        If basket ask < basket “theo_bid” - threshold => buy basket
        If basket bid > basket “theo_ask” + threshold => sell basket
        """
        orders = []
        od = state.order_depths.get(basket_name)
        if not od:
            return orders, curr_pos
        limit = basket_conf["pos_limit"]
        thr = basket_conf["arb_threshold"]
        can_buy = limit - curr_pos
        can_sell = limit + curr_pos

        if od.sell_orders:
            min_ask = min(od.sell_orders)
        else:
            min_ask = None
        if od.buy_orders:
            max_bid = max(od.buy_orders)
        else:
            max_bid = None

        # If the “basket” is underpriced vs comps => buy
        if min_ask is not None and best_bid is not None:
            # e.g. if min_ask < best_bid - thr
            if min_ask < (best_bid - thr):
                size = min(can_buy, abs(od.sell_orders[min_ask]))
                if size > 0:
                    orders.append(Order(basket_name, min_ask, size))
                    curr_pos += size

        # If basket is overpriced => sell
        if max_bid is not None and best_ask is not None:
            # e.g. if max_bid > best_ask + thr
            if max_bid > (best_ask + thr):
                size = min(can_sell, abs(od.buy_orders[max_bid]))
                if size > 0:
                    orders.append(Order(basket_name, max_bid, -size))
                    curr_pos -= size

        return orders, curr_pos

    # --------------------- Option Vol Trading ----------------------- #
    def option_vol_trading(
        self,
        state,
        product_name,
        pconf,
        curr_pos,
        underlying_price,
        time_to_expiry,
        avg_iv,
    ):
        orders = []
        if (
            underlying_price is None
            or time_to_expiry is None
            or time_to_expiry <= 1e-6
            or avg_iv is None
            or avg_iv <= 0
        ):
            return orders
        od = state.order_depths.get(product_name)
        if not od or (not od.buy_orders and not od.sell_orders):
            return orders
        strike = pconf["strike"]
        thr = pconf.get("option_threshold", 1.0)
        limit = pconf["pos_limit"]
        max_size = pconf.get("max_order_size", 10)

        buy_allow = limit - curr_pos
        sell_allow = limit + curr_pos

        theo_price = calculate_bs_price(
            underlying_price, strike, time_to_expiry, 0, avg_iv
        )
        if theo_price is None:
            return orders

        # Best ask < (theo-thr) => buy
        if od.sell_orders:
            best_ask = min(od.sell_orders)
            if best_ask < (theo_price - thr) and buy_allow > 0:
                vol_at_ask = abs(od.sell_orders[best_ask])
                qty = min(vol_at_ask, buy_allow, max_size)
                if qty > 0:
                    orders.append(Order(product_name, best_ask, qty))
                    logger.print(
                        f"BUY {product_name} {qty}@{best_ask} Theo={theo_price:.1f}"
                    )

        # Best bid > (theo+thr) => sell
        if od.buy_orders:
            best_bid = max(od.buy_orders)
            if best_bid > (theo_price + thr) and sell_allow > 0:
                vol_at_bid = abs(od.buy_orders[best_bid])
                qty = min(vol_at_bid, sell_allow, max_size)
                if qty > 0:
                    orders.append(Order(product_name, best_bid, -qty))
                    logger.print(
                        f"SELL {product_name} {qty}@{best_bid} Theo={theo_price:.1f}"
                    )

        return orders

    # --------------------- Main run() ------------------------------- #
    def run(self, state):
        """Main function invoked by the exchange each iteration."""
        # Load prior data
        self.trader_data = {"sma_history": {}, "wma_history": {}}
        if state.traderData:
            try:
                loaded = json.loads(state.traderData)
                if (
                    isinstance(loaded, dict)
                    and "sma_history" in loaded
                    and "wma_history" in loaded
                ):
                    self.trader_data = loaded
            except Exception as e:
                logger.print("Err loading traderData:", e)

        # Make sure we have arrays
        for pconf in self.products:
            nm = pconf["name"]
            if pconf.get("sma_window") and nm not in self.trader_data["sma_history"]:
                self.trader_data["sma_history"][nm] = []
            if pconf.get("wma_weights") and nm not in self.trader_data["wma_history"]:
                self.trader_data["wma_history"][nm] = []

        # Precompute underlying price & average implied vol
        underlying_symbol = "VOLCANIC_ROCK"
        underlying_price = None
        avg_iv = None
        time_to_expiry = None

        # If we trade any “option”:
        has_options = any(p.get("type") == "option" for p in self.products)

        # 1) Underlying price from an SMA on VOLCANIC_ROCK
        if underlying_symbol in state.order_depths:
            conf_rock = ProductData.VOLCANIC_ROCK
            # Use the same calc_sma from above
            window = conf_rock["sma_window"]
            underlying_price = self.calc_sma(state, underlying_symbol, window)

        # 2) Time to expiry ~ (7 days - day_passed)/252
        if has_options:
            init_days = 7
            day_len = 100000.0
            day_passed = state.timestamp / day_len
            days_left = max(0.0, init_days - day_passed)
            time_to_expiry = days_left / 252.0

        # 3) Average IV from the voucher mid-prices
        iv_list = []
        if underlying_price and time_to_expiry and time_to_expiry > 1e-6:
            for pcfg in self.products:
                if pcfg.get("type") == "option":
                    sym = pcfg["name"]
                    bb, ba, mid_v = self._best_bid_ask_mid(state, sym)
                    if mid_v is not None:
                        guess = calculate_iv(
                            underlying_price, mid_v, pcfg["strike"], time_to_expiry
                        )
                        if guess is not None:
                            iv_list.append(guess)
            if iv_list:
                avg_iv = sum(iv_list) / len(iv_list)
                logger.print(f"AvgIV from {len(iv_list)} vouchers: {avg_iv:.3f}")

        # Build results
        results = {}
        curr_positions = dict(state.position) if state.position else {}

        for pconf in self.products:
            name = pconf["name"]
            ptype = pconf.get("type", "standard")
            pos = curr_positions.get(name, 0)
            od = state.order_depths.get(name)
            if not od:
                results[name] = []
                continue

            orders = []

            # Step 1: compute fair_value if standard
            if ptype == "standard":
                fv_method = pconf.get("fv_method")
                if name == ProductData.RAINFOREST_RESIN["name"]:
                    # We do “old_market_make” logic from snippet
                    # with a stable fair_value from config
                    # (We could do separate for KELP if we want, or skip.)
                    # The function returns (orders, new_pos)
                    some_orders, newpos = self.old_market_make(state, name, pconf, pos)
                    orders.extend(some_orders)
                else:
                    # If it’s not RAINFOREST, we do normal logic
                    fv = None
                    if fv_method == "sma":
                        w = pconf["sma_window"]
                        fv = self.calc_sma(state, name, w)
                    elif fv_method == "wma":
                        fv = self.calc_wma(state, name, pconf["wma_weights"])
                    elif fv_method == "mean_reversion":
                        fv = self.calc_mean_reversion(
                            state,
                            name,
                            pconf["sma_window"],
                            pconf["reversion_strength"],
                        )
                    if fv is not None:
                        pconf["fair_value"] = fv
                        take, p_after = self.market_take(state, name, pconf, pos)
                        orders.extend(take)
                        mk = self.market_make(name, pconf, p_after)
                        orders.extend(mk)

            # Step 2: if basket
            elif ptype == "basket":
                bid_est, ask_est = self.basket_theo_range(state, pconf)
                if bid_est is not None and ask_est is not None:
                    arb, _newpos = self.basket_arbitrage(
                        state, name, pconf, pos, bid_est, ask_est
                    )
                    orders.extend(arb)

            # Step 3: if option
            elif ptype == "option":
                opt_orders = self.option_vol_trading(
                    state, name, pconf, pos, underlying_price, time_to_expiry, avg_iv
                )
                orders.extend(opt_orders)

            results[name] = orders

        # No conversions
        conversions = 0
        # Save trader data
        out_data = "{}"
        try:
            out_data = json.dumps(self.trader_data)
        except Exception as e:
            logger.print("Error dumping traderData:", e)

        logger.flush(state, results, conversions, out_data)
        return results, conversions, out_data


##############################################################################
# Below are minimal definitions for Order, Trade, etc. (from your datamodel).
# If your environment already provides them, you can omit these.
##############################################################################


class Order:
    def __init__(self, symbol, price, quantity):
        self.symbol = symbol
        self.price = price
        self.quantity = quantity


class Trade:
    def __init__(self, symbol, price, quantity, buyer=None, seller=None, timestamp=0):
        self.symbol = symbol
        self.price = price
        self.quantity = quantity
        self.buyer = buyer
        self.seller = seller
        self.timestamp = timestamp


class OrderDepth:
    def __init__(self):
        self.buy_orders = {}
        self.sell_orders = {}


class TradingState:
    def __init__(
        self,
        traderData,
        timestamp,
        listings,
        order_depths,
        own_trades,
        market_trades,
        position,
        observations,
    ):
        self.traderData = traderData
        self.timestamp = timestamp
        self.listings = listings
        self.order_depths = order_depths
        self.own_trades = own_trades
        self.market_trades = market_trades
        self.position = position
        self.observations = observations
