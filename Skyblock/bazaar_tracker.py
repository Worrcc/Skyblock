import requests
import pandas as pd
import json
import os
import time

try:
    from forge_recipes import FORGE_RECIPES
except ImportError:
    FORGE_RECIPES = {}

HISTORY_FILE = 'bazaar_history.json'

def get_bazaar_data():
    url = "https://api.hypixel.net/skyblock/bazaar"
    try:
        response = requests.get(url)
        response.raise_for_status()
        data = response.json()
        if not data.get('success'):
            return None
        return data.get('products', {})
    except requests.RequestException as e:
        print(f"Error fetching bazaar data: {e}")
        return None

def get_items_data():
    """Fetches static item data including NPC sell prices."""
    url = "https://api.hypixel.net/resources/skyblock/items"
    try:
        response = requests.get(url)
        response.raise_for_status()
        data = response.json()
        if not data.get('success'):
            return []
        return data.get('items', [])
    except requests.RequestException as e:
        print(f"Error fetching items data: {e}")
        return []

def load_history():
    if not os.path.exists(HISTORY_FILE):
        return {}
    try:
        with open(HISTORY_FILE, 'r') as f:
            return json.load(f)
    except Exception:
        return {}

def save_history(history):
    try:
        with open(HISTORY_FILE, 'w') as f:
            json.dump(history, f)
    except Exception as e:
        print(f"Error saving history: {e}")

def detect_crashes(threshold_percent=15, min_price=50):
    """
    Detects items where the current Buy Price (Sell Offer) is significantly lower 
    than the historical average.
    """
    products = get_bazaar_data()
    if not products:
        return pd.DataFrame()
        
    history = load_history()
    crashes = []
    
    current_time = time.time()
    last_update = history.get('last_update', 0)
    
    # Only update history if at least 5 minutes have passed to avoid skewing
    should_update_history = (current_time - last_update) > 300
    
    avg_prices = history.get('prices', {})
    new_avg_prices = avg_prices.copy()
    
    for pid, pdata in products.items():
        status = pdata['quick_status']
        # We track 'buyPrice' (Insta Buy Price / Sell Offer Price)
        # Because a crash usually means sellers are panic selling, dropping the offer price.
        current_price = status.get('buyPrice', 0)
        
        if current_price <= 0:
            continue
            
        # Get historical average
        hist_price = avg_prices.get(pid, current_price)
        
        # Check for crash
        # If current price is < X% of historical price
        drop_percent = 0
        if hist_price > 0:
            drop_percent = (hist_price - current_price) / hist_price * 100
            
        if drop_percent >= threshold_percent and current_price >= min_price:
            crashes.append({
                "item_name": pid.replace('_', ' ').title(),
                "current_price": current_price,
                "avg_price": hist_price,
                "drop_percent": drop_percent,
                "volume": status.get('buyMovingWeek', 0)
            })
            
        # Update History (EMA)
        # alpha = 0.2 (20% weight to new price, 80% to old)
        if should_update_history:
            new_avg = (hist_price * 0.8) + (current_price * 0.2)
            new_avg_prices[pid] = new_avg
            
    if should_update_history:
        history['last_update'] = current_time
        history['prices'] = new_avg_prices
        save_history(history)
        
    if not crashes:
        return pd.DataFrame()
        
    return pd.DataFrame(crashes).sort_values(by='drop_percent', ascending=False)

def process_bazaar_products(products_dict, items_list=None):
    """
    Converts the raw products dictionary into a Pandas DataFrame for analysis.
    Optionally merges with items_list to get NPC sell prices.
    """
    # Create a map for NPC sell prices if items_list is provided
    npc_prices = {}
    if items_list:
        for item in items_list:
            if 'npc_sell_price' in item:
                npc_prices[item['id']] = item['npc_sell_price']

    product_list = []
    
    for product_id, product_data in products_dict.items():
        status = product_data.get('quick_status', {})
        
        # Extract relevant fields
        buy_price = status.get('buyPrice', 0.0) # Price to Insta Buy (from sell orders)
        sell_price = status.get('sellPrice', 0.0) # Price to Insta Sell (to buy orders)
        buy_volume = status.get('buyVolume', 0) # Orders waiting to be filled
        sell_volume = status.get('sellVolume', 0) # Offers waiting to be bought
        buy_moving_week = status.get('buyMovingWeek', 0)
        sell_moving_week = status.get('sellMovingWeek', 0)
        
        npc_sell_price = npc_prices.get(product_id, 0)

        # Standard Flipping Margin (Buy Order vs Sell Offer)
        margin = buy_price - sell_price
        
        # Avoid division by zero
        roi = (margin / sell_price * 100) if sell_price > 0 else 0
        
        # NPC Flip Margin (Buy from Bazaar vs Sell to NPC)
        # You buy instantly at 'buyPrice' (Bazaar Sell Offer) and sell to NPC.
        # Wait, if you want to flip to NPC, you usually set a Buy Order (sellPrice) to get it cheaper.
        # But if you want to "insta buy" from bazaar, you pay 'buyPrice'.
        # If 'buyPrice' < 'npc_sell_price', you can profit instantly (rare).
        # Usually people do Buy Order -> NPC Sell.
        # User asked for "buy from the bazzar and sell to the npc with the highest insta sell".
        # "Highest insta sell" usually refers to the price you get when you sell TO bazaar instantly.
        # I suspect they mean "Highest Profit" or "Highest NPC Sell Price".
        # Let's assume they want the standard NPC Flip: Buy Order -> NPC Sell.
        # Profit = NPC Sell Price - Bazaar Buy Order Price (sellPrice).
        
        npc_margin = npc_sell_price - sell_price 
        npc_profit = npc_margin if npc_margin > 0 else 0

        product_list.append({
            "product_id": product_id,
            "item_name": product_id.replace('_', ' ').title(),
            "insta_buy_price": buy_price,
            "insta_sell_price": sell_price,
            "margin": margin,
            "roi": roi,
            "buy_volume": buy_volume,
            "sell_volume": sell_volume,
            "weekly_buy_volume": buy_moving_week,
            "weekly_sell_volume": sell_moving_week,
            "npc_sell_price": npc_sell_price,
            "npc_margin": npc_margin
        })
        
    return pd.DataFrame(product_list)

def get_best_flips(top_n=10, min_volume=1000, min_price=1):
    """
    Finds items with the best mix of high margin and sufficient volume.
    Uses a simple score: Margin * log(Volume).
    """
    products = get_bazaar_data()
    if not products:
        return pd.DataFrame()
        
    df = process_bazaar_products(products)
    
    # Filter out low volume/price items to reduce noise
    df = df[(df['weekly_buy_volume'] > min_volume) & (df['insta_sell_price'] > min_price)]
    
    # Calculate a Flip Score
    # We want high margin AND high volume.
    # Score = Margin * (Weekly Volume / 7)
    # This represents theoretical daily profit if you could capture the market.
    # Alternatively, just use Margin, but filter strictly by volume.
    
    # Let's create a 'Potential Profit' metric
    # Assuming you can fill 1% of the weekly volume daily (very rough estimate)
    daily_volume = df['weekly_buy_volume'] / 7
    df['daily_potential_profit'] = df['margin'] * daily_volume * 0.1 # 10% market share
    
    return df.sort_values(by='daily_potential_profit', ascending=False).head(top_n)

def get_top_movers(metric='margin', top_n=3):
    products = get_bazaar_data()
    if not products:
        return pd.DataFrame()
    
    # Only fetch items if we need NPC data (e.g., specific metrics)
    # For now, let's just fetch it always to support the new feature, 
    # but in production, we might want to cache this as it's static.
    # items = get_items_data()
    
    # Actually, we need it for the dashboard's "Best NPC Flip" feature which runs on default load
    items = get_items_data()

    df = process_bazaar_products(products, items)
    
    if metric == 'margin':
        return df.sort_values(by='margin', ascending=False).head(top_n)
    elif metric == 'insta_buy':
        return df.sort_values(by='insta_buy_price', ascending=False).head(top_n)
    elif metric == 'insta_sell':
        return df.sort_values(by='insta_sell_price', ascending=False).head(top_n)
    elif metric == 'volume':
        df['total_volume'] = df['buy_volume'] + df['sell_volume']
        return df.sort_values(by='total_volume', ascending=False).head(top_n)
    elif metric == 'npc_flip':
         # Filter for items where NPC Sell > Bazaar Sell Price
         # And ensure the item is actually sellable to NPC (npc_sell_price > 0)
         candidates = df[df['npc_sell_price'] > 0]
         return candidates.sort_values(by='npc_margin', ascending=False).head(top_n)

    return df.head(top_n)

def get_forge_flips():
    """
    Calculates crafting costs and profits for Forge items.
    Returns a DataFrame with forge flip opportunities.
    """
    products = get_bazaar_data()
    if not products:
        return pd.DataFrame()
        
    flip_data = []
    
    for item_name, recipe_data in FORGE_RECIPES.items():
        if item_name not in products:
            continue
            
        ingredients = recipe_data.get('ingredients', {})
        duration_hours = recipe_data.get('duration', 0)
            
        product_info = products[item_name]['quick_status']
        sell_price = product_info.get('buyPrice', 0) # Sell Offer Price (Market Value)
        
        buy_order_cost = 0
        insta_buy_cost = 0
        
        valid_recipe = True
        ingredient_details = []
        
        for ing_name, qty in ingredients.items():
            if ing_name not in products:
                valid_recipe = False
                break
            
            ing_info = products[ing_name]['quick_status']
            
            # Cost if you setup Buy Orders (Patient)
            b_cost = ing_info.get('sellPrice', 0) * qty 
            
            # Cost if you Insta Buy (Impatient)
            i_cost = ing_info.get('buyPrice', 0) * qty
            
            buy_order_cost += b_cost
            insta_buy_cost += i_cost
            
            ingredient_details.append(f"{qty}x {ing_name.replace('_', ' ').title()}")
            
        if not valid_recipe:
            continue
            
        smart_profit = sell_price - buy_order_cost
        fast_profit = sell_price - insta_buy_cost
        
        # Calculate Hourly Profit
        # If duration is 0 (instant?), profit/hour is effectively infinite or just raw profit
        # We use max(duration, 0.1) to avoid div by zero
        effective_duration = max(duration_hours, 0.1)
        
        smart_hourly = smart_profit / effective_duration
        fast_hourly = fast_profit / effective_duration
        
        flip_data.append({
            "item_name": item_name.replace('_', ' ').title(),
            "craft_cost_buy_order": buy_order_cost,
            "craft_cost_insta_buy": insta_buy_cost,
            "market_price": sell_price,
            "profit_smart": smart_profit,
            "profit_fast": fast_profit,
            "roi_smart": (smart_profit / buy_order_cost * 100) if buy_order_cost > 0 else 0,
            "roi_fast": (fast_profit / insta_buy_cost * 100) if insta_buy_cost > 0 else 0,
            "duration": duration_hours,
            "profit_per_hour_smart": smart_hourly,
            "profit_per_hour_fast": fast_hourly,
            "ingredients": ", ".join(ingredient_details)
        })
        
    if not flip_data:
        return pd.DataFrame()
        
    return pd.DataFrame(flip_data).sort_values(by='profit_smart', ascending=False)
