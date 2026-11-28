#!/usr/bin/env python3
"""Generate the made-up household inventory in examples/data/household.json.

The data is random but deterministic (fixed seed) and has the kind of
structure the view is meant to reveal: categories correlate with rooms and
containers, some items have several categories, some values are missing, and
prices are spread over several orders of magnitude.

    python3 examples/generate-household.py > examples/data/household.json
"""

import json
import random
from datetime import date, timedelta

random.seed(7)

# category: (names, rooms with weights, containers with weights, value range)
CATALOGUE = {
    "tool": (
        ["Hammer", "Cordless drill", "Screwdriver set", "Spirit level", "Saw",
         "Pliers", "Tape measure", "Socket set", "Stud finder", "Clamp"],
        {"Garage": 6, "Basement": 4, "Hallway": 1},
        {"Toolbox": 5, "Shelf": 3, "Drawer": 1, None: 1},
        (5, 250),
    ),
    "book": (
        ["Atlas", "Cookbook", "Novel", "Dictionary", "Travel guide",
         "Field guide to birds", "Poetry collection", "Comic", "Biography"],
        {"Living room": 5, "Study": 4, "Bedroom": 2},
        {"Bookshelf": 7, "Box": 1, None: 2},
        (3, 60),
    ),
    "kitchen": (
        ["Blender", "Cast iron pan", "Knife set", "Toaster", "Kettle",
         "Baking tray", "Salad spinner", "Rice cooker", "Coffee grinder"],
        {"Kitchen": 9, "Basement": 1},
        {"Cupboard": 5, "Drawer": 3, None: 2},
        (8, 300),
    ),
    "clothing": (
        ["Winter jacket", "Rain coat", "Hiking boots", "Wool sweater",
         "Swimsuit", "Scarf", "Suit", "Gloves"],
        {"Bedroom": 7, "Hallway": 2, "Attic": 1},
        {"Wardrobe": 6, "Box": 2, "Drawer": 2},
        (10, 400),
    ),
    "electronics": (
        ["Laptop", "Headphones", "Camera", "Charger", "Game console",
         "Portable speaker", "E-reader", "Router", "Old phone", "Monitor"],
        {"Study": 5, "Living room": 3, "Bedroom": 1, "Attic": 1},
        {"Drawer": 3, "Shelf": 3, "Box": 2, None: 2},
        (15, 1800),
    ),
    "sports": (
        ["Tennis racket", "Bicycle helmet", "Yoga mat", "Football",
         "Ski goggles", "Tent", "Sleeping bag", "Climbing rope"],
        {"Garage": 4, "Basement": 3, "Attic": 2, "Hallway": 1},
        {"Shelf": 3, "Box": 3, None: 4},
        (10, 500),
    ),
    "document": (
        ["Passport", "Warranty card", "Insurance policy", "Tax return",
         "Rental contract", "Vaccination record", "Car manual"],
        {"Study": 9, "Bedroom": 1},
        {"Folder": 8, "Drawer": 2},
        (0, 0),
    ),
    "decoration": (
        ["Picture frame", "Vase", "Candle holder", "Christmas lights",
         "Easter decoration", "Poster", "Lamp"],
        {"Living room": 4, "Attic": 4, "Bedroom": 1, "Hallway": 1},
        {"Box": 5, "Shelf": 3, None: 2},
        (5, 150),
    ),
    "toy": (
        ["Board game", "Puzzle", "Building blocks", "Teddy bear",
         "Card game", "Kite", "Model train"],
        {"Living room": 4, "Attic": 3, "Bedroom": 2},
        {"Box": 6, "Shelf": 3, None: 1},
        (5, 200),
    ),
}

# Second categories that make sense for some items.
EXTRA = {
    "Cookbook": "kitchen", "Car manual": "document", "Camera": "sports",
    "Field guide to birds": "sports", "Christmas lights": "electronics",
    "Lamp": "electronics", "Game console": "toy", "Tent": "toy",
    "Warranty card": "electronics", "Hiking boots": "sports",
    "Comic": "toy", "E-reader": "book", "Model train": "electronics",
}

COUNTS = {"tool": 45, "book": 60, "kitchen": 40, "clothing": 35, "electronics": 40,
          "sports": 30, "document": 25, "decoration": 25, "toy": 25}


def pick(weights):
    keys = list(weights)
    return random.choices(keys, weights=[weights[k] for k in keys])[0]


def main():
    items = []
    start = date(2012, 1, 1)
    for category, count in COUNTS.items():
        names, rooms, containers, (lo, hi) = CATALOGUE[category]
        for _ in range(count):
            name = random.choice(names)
            categories = [category]
            if name in EXTRA and random.random() < 0.7:
                categories.append(EXTRA[name])
            # Log-uniform values: many cheap things, a few expensive ones.
            if hi == 0:
                value = None
            else:
                value = round(lo * (hi / lo) ** random.random(), 2)
                if random.random() < 0.08:
                    value = None
            purchased = start + timedelta(days=random.randrange(0, 365 * 13))
            item = {
                "name": name,
                "category": categories if len(categories) > 1 else category,
                "room": pick(rooms) if random.random() > 0.03 else None,
                "container": pick(containers),
                "value": value,
                "purchased": purchased.isoformat() if random.random() > 0.15 else None,
                "quantity": random.choice([1, 1, 1, 1, 1, 2, 2, 3, 4, 6]),
            }
            items.append(item)
    random.shuffle(items)
    for i, item in enumerate(items, start=1):
        item = {"id": i, **item}
        items[i - 1] = {k: v for k, v in item.items() if v is not None}
    print(json.dumps(items, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
