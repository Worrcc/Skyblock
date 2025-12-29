import streamlit as st
import pandas as pd
import plotly.express as px
import time

# Import our backend logic
import bazaar_tracker
import tracker as auction_tracker

def format_short(num):
    if num is None:
        return "0"
    if num >= 1_000_000_000:
        return f"{num/1_000_000_000:.1f}B"
    if num >= 1_000_000:
        return f"{num/1_000_000:.1f}M"
    if num >= 1_000:
        return f"{num/1_000:.1f}k"
    return f"{num:,.1f}"

# Page Config (Must be first)
st.set_page_config(
    page_title="Skyblock Dashboard",
    page_icon="⚔️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS to mimic the 'modern dashboard' look
st.markdown("""
<style>
    .metric-card {
        background-color: #0E1117;
        border: 1px solid #262730;
        border-radius: 10px;
        padding: 20px;
        box-shadow: 2px 2px 10px rgba(0,0,0,0.5);
    }
    .stMetric {
        background-color: transparent !important;
    }
    /* Hide Streamlit Menu for cleaner look */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
</style>
""", unsafe_allow_html=True)

# Sidebar
with st.sidebar:
    st.title("🌌 Skyblock Tracker")
    page = st.radio("Navigation", ["Dashboard", "Auction Tracker", "Bazaar Analysis", "Flipping Assistant", "Auction Sniper", "Forge Flips", "Market Crash Detector"])
    st.markdown("---")
    st.caption("Data provided by Hypixel API")

def render_dashboard():
    st.title("📊 Market Overview")
    
    # Fetch data once
    with st.spinner("Fetching latest Bazaar data..."):
        df = bazaar_tracker.get_top_movers(metric='volume', top_n=1000) # Get all for analysis
        
    if df.empty:
        st.error("Failed to fetch Bazaar data. Check API connection.")
        return

    # --- Best Hourly Flip Feature & Best NPC Flip ---
    # Calculate best item based on volume & margin (same logic as Assistant but automated)
    # Filter for reasonable volume to ensure it's actually sellable
    
    col_hourly, col_npc = st.columns(2)
    
    with col_hourly:
        flip_df = df[df['weekly_buy_volume'] > 50000].copy() 
        if not flip_df.empty:
            # 10% market capture estimation
            flip_df['hourly_profit'] = (flip_df['margin'] * (flip_df['weekly_buy_volume'] / 7) * 0.1) / 24
            top_hourly = flip_df.sort_values(by='hourly_profit', ascending=False).head(3)
            best_item = top_hourly.iloc[0]
            
            st.markdown("### 🌟 Best Hourly Flip")
            container = st.container()
            with container:
                # Custom Highlight Box
                st.markdown(f"""
                <div style="
                    background-color: #1E2329; 
                    padding: 20px; 
                    border-radius: 10px; 
                    border-left: 5px solid #00C853;
                    margin-bottom: 25px;
                    height: 180px;
                ">
                    <h2 style="margin:0; color: #FFFFFF; font-size: 1.5em;">{best_item['item_name']}</h2>
                    <h3 style="margin:5px 0 0 0; color: #00C853;">+{format_short(best_item['hourly_profit'])} coins / hour</h3>
                    <p style="color: #888; font-size: 0.9em; margin-top: 5px;">
                        Based on {format_short(best_item['buy_volume'])} active orders and {best_item['roi']:.1f}% ROI
                    </p>
                </div>
                """, unsafe_allow_html=True)
                
                # Key Stats for this item
                c1, c2 = st.columns(2)
                c1.metric("Buy", format_short(best_item['insta_buy_price']))
                c2.metric("Margin", format_short(best_item['margin']))
                
                # Runner ups
                if len(top_hourly) > 1:
                    st.markdown("---")
                    st.markdown("**Runners Up:**")
                    for i in range(1, len(top_hourly)):
                        row = top_hourly.iloc[i]
                        st.text(f"{i+1}. {row['item_name']} (+{format_short(row['hourly_profit'])}/hr)")

    with col_npc:
        # Best NPC Flip: NPC Sell Price - Bazaar Buy Order Price
        # We need to find items where NPC Price > Bazaar Sell Price (Buy Order)
        # Sort by absolute profit per item
        
        # Ensure we have NPC data
        if 'npc_margin' in df.columns:
            # Filter for positive margin and significant volume (e.g., > 1000/week)
            # We use 'weekly_sell_volume' (Items sold to Buy Orders) as this is the supply for NPC flipping
            npc_df = df[(df['npc_sell_price'] > 0) & (df['npc_margin'] > 0) & (df['weekly_sell_volume'] > 20000)].copy()
            
            if not npc_df.empty:
                # Calculate estimated hourly profit
                # Margin * (Weekly Volume / 168 hours) * 0.1 (Assuming you can capture 10% of the sell traffic)
                npc_df['npc_hourly_profit'] = (npc_df['npc_margin'] * (npc_df['weekly_sell_volume'] / 168) * 0.1)
                
                # Sort by this new hourly profit metric instead of just raw margin
                top_npc = npc_df.sort_values(by='npc_hourly_profit', ascending=False).head(3)
                best_npc = top_npc.iloc[0]
                
                st.markdown("### 🤖 Best NPC Flip")
                container = st.container()
                with container:
                     st.markdown(f"""
                    <div style="
                        background-color: #1E2329; 
                        padding: 20px; 
                        border-radius: 10px; 
                        border-left: 5px solid #FFD700;
                        margin-bottom: 25px;
                        height: 180px;
                    ">
                        <h2 style="margin:0; color: #FFFFFF; font-size: 1.5em;">{best_npc['item_name']}</h2>
                        <h3 style="margin:5px 0 0 0; color: #FFD700;">+{format_short(best_npc['npc_hourly_profit'])} coins / hour</h3>
                        <p style="color: #888; font-size: 0.9em; margin-top: 5px;">
                            Profit/Item: {format_short(best_npc['npc_margin'])} <br>
                            Daily Insta-Sells: {format_short(best_npc['weekly_sell_volume'] / 7)}
                        </p>
                    </div>
                    """, unsafe_allow_html=True)
                     
                     c1, c2 = st.columns(2)
                     c1.metric("NPC Price", format_short(best_npc['npc_sell_price']))
                     c2.metric("Buy Order", format_short(best_npc['insta_sell_price']))
                     
                     # Runner ups
                     if len(top_npc) > 1:
                        st.markdown("---")
                        st.markdown("**Runners Up:**")
                        for i in range(1, len(top_npc)):
                            row = top_npc.iloc[i]
                            st.text(f"{i+1}. {row['item_name']} (+{format_short(row['npc_hourly_profit'])}/hr)")
            else:
                st.info("No high-volume profitable NPC flips found.")
        else:
             st.info("NPC data loading...")

    st.markdown("---")
    # -------------------------------

    # Top level metrics
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total Products", len(df))
    col2.metric("Most Active Item", df.iloc[0]['item_name'])
    col3.metric("Highest Margin", format_short(df['margin'].max()))
    col4.metric("Avg Spread", format_short(df['margin'].mean()))
    
    st.markdown("---")
    
    # The User's Specific Request: Top 3 Items by Insta Buy/Sell
    st.subheader("🏆 Top High-Value Items")
    
    col_buy, col_sell = st.columns(2)
    
    with col_buy:
        st.markdown("### Highest Insta-Buy Price")
        # Sort by buy price descending
        top_buy = df.sort_values(by='insta_buy_price', ascending=False).head(3)
        
        for i, row in top_buy.iterrows():
            st.metric(
                label=row['item_name'], 
                value=f"{format_short(row['insta_buy_price'])} coins",
                delta=f"Vol: {format_short(row['buy_volume'])}"
            )
            
        # Chart
        fig = px.bar(
            top_buy, 
            x='item_name', 
            y='insta_buy_price', 
            title="Top 3 Most Expensive (Insta-Buy)",
            color='item_name'
        )
        st.plotly_chart(fig, use_container_width=True)

    with col_sell:
        st.markdown("### Highest Insta-Sell Price")
        # Sort by sell price descending
        top_sell = df.sort_values(by='insta_sell_price', ascending=False).head(3)
        
        for i, row in top_sell.iterrows():
            st.metric(
                label=row['item_name'], 
                value=f"{format_short(row['insta_sell_price'])} coins",
                delta=f"Vol: {format_short(row['sell_volume'])}"
            )
            
        # Chart
        fig2 = px.bar(
            top_sell, 
            x='item_name', 
            y='insta_sell_price', 
            title="Top 3 Highest Return (Insta-Sell)",
            color='item_name'
        )
        st.plotly_chart(fig2, use_container_width=True)

def render_crash_detector():
    st.title("🚨 Market Crash Detector")
    st.markdown("Detects items that have significantly dropped in price compared to their historical average.")
    st.info("💡 **Strategy:** Buy these items while they are cheap (Panic Selling) and sell them when they recover.")
    
    col1, col2 = st.columns([1, 2])
    with col1:
        threshold = st.slider("Crash Threshold (%)", 5, 50, 15, help="Show items that dropped by at least this %")
        min_price = st.number_input("Min Item Price", value=50, step=10, help="Hide items cheaper than this.")
    
    # Initialize session state for monitoring
    if 'crash_monitoring' not in st.session_state:
        st.session_state.crash_monitoring = False

    start_col, stop_col = st.columns(2)
    
    with start_col:
        if st.button("▶️ Start Live Monitoring", type="primary", disabled=st.session_state.crash_monitoring):
            st.session_state.crash_monitoring = True
            st.rerun()
            
    with stop_col:
        if st.button("⏹️ Stop Monitoring", disabled=not st.session_state.crash_monitoring):
            st.session_state.crash_monitoring = False
            st.rerun()

    if st.session_state.crash_monitoring:
        status_placeholder = st.empty()
        result_placeholder = st.container()
        
        status_placeholder.info(f"🔄 Scanning Market... (Last scan: {time.strftime('%H:%M:%S')})")
        
        # Run Scan
        # We run it once, then use the rerun loop pattern
        df = pd.DataFrame()
        try:
             df = bazaar_tracker.detect_crashes(threshold_percent=threshold, min_price=min_price)
        except Exception as e:
             st.error(f"Error scanning: {e}")

        # Display Results
        with result_placeholder:
             if df.empty:
                st.success(f"No crashes detected as of {time.strftime('%H:%M:%S')}. Market is stable.")
             else:
                st.error(f"⚠️ Found {len(df)} Potential Crashes! (Updated: {time.strftime('%H:%M:%S')})")
                
                # Highlight top opportunity
                best_crash = df.iloc[0]
                st.markdown(f"### 💥 Biggest Drop: {best_crash['item_name']}")
                
                c1, c2, c3 = st.columns(3)
                c1.metric("Current Price", format_short(best_crash['current_price']), delta=f"-{best_crash['drop_percent']:.1f}%", delta_color="inverse")
                c2.metric("Average Price", format_short(best_crash['avg_price']))
                c3.metric("Volume", format_short(best_crash['volume']))
                
                st.markdown("---")
                
                # Format and Display Table
                display_df = df.copy()
                for col in ['current_price', 'avg_price', 'volume']:
                    display_df[col] = display_df[col].apply(format_short)
                    
                st.dataframe(
                    display_df[['item_name', 'current_price', 'avg_price', 'drop_percent', 'volume']],
                    column_config={
                        "item_name": "Item",
                        "current_price": "Crash Price (Buy)",
                        "avg_price": "Normal Price",
                        "drop_percent": st.column_config.NumberColumn("Drop %", format="%.1f%%"),
                        "volume": "Weekly Vol"
                    },
                    use_container_width=True
                )
        
        # Schedule next run
        time.sleep(10) # Refresh every 10 seconds
        st.rerun()

def render_auction_tracker():
    st.title("🏷️ Auction Search")
    st.markdown("Find the lowest BIN (Buy It Now) price for any item.")
    
    col1, col2 = st.columns([3, 1])
    with col1:
        item_name = st.text_input("Item Name", placeholder="e.g. Hyperion")
    with col2:
        max_pages = st.slider("Pages to Scan", 1, 60, 10, help="More pages = slower but more thorough.")
        
    if st.button("Search Auctions", type="primary"):
        if not item_name:
            st.warning("Please enter an item name.")
        else:
            progress_bar = st.progress(0)
            status_text = st.empty()
            
            def update_progress(p):
                progress_bar.progress(p)
                status_text.text(f"Scanning... {int(p*100)}%")
                
            result = auction_tracker.find_lowest_bin(
                item_name, 
                progress_callback=update_progress,
                max_pages=max_pages
            )
            
            progress_bar.empty()
            status_text.empty()
            
            if result.get('found'):
                st.success(f"Found {result['count']} auctions for '{result['item_name']}'!")
                st.metric(label="Lowest BIN Price", value=f"{format_short(result['lowest_price'])} coins")
            else:
                st.warning(f"No BIN auctions found for '{item_name}' in the first {max_pages} pages.")

def render_bazaar_analysis():
    st.title("📈 Detailed Bazaar Analysis")
    
    with st.spinner("Loading Bazaar Data..."):
        df = bazaar_tracker.get_top_movers(metric='volume', top_n=1000)
    
    # Interactive Table
    st.dataframe(
        df[['item_name', 'insta_buy_price', 'insta_sell_price', 'margin', 'buy_volume', 'sell_volume']].sort_values(by='margin', ascending=False),
        use_container_width=True
    )
    
    # Scatter plot: Margin vs Volume
    st.subheader("Profitable High-Volume Items")
    fig = px.scatter(
        df, 
        x='buy_volume', 
        y='margin', 
        hover_data=['item_name'], 
        log_x=True, 
        log_y=True,
        title="Margin vs Volume (Log Scale)",
        labels={'buy_volume': 'Order Volume', 'margin': 'Profit Margin'}
    )
    st.plotly_chart(fig, use_container_width=True)

def render_flipping_assistant():
    st.title("💸 Flipping Assistant")
    st.markdown("Identifies items with the **best mix** of High Volume (fast sales) and High Margin (good profit).")
    
    col1, col2, col3 = st.columns(3)
    with col1:
        min_vol = st.number_input("Min Weekly Volume", value=50000, step=1000)
    with col2:
        min_price = st.number_input("Min Sell Price", value=5.0, step=1.0)
    with col3:
        top_n = st.number_input("Items to Show", value=10, min_value=3, max_value=50)

    if st.button("Find Best Flips"):
        with st.spinner("Analyzing market data..."):
            flips = bazaar_tracker.get_best_flips(top_n=top_n, min_volume=min_vol, min_price=min_price)
            
        if flips.empty:
            st.warning("No items found matching criteria.")
        else:
            st.success(f"Found {len(flips)} high-potential items!")
            
            # Display metrics for the #1 pick
            best = flips.iloc[0]
            st.markdown("### 🥇 Top Pick: " + best['item_name'])
            c1, c2, c3 = st.columns(3)
            c1.metric("Potential Daily Profit", f"{format_short(best['daily_potential_profit'])} coins")
            c2.metric("Margin Per Item", f"{format_short(best['margin'])} coins")
            c3.metric("ROI", f"{best['roi']:.1f}%")
            
            # Table
            st.markdown("### Top Opportunities")
            
            # Format columns for display
            display_flips = flips.copy()
            for col in ['insta_buy_price', 'insta_sell_price', 'margin', 'daily_potential_profit', 'weekly_buy_volume']:
                display_flips[col] = display_flips[col].apply(format_short)

            st.dataframe(
                display_flips[['item_name', 'insta_buy_price', 'insta_sell_price', 'margin', 'roi', 'daily_potential_profit', 'weekly_buy_volume']],
                column_config={
                    "item_name": "Item",
                    "insta_buy_price": "Buy Price",
                    "insta_sell_price": "Sell Price",
                    "margin": "Margin",
                    "roi": st.column_config.NumberColumn("ROI %", format="%.1f%%"),
                    "daily_potential_profit": "Est. Daily Profit",
                    "weekly_buy_volume": "Weekly Vol"
                },
                use_container_width=True
            )

def render_forge_flips():
    st.title("⚒️ Forge Flips")
    st.markdown("Compare the cost of crafting items in the Forge vs buying them directly from Bazaar.")
    
    # User Input for calculation method
    col_input, col_info = st.columns([1, 2])
    with col_input:
        buy_method = st.radio("Material Buying Method", ["Buy Order (Smart)", "Insta Buy (Fast)"])
    
    with st.spinner("Calculating crafting costs..."):
        df = bazaar_tracker.get_forge_flips()
        
    if df.empty:
        st.warning("No forge data available or API error.")
        return

    # Determine which columns to show based on user choice
    if "Smart" in buy_method:
        cost_col = 'craft_cost_buy_order'
        profit_col = 'profit_smart'
        roi_col = 'roi_smart'
        hourly_col = 'profit_per_hour_smart'
        method_label = "Buy Order"
    else:
        cost_col = 'craft_cost_insta_buy'
        profit_col = 'profit_fast'
        roi_col = 'roi_fast'
        hourly_col = 'profit_per_hour_fast'
        method_label = "Insta Buy"

    # Sort by Hourly Profit (since time matters now)
    df = df.sort_values(by=hourly_col, ascending=False)
    
    # Metrics for Top Pick
    best_forge = df.iloc[0]
    
    st.markdown("### 🥇 Best Forge Flip: " + best_forge['item_name'])
    
    c1, c2, c3, c4 = st.columns(4)
    c1.metric(f"Est. Profit ({method_label})", f"{format_short(best_forge[profit_col])} coins")
    c2.metric("Profit / Hour", f"{format_short(best_forge[hourly_col])} coins/hr")
    c3.metric("Duration", f"{best_forge['duration']} hours")
    c4.metric("ROI", f"{best_forge[roi_col]:.1f}%")
    
    with st.expander("See Recipe Ingredients"):
        st.text(best_forge['ingredients'])
        
    st.markdown("---")
    st.markdown("### All Forge Opportunities")
    
    # Format for display
    display_df = df.copy()
    for col in [cost_col, 'market_price', profit_col, hourly_col]:
        display_df[col] = display_df[col].apply(format_short)
        
    st.dataframe(
        display_df[['item_name', 'market_price', cost_col, profit_col, hourly_col, 'duration', roi_col, 'ingredients']],
        column_config={
            "item_name": "Item",
            "market_price": "Sell Price",
            cost_col: f"Craft Cost ({method_label})",
            profit_col: "Total Profit",
            hourly_col: "Profit / Hour",
            "duration": "Hours",
            roi_col: st.column_config.NumberColumn("ROI %", format="%.1f%%"),
            "ingredients": "Recipe"
        },
        use_container_width=True
    )

def render_auction_sniper():
    st.title("🎯 Auction Sniper")
    st.markdown("Scans live auctions for items listed significantly below their average market value.")
    
    
    col1, col2, col3 = st.columns(3)
    with col1:
        pages_to_scan = st.slider("Pages to Scan", 5, 60, 20, help="More pages = Find more data, but slower.")
    with col2:
        min_profit = st.number_input("Min Profit (Coins)", value=50000, step=10000)
    with col3:
        min_count = st.number_input("Min Item Count", value=50, step=5, help="Only snipe items with at least this many listings found.")
        
    # Initialize session state for scanning
    if 'scanning' not in st.session_state:
        st.session_state.scanning = False
        
    start_col, stop_col = st.columns(2)
    
    with start_col:
        if st.button("🚀 Start Live Sniper", type="primary", disabled=st.session_state.scanning):
            st.session_state.scanning = True
            st.rerun()
            
    with stop_col:
        if st.button("🛑 Stop Scanning", disabled=not st.session_state.scanning):
            st.session_state.scanning = False
            st.rerun()

    if st.session_state.scanning:
        status_container = st.empty()
        results_container = st.container()
        
        # Continuous Scan Loop
        while st.session_state.scanning:
            # Fetch Bazaar Data once per loop or cache it? 
            # Ideally cache, but for now we fetch to keep arbitrage fresh
            bazaar_prices = {}
            try:
                baz_data = bazaar_tracker.get_bazaar_data()
                if baz_data:
                    for pid, pdata in baz_data.items():
                         bazaar_prices[pid] = pdata['quick_status']['sellPrice']
            except Exception:
                pass # Continue if bazaar fails temporarily

            status_container.info("🔄 Scanning Auction House... (Please wait)")
            
            # Run Scan
            deals = auction_tracker.scan_for_deals(
                pages_to_scan=pages_to_scan, 
                min_profit=min_profit,
                min_count=min_count,
                bazaar_prices=bazaar_prices
            )
            
            # Update Results
            with results_container:
                # clear previous results is tricky in Streamlit loop without rerunning entire script
                # We overwrite the container content
                status_container.success(f"Last updated: {time.strftime('%H:%M:%S')} - Found {len(deals)} deals")
                
                if not deals:
                    st.warning("No snipes found in this pass. Retrying...")
                else:
                    for deal in deals: # Limit display to top 20 to avoid lag?
                        deal_type = deal.get('type')
                        if deal.get('source') == "BAZAAR_FLIP":
                            label_color = "🔵" # Blue for Bazaar Flip
                            type_label = "BAZ FLIP"
                        elif deal_type == "BIN":
                            label_color = "🟢"
                            type_label = "BIN"
                        else:
                            label_color = "🟠"
                            type_label = "AUCTION"

                        # Use unique key for expander to avoid state issues in loop
                        unique_key = f"{deal['item_name']}_{deal['price']}_{deal['profit']}_{time.time()}"
                        
                        with st.expander(f"{label_color} **{deal['item_name']}** - {format_short(deal['price'])} coins ({int(deal['discount_percent'])}% off)"):
                            c1, c2, c3, c4 = st.columns(4)
                            c1.metric("Price", format_short(deal['price']), delta=deal.get('time_left', 'BIN'))
                            c2.metric("Market Val", format_short(deal['market_value']))
                            c3.metric("Est. Profit", format_short(deal['profit']))
                            c4.metric("Type", type_label)
                            
                            st.code(deal['command'], language="text")
                            
                            supply_text = f"Active Supply: {deal['item_count']} items" if deal['item_count'] != "N/A" else "Supply: N/A (Bazaar)"
                            st.caption(f"Rarity: {deal['tier']} | {supply_text}")
            
            # Wait a bit before next scan to respect rate limits and allow UI update
            time.sleep(5) 
            # Note: Streamlit execution model is top-down. 
            # To make this truly interactive "live" without blocking the stop button, 
            # we rely on the fact that Streamlit checks for triggers between loop iterations 
            # OR we need a mechanism to break.
            # Actually, `st.button` inside a loop doesn't update state immediately. 
            # We usually use `st.empty` or check external state. 
            # But simpler way for user: "Stop" button reruns script, setting state to False.
            # But the loop blocks the rerun check.
            # Correct Streamlit pattern for infinite loop is tricky.
            # Better pattern: Run ONE scan, then sleep, then `st.rerun()`.
            
            # BREAK LOOP to allow Rerun/Stop check
            break 
            
        if st.session_state.scanning:
            time.sleep(2) # Pause between scans
            st.rerun()

# Main Routing
if page == "Dashboard":
    render_dashboard()
elif page == "Auction Tracker":
    render_auction_tracker()
elif page == "Bazaar Analysis":
    render_bazaar_analysis()
elif page == "Flipping Assistant":
    render_flipping_assistant()
elif page == "Auction Sniper":
    render_auction_sniper()
elif page == "Forge Flips":
    render_forge_flips()
elif page == "Market Crash Detector":
    render_crash_detector()

