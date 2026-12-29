# Campus Dining Delivery Simulator

**Try it: [campus-dining-delivery-simulator.vercel.app](https://campus-dining-delivery-simulator.vercel.app)**

I made this project to practice Python and build a small campus dining app. It reads the current menus from UMass Dining and lets you put together a pretend order. There is a browser version built with Flask and a command-line version.

This is a class/personal project, not an official UMass Dining service. It does not send orders or take payment. UMass Dining's menu pages list dishes, but not prices, so the prices and totals in this app are estimates.

![The web app showing a simulated receipt](docs/screenshot.png)

## What it can do

- Load menus for Berkshire, Worcester, Franklin, and Hampshire.
- Show dishes by meal and station, along with dietary labels when the menu page includes them.
- Build an order, estimate its subtotal and tip, and show a receipt.
- Estimate a delivery wait based on residence and dining commons.
- Save order history when using the command-line version.

## Built with

Python, Flask (with a Jinja template), Python's built-in `html.parser` and `urllib` for reading the menu pages, Vercel for hosting, and pytest for tests. There is no database: each request reads the menu fresh.

## How it works

1. **Read the menu.** `get_official_menu()` downloads the dining commons' menu page. `MenuParser` walks the HTML, tracking the current meal (Lunch, Dinner, ...) and station (Grill, Dessert, ...) from the headings, and collects each dish name plus any dietary icons (vegan, vegetarian, gluten free, halal).
2. **Estimate prices.** Because the page has no prices, `estimate_price()` gives each dish a rough price from its station and name, for example drinks at $2.50 and entrees at $8.50.
3. **Build the order.** A `DeliveryOrder` holds the items, the tip percent, a driver and a wait time. The wait is random within a range that grows with the distance between the residence area and the dining commons (`get_wait_range()`).
4. **Show it.** The Flask app renders the menu and receipt in the browser; the command-line version walks through the same steps with numbered menus and saves confirmed orders to `order_history.txt`.

If the menu page can't be reached, or a dining commons is closed and lists no dishes, the app shows a clear message and a link to the official menu instead of crashing.

## Run the web app

You need Python 3.9 or newer and an internet connection.

1. Clone or download this repository.
2. Open a terminal in the project folder.
3. Install Flask and start the app:

   ```bash
   python3 -m pip install -r requirements.txt
   python3 app.py
   ```

4. Open the local address printed in your terminal.

## Run the command-line version

```bash
python3 dining_delivery.py
```

On Windows, use `py dining_delivery.py`. Choose **5** from the menu to quit. This version runs a few checks at startup and saves confirmed simulated orders in `order_history.txt`.

## Run the tests

```bash
python3 -m pip install -r requirements-dev.txt
python3 -m pytest
```

The tests cover the order math, the history file, the menu reader (using small sample pages, so no internet is needed), and the Flask pages.

## Deploy on Vercel

The web app uses Flask and is set up for Vercel. Push the project to GitHub with `app.py` and `requirements.txt` in the repository's top-level folder. In Vercel, import that repository and deploy using the Flask preset. Vercel will install Flask from `requirements.txt`.

See [Vercel's Flask deployment guide](https://vercel.com/kb/guide/ship-a-flask-app-on-vercel).

## Menu data and estimated prices

The app reads the menu pages for [Berkshire](https://www.umassdining.com/locations-menus/berkshire/menu), [Worcester](https://www.umassdining.com/locations-menus/worcester/menu), [Franklin](https://www.umassdining.com/locations-menus/franklin/menu), and [Hampshire](https://www.umassdining.com/locations-menus/hampshire/menu). It loads the menu when a page is opened or an order is submitted. If the website changes its page layout, the menu reader may need to be updated.

Because UMass Dining doesn't list per-item prices on these pages, `estimate_price()` in `dining_delivery.py` assigns rough prices based on the station and dish name. They aren't official prices. Dietary labels may not be listed for every dish, so check the official menu or ask dining staff about ingredients and allergies.

## Files

- `app.py` - Flask web app and Vercel entry point.
- `dining_delivery.py` - menu reader, command-line app, and order calculations.
- `tests/` - pytest tests.
- `requirements.txt` - Flask dependency. `requirements-dev.txt` adds pytest.

## Ideas for later

I could make the menu reader more reliable if the site changes, cache each menu for a few minutes so the app doesn't download it on every click, add Blue Wall (the distances are already in the code), or look for a supported data source that includes item prices.
