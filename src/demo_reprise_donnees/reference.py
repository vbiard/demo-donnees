"""Reference data, loaded as lookup tables in the target.

In a real project the business provides it; here the menu comes from the
dataset description on Kaggle.
"""

# Menu: each item is sold at a single fixed unit price.
MENU_PRICES = {
    "Coffee": 2.0,
    "Tea": 1.5,
    "Sandwich": 4.0,
    "Salad": 5.0,
    "Cake": 3.0,
    "Cookie": 1.0,
    "Smoothie": 4.0,
    "Juice": 3.0,
}

PAYMENT_METHODS = ["Cash", "Credit Card", "Digital Wallet"]

LOCATIONS = ["In-store", "Takeaway"]
