
# Dictionary of Forge Recipes
# Key: Bazaar Product ID of the output item
# Value: Dictionary with 'ingredients' (dict) and 'duration' (hours)

FORGE_RECIPES = {
    "REFINED_DIAMOND": {
        "ingredients": {"ENCHANTED_DIAMOND_BLOCK": 2},
        "duration": 8
    },
    "REFINED_MITHRIL": {
        "ingredients": {"ENCHANTED_MITHRIL": 160},
        "duration": 6
    },
    "REFINED_TITANIUM": {
        "ingredients": {"ENCHANTED_TITANIUM": 16},
        "duration": 12
    },
    "GOLDEN_PLATE": {
        "ingredients": {"ENCHANTED_GOLD_BLOCK": 2, "GLACITE_JEWEL": 5},
        "duration": 6
    },
    "MITHRIL_PLATE": {
        "ingredients": {"REFINED_MITHRIL": 5, "GOLDEN_PLATE": 1, "ENCHANTED_IRON_BLOCK": 1},
        "duration": 18
    },
    "GEMSTONE_MIXTURE": {
        "ingredients": {"SLUDGE_JUICE": 320, "FINE_AMBER_GEM": 4, "FINE_AMETHYST_GEM": 4, "FINE_JADE_GEM": 4, "FINE_SAPPHIRE_GEM": 4},
        "duration": 4
    },
    "BEJEWELED_HANDLE": {
        "ingredients": {"GLACITE_JEWEL": 3, "REFINED_DIAMOND": 1},
        "duration": 0.5
    },
    "DRILL_ENGINE": {
        "ingredients": {"ENCHANTED_IRON_BLOCK": 1, "REFINED_DIAMOND": 3, "GOLDEN_PLATE": 3, "REDSTONE_ENGINE": 1},
        "duration": 30
    }
}
