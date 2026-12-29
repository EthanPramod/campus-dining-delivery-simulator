import random
import webbrowser
from datetime import datetime
from html.parser import HTMLParser
from urllib.error import URLError
from urllib.request import Request, urlopen

MAX_TIP = 30
BASE_WAIT = 8
MINUTES_PER_MILE = 6
WAIT_SPREAD = 10
HISTORY_FILE = "order_history.txt"

OFFICIAL_MENUS = {
    "Berkshire": "https://www.umassdining.com/locations-menus/berkshire/menu",
    "Worcester": "https://www.umassdining.com/locations-menus/worcester/menu",
    "Franklin": "https://www.umassdining.com/locations-menus/franklin/menu",
    "Hampshire": "https://www.umassdining.com/locations-menus/hampshire/menu",
}

def estimate_price(name, station):
    """Give a rough item estimate because the official menu has no prices."""
    item = name.lower()
    section = station.lower()
    if any(word in item for word in ("coffee", "tea", "juice", "water", "soda", "lemonade")):
        return 2.50
    if any(word in section for word in ("dessert", "pastry", "bakery")):
        return 3.50
    if any(word in section for word in ("soup", "salad", "side", "vegetable", "starch")):
        return 4.50
    if any(word in section for word in ("entree", "grill", "tandoor", "meat", "seafood")):
        return 8.50
    if any(word in item for word in ("chicken", "beef", "pork", "fish", "shrimp", "turkey", "burger")):
        return 8.50
    return 6.00


class MenuParser(HTMLParser):
    """Collect dish names from the menu list on a UMass Dining page."""

    def __init__(self):
        super().__init__()
        self.in_menu = False
        self.in_item = False
        self.in_link = False
        self.link_text = []
        self.items = []
        self.heading_tag = None
        self.heading_text = []
        self.meal = "Menu"
        self.station = "Other"
        self.current_name = ""
        self.labels = set()
        # Link text on the page that is not a dish. "Closed" shows up when a
        # dining commons is closed (for example over winter break).
        self.skip_names = {"Breakfast", "Brunch", "Lunch", "Dinner",
                           "Grab n' Go", "Grab 'N Go", "Late Night",
                           "See Today's Menu", "See Upcoming Specials",
                           "Closed", "Nutrition Facts"}
        # Headings that are not stations, like the nutrition label pop-up.
        self.skip_headings = {"Nutrition Facts"}

    def handle_starttag(self, tag, attrs):
        if tag in {"h1", "h2", "h3", "h4"}:
            self.heading_tag = tag
            self.heading_text = []
        if tag == "li" and self.in_menu:
            self.in_item = True
            self.current_name = ""
            self.labels = set()
        elif tag == "a" and self.in_item and not self.in_link:
            self.in_link = True
            self.link_text = []
        elif tag == "img" and self.in_item:
            details = " ".join(value for key, value in attrs
                               if key in {"alt", "title", "src"}).lower()
            for label in ("vegan", "vegetarian", "gluten free", "gluten-free", "halal"):
                if label in details:
                    self.labels.add(label.replace("-", " ").title())

    def handle_endtag(self, tag):
        if tag == self.heading_tag:
            title = " ".join("".join(self.heading_text).split())
            if title.startswith("Menu For"):
                self.in_menu = True
            elif self.in_menu and title:
                if title in {"Breakfast", "Brunch", "Lunch", "Dinner",
                             "Grab n' Go", "Grab 'N Go", "Late Night"}:
                    self.meal = title
                    self.station = "Other"
                elif title not in self.skip_headings:
                    self.station = title
            self.heading_tag = None
        if tag == "a" and self.in_link:
            name = " ".join("".join(self.link_text).split())
            if name and name not in self.skip_names:
                self.current_name = name
            self.in_link = False
        elif tag == "li":
            if self.current_name:
                entry = (self.meal, self.station, self.current_name,
                         tuple(sorted(self.labels)))
                if entry not in self.items:
                    self.items.append(entry)
            self.in_item = False

    def handle_data(self, data):
        if data.strip() == "Useful Links":
            self.in_menu = False
        if self.heading_tag:
            self.heading_text.append(data)
        if self.in_link:
            self.link_text.append(data)


def get_official_menu(location):
    """Download today's official menu and return dish names with estimate prices."""
    request = Request(OFFICIAL_MENUS[location],
                      headers={"User-Agent": "CampusDiningSimulator/1.0"})
    with urlopen(request, timeout=10) as response:
        page = response.read().decode("utf-8", errors="replace")

    parser = MenuParser()
    parser.feed(page)
    if not parser.items:
        raise ValueError("No dishes are listed on the official menu right now. "
                         "The dining commons may be closed.")
    menu = {}
    for meal, station, name, labels in parser.items:
        section = f"{meal} - {station}"
        menu.setdefault(section, {})[name] = (estimate_price(name, station), labels)
    return menu

YES_ANSWERS = {"y", "yes"}

# Approximate distances in miles from each residence to each dining location.
DISTANCES = {
    "Southwest": {"Worcester Dining Commons": 0.9, "Franklin Dining Commons": 0.3,
                  "Berkshire Dining Commons": 0.4, "Hampshire Dining Commons": 1.0,
                  "Blue Wall": 0.6},
    "Orchard Hill": {"Worcester Dining Commons": 0.5, "Franklin Dining Commons": 0.8,
                     "Berkshire Dining Commons": 0.2, "Hampshire Dining Commons": 0.7,
                     "Blue Wall": 0.6},
    "Central": {"Worcester Dining Commons": 0.2, "Franklin Dining Commons": 0.7,
                "Berkshire Dining Commons": 0.5, "Hampshire Dining Commons": 0.9,
                "Blue Wall": 0.4},
    "Northeast": {"Worcester Dining Commons": 0.8, "Franklin Dining Commons": 0.9,
                  "Berkshire Dining Commons": 0.9, "Hampshire Dining Commons": 0.2,
                  "Blue Wall": 0.5},
    "Sylvan": {"Worcester Dining Commons": 0.6, "Franklin Dining Commons": 1.0,
               "Berkshire Dining Commons": 0.3, "Hampshire Dining Commons": 0.8,
               "Blue Wall": 0.7},
}

DRIVERS = ["Alex", "Jordan", "Priya", "Marcus", "Sam", "Taylor"]


# Wait time functions
def get_wait_range(distance):
    """Return the estimated low and high wait times in minutes."""
    low = BASE_WAIT + round(distance * MINUTES_PER_MILE)
    high = low + WAIT_SPREAD
    return low, high


def assign_wait_time(distance):
    """Choose a random wait time inside the estimated range."""
    low, high = get_wait_range(distance)
    return random.randint(low, high)


# Order class
class DeliveryOrder:
    """One delivery order: who, from where, to where, what, tip, and wait time."""

    def __init__(self, customer, residence, location, distance):
        self.customer = customer
        self.residence = residence
        self.location = location
        self.distance = distance
        self.items = []
        self.tip_percent = 0.0
        self.wait_minutes = 0
        self.driver = ""

    def get_subtotal(self):
        """Return the order subtotal rounded to cents."""
        return round(sum([price for name, price in self.items]), 2)

    def add_item(self, name, price):
        """Add a menu item to the order."""
        self.items.append((name, price))
        return True

    def get_tip(self):
        """Tip = subtotal multiplied by the tip percent."""
        return round(self.get_subtotal() * self.tip_percent / 100, 2)

    def get_total(self):
        """Subtotal plus tip."""
        return round(self.get_subtotal() + self.get_tip(), 2)

    def dispatch(self):
        """Assign a random wait time and a random driver."""
        self.wait_minutes = assign_wait_time(self.distance)
        self.driver = random.choice(DRIVERS)

    def receipt_text(self):
        """Build the receipt as one string, grouping repeated items together."""
        # Count repeated items so the receipt can group them together.
        counts = {}
        prices = {}
        for name, price in self.items:
            counts[name] = counts.get(name, 0) + 1
            prices[name] = price

        lines = ["=" * 44,
                 "UMASS DINING DELIVERY - RECEIPT",
                 "=" * 44,
                 f"Customer: {self.customer}",
                 f"From:     {self.location}",
                 f"To:       {self.residence} ({self.distance} miles)",
                 f"Driver:   {self.driver}",
                 "-" * 44]
        for name in counts:
            line_total = counts[name] * prices[name]
            lines.append(f"{counts[name]} x {name:<26} ${line_total:>6.2f}")
        lines.append("-" * 44)
        lines.append(f"Subtotal: ${self.get_subtotal():.2f}")
        lines.append(f"Tip ({self.tip_percent:g}%): ${self.get_tip():.2f}")
        lines.append(f"TOTAL:    ${self.get_total():.2f}")
        lines.append(f"Estimated wait: {self.wait_minutes} minutes")
        lines.append("=" * 44)
        return "\n".join(lines)

    def history_line(self):
        """One line of text for the history file. Fields are separated by ' | '."""
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
        fields = [stamp, self.customer, self.location, str(len(self.items)),
                  f"{self.get_total():.2f}", f"{self.get_tip():.2f}",
                  str(self.wait_minutes)]
        return " | ".join(fields)


# Input helpers
def get_int_choice(prompt, low, high):
    """Keep asking until the user types a whole number from low to high."""
    while True:
        raw = input(prompt)
        try:
            choice = int(raw)
        except ValueError:
            print("Please type a number.")
            continue
        if not (low <= choice <= high):
            print(f"Please choose a number from {low} to {high}.")
        else:
            return choice


def choose_from_list(heading, options):
    """Show a numbered list of options and return the one the user picks."""
    print(f"\n{heading}")
    for number, option in enumerate(options, start=1):
        print(f"  {number}. {option}")
    pick = get_int_choice("Your choice: ", 1, len(options))
    return options[pick - 1]


def get_name():
    """Ask for a name. Removes '|' (our file separator) and rejects blanks."""
    while True:
        name = input("What is your name? ").replace("|", "").strip()
        if name:
            return name
        print("Name can't be empty.")


def get_tip_percent():
    """Ask for a tip percent between 0 and MAX_TIP and return it as a float."""
    while True:
        raw = input(f"Tip percent (0-{MAX_TIP}, for example 15): ")
        try:
            percent = float(raw)
        except ValueError:
            print("Please type a number like 15.")
            continue
        if percent < 0 or percent > MAX_TIP:
            print(f"Tip must be between 0 and {MAX_TIP} percent.")
        else:
            return percent


# Order flow
def fill_order(order, menu):
    """Let the user choose dishes from meal and station sections."""
    sections = list(menu.keys())
    while True:
        print(f"\n--- {order.location} Menu ---")
        for number, section in enumerate(sections, start=1):
            print(f"  {number}. {section}")
        print("  0. Finish ordering")
        print(f"Cart: {len(order.items)} items, estimated subtotal ${order.get_subtotal():.2f}")
        pick = get_int_choice("Choose a menu section: ", 0, len(sections))
        if pick == 0:
            break
        section_items = menu[sections[pick - 1]]
        names = list(section_items.keys())
        print(f"\n{sections[pick - 1]}")
        for number, name in enumerate(names, start=1):
            price, labels = section_items[name]
            dietary = f" [{', '.join(labels)}]" if labels else ""
            print(f"  {number}. {name} - estimated ${price:.2f}{dietary}")
        print("  0. Back to sections")
        item_pick = get_int_choice("Choose an item: ", 0, len(names))
        if item_pick:
            item = names[item_pick - 1]
            price, _ = section_items[item]
            order.add_item(item, price)
            print(f"Added {item}.")


def place_order():
    """Run one complete order from start to receipt."""
    name = get_name()
    residence = choose_from_list("Where are you right now?", list(DISTANCES.keys()))
    location = choose_from_list("Choose a dining commons:", list(OFFICIAL_MENUS.keys()))

    try:
        menu = get_official_menu(location)
    except (URLError, TimeoutError, OSError, ValueError) as error:
        print(f"Couldn't load today's official menu: {error}")
        print("Please try again later or check the UMass Dining website.")
        return

    print(f"\nToday's menu for {location} was loaded from UMass Dining.")
    print("Prices are estimates, not official UMass Dining prices. There are no order limits.")

    distance = DISTANCES[residence][location + " Dining Commons"]
    low, high = get_wait_range(distance)
    print(f"\n{location} is {distance} miles from {residence}. "
          f"Expect a wait of about {low}-{high} minutes.")

    order = DeliveryOrder(name, residence, location, distance)
    fill_order(order, menu)

    if len(order.items) == 0:
        print("Your cart is empty, so no order was placed.")
        return

    order.tip_percent = get_tip_percent()
    print(f"\nSubtotal ${order.get_subtotal():.2f} + tip ${order.get_tip():.2f} "
          f"= total ${order.get_total():.2f}")
    answer = input("Place this order? (y/n): ").strip().lower()
    if answer not in YES_ANSWERS:
        print("Order cancelled.")
        return

    order.dispatch()
    print("\n" + order.receipt_text())
    save_order(order)
    print("Order saved to your history.")


def browse_menus():
    """Show dishes loaded from an official current menu page."""
    location = choose_from_list("Choose a dining commons:", list(OFFICIAL_MENUS.keys()))
    try:
        menu = get_official_menu(location)
    except (URLError, TimeoutError, OSError, ValueError) as error:
        print(f"Couldn't load today's official menu: {error}")
        print("Please try again later or check the UMass Dining website.")
        return
    print(f"\nCurrent menu for {location}:")
    for section, items in menu.items():
        print(f"\n{section}")
        for item, (price, labels) in items.items():
            dietary = f" [{', '.join(labels)}]" if labels else ""
            print(f"  {item} - estimated ${price:.2f}{dietary}")


def open_official_menu():
    """Open the official dated menu page for a dining commons."""
    location = choose_from_list("Choose a dining commons:", list(OFFICIAL_MENUS.keys()))
    print(f"Opening the official {location} menu in your browser.")
    webbrowser.open(OFFICIAL_MENUS[location])



# File functions
def save_order(order, filename=HISTORY_FILE):
    """Append one order to the history file (mode 'a' keeps old orders)."""
    with open(filename, "a") as file:
        file.write(order.history_line() + "\n")


def read_history(filename=HISTORY_FILE):
    """Return saved orders, or an empty list if no history exists yet."""
    orders = []
    try:
        with open(filename, "r") as file:
            for line in file:
                parts = line.strip().split(" | ")
                if len(parts) == 7:
                    orders.append(parts)
    except FileNotFoundError:
        pass
    return orders


def show_history():
    """Print past orders plus simple stats (total spent, orders per location)."""
    orders = read_history()
    if not orders:
        print("\nNo past orders yet.")
        return

    print("\nYour order history:")
    spent = 0.0
    per_location = {}
    for stamp, customer, location, count, total, tip, wait in orders:
        print(f"  {stamp} | {customer} | {location} | {count} items | ${total}")
        spent += float(total)
        per_location[location] = per_location.get(location, 0) + 1

    print(f"\nOrders placed: {len(orders)}")
    print(f"Total spent:   ${spent:.2f}")
    favorite = max(per_location, key=per_location.get)
    print(f"Most ordered from: {favorite} ({per_location[favorite]} orders)")


# A few checks for the main calculations and data.
def run_tests():
    """Check the important pieces with assert statements.
    If any assert is False, Python stops with an AssertionError."""
    assert get_wait_range(0) == (8, 18)
    assert get_wait_range(1.0) == (14, 24)

    for _ in range(200):
        wait = assign_wait_time(0.5)
        assert 11 <= wait <= 21

    order = DeliveryOrder("Test", "Southwest", "Blue Wall", 0.5)
    assert order.add_item("Item A", 10.00)
    assert order.add_item("Item B", 20.00)
    order.tip_percent = 15
    assert order.get_subtotal() == 30.00
    assert order.get_tip() == 4.50
    assert order.get_total() == 34.50

    for _ in range(20):
        assert order.add_item("Extra Item", 20.00)
    assert len(order.items) == 22
    assert order.get_subtotal() == 430.00

    order.dispatch()
    assert order.driver in DRIVERS
    assert order.wait_minutes >= 11

    assert read_history("no_such_file.txt") == []

    for residence in DISTANCES:
        for location in OFFICIAL_MENUS:
            assert location + " Dining Commons" in DISTANCES[residence]

    print("All tests passed.")


# Main menu
def main():
    """Main menu loop."""
    print("Welcome to UMass Dining Delivery!")
    while True:
        print("\n1. Place a new order")
        print("2. Browse all menus")
        print("3. Open an official daily dining menu")
        print("4. View order history")
        print("5. Quit")
        choice = get_int_choice("Choose an option: ", 1, 5)
        if choice == 1:
            place_order()
        elif choice == 2:
            browse_menus()
        elif choice == 3:
            open_official_menu()
        elif choice == 4:
            show_history()
        else:
            print("Goodbye!")
            break


if __name__ == "__main__":
    run_tests()
    main()
