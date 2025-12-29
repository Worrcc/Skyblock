import requests
import time
from collections import defaultdict

def get_auctions(page=0):
    url = f"https://api.hypixel.net/skyblock/auctions?page={page}"
    try:
        response = requests.get(url)
        response.raise_for_status()
        return response.json()
    except requests.RequestException as e:
        print(f"Error fetching page {page}: {e}")
        return None

def find_lowest_bin(target_item_name, progress_callback=None, max_pages=None):
    """
    Scans the auction house for the lowest BIN price of a target item.
    
    Args:
        target_item_name (str): The name of the item to search for.
        progress_callback (func): Optional callback to update UI progress (accepts float 0-1).
        max_pages (int): Optional limit on number of pages to scan.
        
    Returns:
        dict: containing 'lowest_price', 'count', and 'item_name' or None if error.
    """
    
    # Get first page to see total pages
    first_page = get_auctions(0)
    if not first_page or 'totalPages' not in first_page:
        return {"error": "Failed to access Hypixel API"}

    total_pages = first_page['totalPages']
    if max_pages:
        total_pages = min(total_pages, max_pages)
        
    lowest_price = float('inf')
    count = 0

    print(f"Scanning {total_pages} pages...")

    for page in range(total_pages):
        # Update progress if callback provided
        if progress_callback:
            progress_callback((page + 1) / total_pages)
            
        data = get_auctions(page)
        if not data:
            continue
            
        for auction in data.get('auctions', []):
            if not auction.get('bin', False):
                continue
                
            item_name = auction.get('item_name', '')
            
            if target_item_name.lower() in item_name.lower():
                price = auction.get('starting_bid', 0)
                if price < lowest_price:
                    lowest_price = price
                count += 1
        
        # Simple rate limit prevention
        if page % 10 == 0:
            time.sleep(0.1)

    result = {
        "item_name": target_item_name,
        "count": count,
        "lowest_price": lowest_price if lowest_price != float('inf') else 0,
        "found": count > 0
    }
    return result

def scan_for_deals(pages_to_scan=20, discount_threshold=0.85, min_profit=50000, min_count=50, bazaar_prices=None, progress_callback=None):
    """
    Scans auction pages for items listed significantly below their average/normal price.
    Also finds regular auctions ending within 30 minutes that are cheaper than market.
    Also checks for Bazaar Arbitrage (AH Price < Bazaar Instant Sell).
    """
    # 1. Collect Data
    first_page = get_auctions(0)
    if not first_page or 'totalPages' not in first_page:
        return []
    
    total_available = first_page['totalPages']
    pages_to_scan = min(pages_to_scan, total_available)
    
    # Structure: item_key -> list of prices (BIN only, for market value)
    items_map = defaultdict(list)
    
    # Structure: item_key -> list of auction objects (BIN and Auction)
    auctions_map = defaultdict(list)

    now = time.time() * 1000 # ms

    for page in range(pages_to_scan):
        if progress_callback:
            progress_callback((page + 1) / pages_to_scan)
            
        data = get_auctions(page)
        if not data:
            continue
            
        for auction in data.get('auctions', []):
            if auction.get('claimed', False):
                continue

            item_name = auction.get('item_name', 'Unknown')
            tier = auction.get('tier', 'COMMON') # Rarity
            key = (item_name, tier)

            if auction.get('bin', False):
                # BIN Logic
                price = auction.get('starting_bid', 0)
                items_map[key].append(price)
                auctions_map[key].append(auction)
            else:
                # Regular Auction Logic: Only track if ending soon (< 5m)
                end_time = auction.get('end', 0)
                time_left = end_time - now
                if 0 < time_left < 300000:
                    auctions_map[key].append(auction)
            
        if page % 10 == 0:
            time.sleep(0.1)
            
    # 2. Analyze for Deals
    deals = []
    
    # Helper to clean item name for Bazaar matching
    def get_bazaar_id(name):
        return name.upper().replace(" ", "_")

    # Analyze Bazaar Flips (Iterate through all gathered auctions)
    # We do this separately or integrated? Integrated is better to avoid double looping,
    # but items_map only has BIN keys. auctions_map has everything we tracked.
    
    processed_keys = set()
    
    for key, prices in items_map.items():
        processed_keys.add(key)
        item_name = key[0]
        
        # --- Market Value Check (AH vs AH) ---
        if len(prices) >= min_count:
            prices.sort()
            reference_slice = prices[1:6]
            if reference_slice:
                market_value = sum(reference_slice) / len(reference_slice)
                
                for auc in auctions_map[key]:
                    is_bin = auc.get('bin', False)
                    price = auc.get('starting_bid', 0) if is_bin else max(auc.get('highest_bid_amount', 0), auc.get('starting_bid', 0))
                    
                    # Standard Snipe Logic
                    if price < (market_value * discount_threshold):
                        profit = market_value - price
                        if profit >= min_profit:
                            deal_type = "BIN" if is_bin else "AUCTION"
                            time_left = "BIN"
                            if not is_bin:
                                end_time = auc.get('end', 0)
                                mins = int((end_time - now) / 60000)
                                time_left = f"{mins}m left"
                            
                            deals.append({
                                "type": deal_type,
                                "source": "AH_SNIPE",
                                "item_name": key[0],
                                "tier": key[1],
                                "price": price,
                                "market_value": market_value,
                                "discount_percent": (1 - (price / market_value)) * 100,
                                "profit": profit,
                                "item_count": len(prices),
                                "command": f"/viewauction {auc.get('uuid')}",
                                "time_left": time_left
                            })

    # --- Bazaar Arbitrage Check ---
    if bazaar_prices:
        for key, auctions in auctions_map.items():
            item_name = key[0]
            bazaar_id = get_bazaar_id(item_name)
            
            if bazaar_id in bazaar_prices:
                baz_sell_price = bazaar_prices[bazaar_id] # Instant Sell Price
                
                for auc in auctions:
                    is_bin = auc.get('bin', False)
                    price = auc.get('starting_bid', 0) if is_bin else max(auc.get('highest_bid_amount', 0), auc.get('starting_bid', 0))
                    
                    # Safe Check: Is the AH price cheaper than selling 1 item to Bazaar?
                    # This guarantees profit regardless of stack size (since stack >= 1)
                    if price < baz_sell_price:
                        profit = baz_sell_price - price
                        # User requested to ignore min_profit and min_count for Bazaar flips
                        if profit > 0: 
                            deal_type = "BIN" if is_bin else "AUCTION"
                            time_left = "BIN"
                            if not is_bin:
                                end_time = auc.get('end', 0)
                                mins = int((end_time - now) / 60000)
                                time_left = f"{mins}m left"

                            deals.append({
                                "type": deal_type,
                                "source": "BAZAAR_FLIP",
                                "item_name": item_name,
                                "tier": key[1],
                                "price": price,
                                "market_value": baz_sell_price,
                                "discount_percent": (1 - (price / baz_sell_price)) * 100,
                                "profit": profit, # Per unit min profit
                                "item_count": "N/A", # Bazaar has its own volume
                                "command": f"/viewauction {auc.get('uuid')}",
                                "time_left": time_left
                            })

    # Sort by highest margin (discount percent)
    deals.sort(key=lambda x: x['discount_percent'], reverse=True)
    
    return deals

if __name__ == "__main__":
    pass
