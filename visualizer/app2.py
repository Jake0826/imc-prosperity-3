import streamlit as st
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import re
import ast
import io


def parse_log_file(uploaded_file):
    """Parse the uploaded log file and extract trading data."""
    content = uploaded_file.read().decode('utf-8')

    # Initialize data structures
    timestamps = []
    pnl_data = {}
    positions_data = {}
    order_books = {}
    market_trades = {}
    submitted_orders = {}
    filled_orders = {}

    # Compile regex patterns once (improves performance)
    timestamp_pattern = re.compile(r"===== Timestamp: (\d+) =====")
    pnl_pattern = re.compile(r"Current PnL: (.*?)\n")
    positions_pattern = re.compile(r"Current Positions: (.*?)\n")
    orderbook_pattern = re.compile(r"OrderBook: (.*?)\n")
    market_trades_pattern = re.compile(r"Market Trades: (.*?)\n")
    submitted_orders_pattern = re.compile(r"Submitted Orders: (.*?)\n")
    filled_orders_pattern = re.compile(r"Filled Orders: (.*?)\n")

    # Split content by timestamps more efficiently
    sections = timestamp_pattern.split(content)

    # Process each section
    for i in range(1, len(sections), 2):
        timestamp = int(sections[i])
        section_content = sections[i+1]
        timestamps.append(timestamp)

        # Extract data with a helper function to reduce code duplication
        def extract_data(pattern, data_dict, section_name):
            match = pattern.search(section_content)
            if match:
                try:
                    data_str = match.group(1).strip()
                    data_dict[timestamp] = ast.literal_eval(data_str)
                except Exception:
                    # Skip detailed error logging for speed
                    data_dict[timestamp] = {}

        # Extract all data using the helper function
        extract_data(pnl_pattern, pnl_data, "PnL")
        extract_data(positions_pattern, positions_data, "Positions")
        extract_data(orderbook_pattern, order_books, "OrderBook")
        extract_data(market_trades_pattern, market_trades, "Market Trades")
        extract_data(submitted_orders_pattern,
                     submitted_orders, "Submitted Orders")
        extract_data(filled_orders_pattern, filled_orders, "Filled Orders")

    # Convert to DataFrames - consider doing this lazily if not needed immediately
    pnl_df = pd.DataFrame.from_dict(pnl_data, orient='index')
    positions_df = pd.DataFrame.from_dict(positions_data, orient='index')

    # Extract product symbols more efficiently
    products = set()
    for ob in order_books.values():
        products.update(ob.keys())

    return {
        'timestamps': timestamps,
        'pnl_df': pnl_df,
        'positions_df': positions_df,
        'order_books': order_books,
        'market_trades': market_trades,
        'submitted_orders': submitted_orders,
        'filled_orders': filled_orders,
        'products': list(products)
    }


def calculate_unrealized_pnl(positions_df, order_books, timestamps):
    """Calculate unrealized PnL based on current positions and mid prices."""
    unrealized_pnl = {}

    # Dictionary to store the last known mid price for each product
    last_mid_prices = {}

    for timestamp in timestamps:
        if timestamp in positions_df.index and timestamp in order_books:
            positions = positions_df.loc[timestamp]
            order_book = order_books[timestamp]

            product_unrealized = {}
            for product in positions.index:
                if product in order_book and positions[product] != 0:
                    # Get mid price from order book
                    product_ob = order_book[product]
                    buy_orders = product_ob.get('buy_orders', {})
                    sell_orders = product_ob.get('sell_orders', {})

                    # Find best bid and best ask
                    best_bid = max(buy_orders.keys()) if buy_orders else None
                    best_ask = min(sell_orders.keys()) if sell_orders else None

                    # Calculate mid price
                    if best_bid is not None and best_ask is not None:
                        mid_price = (best_bid + best_ask) / 2
                        # Store this mid price for future use
                        last_mid_prices[product] = mid_price
                    else:
                        # Use the last known mid price if available
                        mid_price = last_mid_prices.get(product)

                    # Calculate unrealized PnL
                    if mid_price is not None:
                        # Unrealized PnL = position * mid_price
                        # For short positions, this will be negative
                        product_unrealized[product] = positions[product] * mid_price
                    else:
                        # If we don't have any mid price data, set to 0
                        product_unrealized[product] = 0
                else:
                    product_unrealized[product] = 0

            unrealized_pnl[timestamp] = product_unrealized

    return pd.DataFrame.from_dict(unrealized_pnl, orient='index')


def main():
    st.set_page_config(
        layout="wide", page_title="Backtest Dashboard", page_icon="📈")

    # Custom CSS for better UI
    st.markdown("""
    <style>
    .main {
        padding: 0rem 1rem;
    }
    .stDataFrame {
        border: 1px solid #e6e9ef;
        border-radius: 4px;
    }
    .stButton>button {
        background-color: #4c78a8;
        color: white;
        border-radius: 4px;
    }
    h1, h2, h3 {
        color: #1f77b4;
    }
    .product-section {
        background-color: #f8f9fa;
        border-radius: 5px;
        padding: 10px;
        margin-bottom: 20px;
    }
    </style>
    """, unsafe_allow_html=True)

    st.title("Backtest Dashboard")

    uploaded_file = st.file_uploader("Choose a log file", type=["txt", "log"])

    if uploaded_file is not None:
        # Parse the log file
        data = parse_log_file(uploaded_file)

        # Get the data
        timestamps = data['timestamps']
        pnl_df = data['pnl_df']
        positions_df = data['positions_df']
        order_books = data['order_books']
        market_trades = data['market_trades']
        submitted_orders = data['submitted_orders']
        filled_orders = data['filled_orders']
        products = data['products']

        # Calculate unrealized PnL
        unrealized_pnl_df = calculate_unrealized_pnl(
            positions_df, order_books, timestamps)

        # Calculate total PnL (realized + unrealized) for each product
        total_pnl_df = pnl_df.copy()
        total_pnl_df['Total'] = 0
        for product in products:
            if product in unrealized_pnl_df.columns:
                total_pnl_df[product] = pnl_df[product] + \
                    unrealized_pnl_df[product]
                total_pnl_df['Total'] += total_pnl_df[product]

        # Add download buttons for all data
        if uploaded_file is not None:
            # Create a container for download buttons
            download_container = st.container()

            with download_container:
                st.markdown("### Download Data")
                col1, col2, col3, col4 = st.columns(4)

                with col1:
                    if st.button("Download Positions"):
                        # Create a DataFrame for all positions
                        all_positions_data = []
                        for timestamp in timestamps:
                            if timestamp in positions_df.index:
                                positions = positions_df.loc[timestamp]
                                for product in products:
                                    if product in positions:
                                        all_positions_data.append({
                                            'Timestamp': timestamp,
                                            'Product': product,
                                            'Position': positions[product]
                                        })

                        all_positions_df = pd.DataFrame(all_positions_data)

                        # Convert to CSV
                        csv = all_positions_df.to_csv(index=False)

                        # Create download button
                        st.download_button(
                            label="Download Positions CSV",
                            data=csv,
                            file_name="positions.csv",
                            mime="text/csv"
                        )

                with col2:
                    if st.button("Download PnL"):
                        # Create a DataFrame for all PnL
                        all_pnl_data = []
                        for timestamp in timestamps:
                            if timestamp in total_pnl_df.index:
                                pnl = total_pnl_df.loc[timestamp]
                                for product in products:
                                    if product in pnl:
                                        all_pnl_data.append({
                                            'Timestamp': timestamp,
                                            'Product': product,
                                            'PnL': pnl[product]
                                        })

                        all_pnl_df = pd.DataFrame(all_pnl_data)

                        # Convert to CSV
                        csv = all_pnl_df.to_csv(index=False)

                        # Create download button
                        st.download_button(
                            label="Download PnL CSV",
                            data=csv,
                            file_name="pnl.csv",
                            mime="text/csv"
                        )

                with col3:
                    if st.button("Download Own Trades"):
                        # Create a DataFrame for all own trades
                        all_trades_data = []
                        for timestamp in timestamps:
                            if timestamp in filled_orders:
                                filled_orders_data = filled_orders[timestamp]
                                for product, orders in filled_orders_data.items():
                                    for order in orders:
                                        all_trades_data.append({
                                            'Timestamp': timestamp,
                                            'Product': product,
                                            'Side': 'BUY' if str(order.get('buyer', '')).upper() in ['YOU', 'SUBMISSION'] else 'SELL' if str(order.get('seller', '')).upper() in ['YOU', 'SUBMISSION'] else 'N/A',
                                            'Time': order.get('timestamp', 'N/A'),
                                            'Price': order.get('price', 'N/A'),
                                            'Quantity': order.get('quantity', 'N/A'),
                                            'Order ID': order.get('order_id', 'N/A')
                                        })

                        all_trades_df = pd.DataFrame(all_trades_data)

                        # Convert to CSV
                        csv = all_trades_df.to_csv(index=False)

                        # Create download button
                        st.download_button(
                            label="Download Own Trades CSV",
                            data=csv,
                            file_name="own_trades.csv",
                            mime="text/csv"
                        )

                with col4:
                    if st.button("Download Market Trades"):
                        # Create a DataFrame for all market trades
                        all_market_trades_data = []
                        for timestamp in timestamps:
                            if timestamp in market_trades:
                                market_trades_data = market_trades[timestamp]
                                for product, trades in market_trades_data.items():
                                    for trade in trades:
                                        all_market_trades_data.append({
                                            'Timestamp': timestamp,
                                            'Product': product,
                                            'Time': trade.get('timestamp', 'N/A'),
                                            'Quantity': trade.get('quantity', 'N/A'),
                                            'Price': trade.get('price', 'N/A'),
                                            'Trade ID': trade.get('trade_id', 'N/A')
                                        })

                        all_market_trades_df = pd.DataFrame(
                            all_market_trades_data)

                        # Convert to CSV
                        csv = all_market_trades_df.to_csv(index=False)

                        # Create download button
                        st.download_button(
                            label="Download Market Trades CSV",
                            data=csv,
                            file_name="market_trades.csv",
                            mime="text/csv"
                        )

        # Create a container for the overview
        overview_container = st.container()

        with overview_container:
            # Create two columns for the main charts
            col1, col2 = st.columns(2)

            with col1:
                st.subheader("Total PnL by Product")
                fig_pnl, ax_pnl = plt.subplots(figsize=(10, 6))
                for product in products:
                    if product in total_pnl_df.columns:
                        ax_pnl.plot(
                            timestamps, total_pnl_df[product], label=product)

                # Add total PnL line
                ax_pnl.plot(
                    timestamps, total_pnl_df['Total'], label='Total', linewidth=2, color='black')

                ax_pnl.set_xlabel("Timestamp")
                ax_pnl.set_ylabel("Total PnL")
                ax_pnl.legend()
                ax_pnl.grid(True)
                st.pyplot(fig_pnl, use_container_width=True)

            with col2:
                st.subheader("Positions by Product")
                fig_pos, ax_pos = plt.subplots(figsize=(10, 6))
                for product in products:
                    if product in positions_df.columns:
                        ax_pos.plot(
                            timestamps, positions_df[product], label=product)
                ax_pos.set_xlabel("Timestamp")
                ax_pos.set_ylabel("Position Size")
                ax_pos.legend()
                ax_pos.grid(True)
                st.pyplot(fig_pos, use_container_width=True)

        # Create a container for product-specific charts
        st.subheader("Product Details")

        # Create a container for all products
        all_products_container = st.container()

        with all_products_container:
            # Create a row for each product
            for product in products:
                # Create a container for the product
                product_container = st.container()

                with product_container:
                    # Add a divider between products
                    st.markdown("---")

                    # Create a header for the product
                    st.markdown(f"### {product}")

                    # Create two columns for price and volume charts
                    col1, col2 = st.columns(2)

                    with col1:
                        st.markdown(f"**Price Chart**")

                        # Calculate bid, ask, and mid prices for the product
                        bid_prices = []
                        ask_prices = []
                        mid_prices = []

                        # Store bid and ask levels for each timestamp
                        bid_levels = []
                        ask_levels = []

                        for timestamp in timestamps:
                            if timestamp in order_books and product in order_books[timestamp]:
                                product_ob = order_books[timestamp][product]
                                buy_orders = product_ob.get('buy_orders', {})
                                sell_orders = product_ob.get('sell_orders', {})

                                # Sort buy orders by price (descending)
                                sorted_bids = sorted(
                                    buy_orders.items(), reverse=True)
                                # Sort sell orders by price (ascending)
                                sorted_asks = sorted(sell_orders.items())

                                # Get top 5 bid levels
                                top_bids = sorted_bids[:5] if sorted_bids else [
                                ]
                                # Get top 5 ask levels
                                top_asks = sorted_asks[:5] if sorted_asks else [
                                ]

                                # Store bid levels
                                bid_levels.append(top_bids)
                                # Store ask levels
                                ask_levels.append(top_asks)

                                # Get best bid and ask
                                best_bid = top_bids[0][0] if top_bids else None
                                best_ask = top_asks[0][0] if top_asks else None

                                bid_prices.append(best_bid)
                                ask_prices.append(best_ask)

                                if best_bid is not None and best_ask is not None:
                                    mid_prices.append(
                                        (best_bid + best_ask) / 2)
                                else:
                                    mid_prices.append(None)
                            else:
                                bid_levels.append([])
                                ask_levels.append([])
                                bid_prices.append(None)
                                ask_prices.append(None)
                                mid_prices.append(None)

                        # Plot the price chart
                        fig_price, ax_price = plt.subplots(figsize=(10, 5))

                        # Define colors for different bid and ask levels
                        bid_colors = ['#1a9850', '#91cf60', '#d9ef8b',
                                      '#ffffbf', '#fee08b']  # Green shades
                        ask_colors = ['#d73027', '#fc8d59', '#fee08b',
                                      '#ffffbf', '#d9ef8b']  # Red shades

                        # Plot bid prices
                        ax_price.plot(timestamps, bid_prices, label='Bid1',
                                      color=bid_colors[0], alpha=0.7)

                        # Plot ask prices
                        ax_price.plot(timestamps, ask_prices, label='Ask1',
                                      color=ask_colors[0], alpha=0.7)

                        # Plot mid prices
                        ax_price.plot(timestamps, mid_prices, label='Mid Price',
                                      color='blue', linestyle='--', alpha=0.7)

                        # Plot additional bid levels
                        for level in range(1, 3):  # Only show bid 1-3
                            level_bids = [bids[level][0] if len(
                                bids) > level else None for bids in bid_levels]
                            ax_price.plot(timestamps, level_bids,
                                          label=f'Bid{level+1}',
                                          color=bid_colors[level], alpha=0.8, linestyle='-')

                        # Plot additional ask levels
                        for level in range(1, 3):  # Only show ask 1-3
                            level_asks = [asks[level][0] if len(
                                asks) > level else None for asks in ask_levels]
                            ax_price.plot(timestamps, level_asks,
                                          label=f'Ask{level+1}',
                                          color=ask_colors[level], alpha=0.8, linestyle='-')

                        ax_price.set_xlabel("Timestamp")
                        ax_price.set_ylabel("Price")
                        ax_price.legend()
                        ax_price.grid(True)

                        # Add interactive features
                        ax_price.set_title(f"{product} Price Chart")

                        # Add hover annotations
                        def hover(event):
                            if event.inaxes == ax_price:
                                cont, ind = sc.contains(event)
                                if cont:
                                    pos = sc.get_offsets()[ind["ind"][0]]
                                    ax_price.annotate(f"Price: {pos[1]:.2f}",
                                                      xy=(event.x, event.y),
                                                      xytext=(10, 10), textcoords='offset points',
                                                      bbox=dict(
                                                          boxstyle='round,pad=0.5', fc='yellow', alpha=0.5),
                                                      arrowprops=dict(arrowstyle='->', connectionstyle='arc3,rad=0'))
                                    fig_price.canvas.draw_idle()

                        # Create scatter points for hover
                        sc = ax_price.scatter(timestamps, bid_prices, alpha=0)
                        fig_price.canvas.mpl_connect(
                            "motion_notify_event", hover)

                        st.pyplot(fig_price, use_container_width=True)

                    with col2:
                        st.markdown(f"**Volume Chart**")

                        # Calculate bid and ask volumes for the product
                        bid_volumes = []
                        ask_volumes = []

                        # Store bid and ask volumes for each level
                        bid_level_volumes = [[] for _ in range(5)]
                        ask_level_volumes = [[] for _ in range(5)]

                        for timestamp in timestamps:
                            if timestamp in order_books and product in order_books[timestamp]:
                                product_ob = order_books[timestamp][product]
                                buy_orders = product_ob.get('buy_orders', {})
                                sell_orders = product_ob.get('sell_orders', {})

                                # Sort buy orders by price (descending)
                                sorted_bids = sorted(
                                    buy_orders.items(), reverse=True)
                                # Sort sell orders by price (ascending)
                                sorted_asks = sorted(sell_orders.items())

                                # Get top 5 bid levels
                                top_bids = sorted_bids[:5] if sorted_bids else [
                                ]
                                # Get top 5 ask levels
                                top_asks = sorted_asks[:5] if sorted_asks else [
                                ]

                                # Calculate total bid volume
                                total_bid_volume = sum(
                                    abs(qty) for _, qty in top_bids)
                                # Calculate total ask volume
                                total_ask_volume = sum(
                                    abs(qty) for _, qty in top_asks)

                                bid_volumes.append(total_bid_volume)
                                ask_volumes.append(total_ask_volume)

                                # Store bid level volumes
                                for level in range(5):
                                    if level < len(top_bids):
                                        bid_level_volumes[level].append(
                                            abs(top_bids[level][1]))
                                    else:
                                        bid_level_volumes[level].append(0)

                                # Store ask level volumes
                                for level in range(5):
                                    if level < len(top_asks):
                                        ask_level_volumes[level].append(
                                            abs(top_asks[level][1]))
                                    else:
                                        ask_level_volumes[level].append(0)
                            else:
                                bid_volumes.append(0)
                                ask_volumes.append(0)

                                # Store zero volumes for all levels
                                for level in range(5):
                                    bid_level_volumes[level].append(0)
                                    ask_level_volumes[level].append(0)

                        # Plot the volume chart
                        fig_volume, ax_volume = plt.subplots(figsize=(10, 5))

                        # Plot bid volumes
                        ax_volume.plot(timestamps, bid_volumes,
                                       label='Bid1 Volume',
                                       color=bid_colors[0], alpha=0.7)

                        # Plot ask volumes
                        ax_volume.plot(timestamps, ask_volumes,
                                       label='Ask1 Volume',
                                       color=ask_colors[0], alpha=0.7)

                        # Plot additional bid level volumes
                        for level in range(1, 3):  # Only show bid 1-3
                            ax_volume.plot(timestamps, bid_level_volumes[level],
                                           label=f'Bid{level+1} Volume',
                                           color=bid_colors[level], alpha=0.8, linestyle='-')

                        # Plot additional ask level volumes
                        for level in range(1, 3):  # Only show ask 1-3
                            ax_volume.plot(timestamps, ask_level_volumes[level],
                                           label=f'Ask{level+1} Volume',
                                           color=ask_colors[level], alpha=0.8, linestyle='-')

                        ax_volume.set_xlabel("Timestamp")
                        ax_volume.set_ylabel("Volume")
                        ax_volume.legend()
                        ax_volume.grid(True)

                        # Add interactive features
                        ax_volume.set_title(f"{product} Volume Chart")

                        # Add hover annotations
                        def hover_volume(event):
                            if event.inaxes == ax_volume:
                                cont, ind = sc_vol.contains(event)
                                if cont:
                                    pos = sc_vol.get_offsets()[ind["ind"][0]]
                                    ax_volume.annotate(f"Volume: {pos[1]:.2f}",
                                                       xy=(event.x, event.y),
                                                       xytext=(10, 10), textcoords='offset points',
                                                       bbox=dict(
                                                           boxstyle='round,pad=0.5', fc='yellow', alpha=0.5),
                                                       arrowprops=dict(arrowstyle='->', connectionstyle='arc3,rad=0'))
                                    fig_volume.canvas.draw_idle()

                        # Create scatter points for hover
                        sc_vol = ax_volume.scatter(
                            timestamps, bid_volumes, alpha=0)
                        fig_volume.canvas.mpl_connect(
                            "motion_notify_event", hover_volume)

                        st.pyplot(fig_volume, use_container_width=True)

        # Create a container for the timestamp deep dive
        st.subheader("Timestamp Deep Dive")

        # Create a timestamp selector
        min_timestamp = min(timestamps)
        max_timestamp = max(timestamps)

        # Create a slider with intervals of 100
        step_size = 100
        slider_value = st.slider(
            "Select timestamp",
            min_value=min_timestamp,
            max_value=max_timestamp,
            value=min_timestamp,
            step=step_size,
            format="%d"
        )

        # Add manual timestamp input with 100 increments
        manual_timestamp = st.number_input(
            "Or enter a specific timestamp",
            min_value=min_timestamp,
            max_value=max_timestamp,
            value=slider_value,
            step=100
        )

        # Find the closest actual timestamp
        selected_timestamp = min(
            timestamps, key=lambda x: abs(x - manual_timestamp))

        # Display the selected timestamp
        st.markdown(f"**Selected timestamp:** {selected_timestamp}")

        # Create a container for the deep dive data
        deep_dive_container = st.container()

        with deep_dive_container:
            # Create tabs for different data types
            tab1, tab2, tab3, tab4 = st.tabs(
                ["Positions & PnL", "Order Books", "Own Trades", "Market Trades"])

            with tab1:
                # Display positions and PnL for the selected timestamp
                st.markdown("### Positions and PnL")

                # Get positions for the selected timestamp
                if selected_timestamp in positions_df.index:
                    positions = positions_df.loc[selected_timestamp]

                    # Create a DataFrame for positions
                    positions_data = []
                    for product in products:
                        if product in positions:
                            positions_data.append({
                                'Product': product,
                                'Position': positions[product]
                            })

                    positions_df_display = pd.DataFrame(positions_data)

                    # Display positions
                    st.markdown("**Current Positions**")
                    st.dataframe(positions_df_display,
                                 use_container_width=True)
                else:
                    st.warning(
                        "No position data available for this timestamp.")

                # Get PnL for the selected timestamp
                if selected_timestamp in total_pnl_df.index:
                    pnl = total_pnl_df.loc[selected_timestamp]

                    # Create a DataFrame for PnL
                    pnl_data = []
                    for product in products:
                        if product in pnl:
                            pnl_data.append({
                                'Product': product,
                                'PnL': pnl[product]
                            })

                    # Add total PnL
                    pnl_data.append({
                        'Product': 'Total',
                        'PnL': pnl['Total']
                    })

                    pnl_df_display = pd.DataFrame(pnl_data)

                    # Display PnL
                    st.markdown("**Current PnL**")
                    st.dataframe(pnl_df_display, use_container_width=True)
                else:
                    st.warning("No PnL data available for this timestamp.")

            with tab2:
                # Display order books for the selected timestamp
                st.markdown("### Order Books")

                # Show all products by default
                if selected_timestamp in order_books:
                    # Create a container for all products
                    for product in products:
                        if product in order_books[selected_timestamp]:
                            st.markdown(
                                f"**{product} Order Book at timestamp {selected_timestamp}**")

                            product_ob = order_books[selected_timestamp][product]
                            buy_orders = product_ob.get('buy_orders', {})
                            sell_orders = product_ob.get('sell_orders', {})

                            # Create a DataFrame for the order book
                            order_book_data = []

                            # Add sell orders (asks) - sorted by price ascending
                            for price, quantity in sorted(sell_orders.items()):
                                order_book_data.append({
                                    'Price': price,
                                    'Quantity': abs(quantity),
                                    'Side': 'Ask'
                                })

                            # Add buy orders (bids) - sorted by price descending
                            for price, quantity in sorted(buy_orders.items(), reverse=True):
                                order_book_data.append({
                                    'Price': price,
                                    'Quantity': abs(quantity),
                                    'Side': 'Bid'
                                })

                            order_book_df = pd.DataFrame(order_book_data)

                            if not order_book_df.empty:
                                # Create a combined table with bids and asks
                                st.markdown("**Order Book**")

                                # Get top 4 bids
                                bids_df = order_book_df[order_book_df['Side'] == 'Bid'].copy(
                                )
                                bids_df = bids_df.sort_values(
                                    'Price', ascending=False)
                                bids_df = bids_df[['Price', 'Quantity']]
                                bids_df.columns = ['Price', 'Size']
                                bids_df = bids_df.head(4)  # Limit to 4 rows

                                # Get top 4 asks
                                asks_df = order_book_df[order_book_df['Side'] == 'Ask'].copy(
                                )
                                asks_df = asks_df.sort_values(
                                    'Price', ascending=True)
                                asks_df = asks_df[['Price', 'Quantity']]
                                asks_df.columns = ['Price', 'Size']
                                asks_df = asks_df.head(4)  # Limit to 4 rows

                                # Create a combined table
                                combined_data = []

                                # Add asks in reverse order (highest to lowest)
                                for _, row in asks_df.sort_values('Price', ascending=False).iterrows():
                                    combined_data.append({
                                        'Price': f"{row['Price']:.2f}",
                                        'Size': f"{row['Size']:.0f}",
                                        'Side': 'Ask'
                                    })

                                # Add bids
                                for _, row in bids_df.iterrows():
                                    combined_data.append({
                                        'Price': f"{row['Price']:.2f}",
                                        'Size': f"{row['Size']:.0f}",
                                        'Side': 'Bid'
                                    })

                                combined_df = pd.DataFrame(combined_data)

                                # Display the combined table
                                st.dataframe(combined_df, height=300,
                                             use_container_width=True)

                                # Add the order book visualization
                                st.markdown("**Order Book Visualization**")

                                # Create two columns for side-by-side display
                                col1, col2 = st.columns(2)

                                with col1:
                                    # Display the combined table in the left column
                                    st.markdown("**Order Book Table**")
                                    st.dataframe(combined_df, height=400,
                                                 use_container_width=True)

                                with col2:
                                    # Create the histogram in the right column
                                    st.markdown(
                                        "**Order Book Volume Distribution**")
                                    fig_hist, ax_hist = plt.subplots(
                                        figsize=(6, 6))

                                    # Get asks and bids
                                    asks = order_book_df[order_book_df['Side'] == 'Ask']
                                    bids = order_book_df[order_book_df['Side'] == 'Bid']

                                    # Create horizontal bar chart for asks (red)
                                    if not asks.empty:
                                        ax_hist.barh(asks['Price'], asks['Quantity'],
                                                     color='red', alpha=0.7, label='Ask')

                                    # Create horizontal bar chart for bids (green)
                                    if not bids.empty:
                                        ax_hist.barh(bids['Price'], -bids['Quantity'],
                                                     color='green', alpha=0.7, label='Bid')

                                    # Add a vertical line at x=0
                                    ax_hist.axvline(x=0, color='black',
                                                    linestyle='-', linewidth=0.5)

                                    # Add mid price line
                                    if not asks.empty and not bids.empty:
                                        best_ask = min(asks['Price'])
                                        best_bid = max(bids['Price'])
                                        mid_price = (best_ask + best_bid) / 2
                                        ax_hist.axhline(y=mid_price, color='blue', linestyle='--',
                                                        alpha=0.7, label=f'Mid Price: {mid_price:.2f}')

                                    ax_hist.set_xlabel("Volume")
                                    ax_hist.set_ylabel("Price")
                                    ax_hist.legend()
                                    ax_hist.grid(True, axis='x')
                                    ax_hist.set_title(
                                        "Order Book Volume Distribution")
                                    st.pyplot(
                                        fig_hist, use_container_width=True)
                            else:
                                st.warning(
                                    f"No order book data available for {product} at this timestamp.")
                else:
                    st.warning(
                        "No order book data available for this timestamp.")

            with tab3:
                # Display own trades for the selected timestamp
                st.markdown("### Own Trades")

                if selected_timestamp in filled_orders:
                    filled_orders_data = filled_orders[selected_timestamp]

                    if filled_orders_data:
                        # Create a DataFrame for filled orders
                        filled_orders_list = []
                        for product, orders in filled_orders_data.items():
                            for order in orders:
                                filled_orders_list.append({
                                    'Product': product,
                                    'Side': 'BUY' if str(order.get('buyer', '')).upper() in ['YOU', 'SUBMISSION'] else 'SELL' if str(order.get('seller', '')).upper() in ['YOU', 'SUBMISSION'] else 'N/A',
                                    'Time': order.get('timestamp', 'N/A'),
                                    'Price': order.get('price', 'N/A'),
                                    'Quantity': order.get('quantity', 'N/A'),
                                })

                        filled_orders_df = pd.DataFrame(filled_orders_list)

                        if not filled_orders_df.empty:
                            # Sort by time if available
                            if 'Time' in filled_orders_df.columns:
                                filled_orders_df = filled_orders_df.sort_values(
                                    'Time', ascending=False)

                            # Display the filled orders
                            st.dataframe(filled_orders_df,
                                         use_container_width=True)

                            # Create a summary of filled orders
                            st.markdown("**Summary**")
                            summary_data = []

                            for product in products:
                                product_orders = filled_orders_df[filled_orders_df['Product'] == product]
                                if not product_orders.empty:
                                    buy_orders = product_orders[product_orders['Side'] == 'BUY']
                                    sell_orders = product_orders[product_orders['Side'] == 'SELL']

                                    buy_quantity = buy_orders['Quantity'].sum(
                                    ) if not buy_orders.empty else 0
                                    sell_quantity = sell_orders['Quantity'].sum(
                                    ) if not sell_orders.empty else 0

                                    summary_data.append({
                                        'Product': product,
                                        'Buy Quantity': buy_quantity,
                                        'Sell Quantity': sell_quantity,
                                        'Net Quantity': buy_quantity - sell_quantity
                                    })

                            summary_df = pd.DataFrame(summary_data)
                            st.dataframe(summary_df, use_container_width=True)
                        else:
                            st.info("No filled orders at this timestamp.")
                    else:
                        st.info("No filled orders at this timestamp.")
                else:
                    st.info("No filled orders data available for this timestamp.")

            with tab4:
                # Display market trades for the selected timestamp
                st.markdown("### Market Trades")

                if selected_timestamp in market_trades:
                    market_trades_data = market_trades[selected_timestamp]

                    if market_trades_data:
                        # Create a DataFrame for market trades
                        market_trades_list = []
                        for product, trades in market_trades_data.items():
                            for trade in trades:
                                market_trades_list.append({
                                    'Product': product,
                                    'Time': trade.get('timestamp', 'N/A'),
                                    'Quantity': trade.get('quantity', 'N/A'),
                                    'Price': trade.get('price', 'N/A'),
                                })

                        market_trades_df = pd.DataFrame(market_trades_list)

                        if not market_trades_df.empty:
                            # Sort by time if available
                            if 'Time' in market_trades_df.columns:
                                market_trades_df = market_trades_df.sort_values(
                                    'Time', ascending=False)

                            # Display the market trades
                            st.dataframe(market_trades_df,
                                         use_container_width=True)

                            # Create a summary of market trades
                            st.markdown("**Summary**")
                            summary_data = []

                            for product in products:
                                product_trades = market_trades_df[market_trades_df['Product'] == product]
                                if not product_trades.empty:
                                    total_quantity = product_trades['Quantity'].sum(
                                    )
                                    avg_price = product_trades['Price'].mean()

                                    summary_data.append({
                                        'Product': product,
                                        'Total Quantity': total_quantity,
                                        'Average Price': avg_price,
                                        'Number of Trades': len(product_trades)
                                    })

                            summary_df = pd.DataFrame(summary_data)
                            st.dataframe(summary_df, use_container_width=True)
                        else:
                            st.info("No market trades at this timestamp.")
                    else:
                        st.info("No market trades at this timestamp.")
                else:
                    st.info("No market trades data available for this timestamp.")


if __name__ == "__main__":
    main()
