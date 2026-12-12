# Campus Dining Delivery Simulator

I made this project to practice Python and build a small campus dining app. It reads the current menus from UMass Dining and lets you put together a pretend order. There is a browser version built with Flask and a command-line version.

This is a class/personal project, not an official UMass Dining service. It does not send orders or take payment. UMass Dining's menu pages list dishes, but not prices, so the prices and totals in this app are estimates.

## What it can do

- Load menus for Berkshire, Worcester, Franklin, and Hampshire.
- Show dishes by meal and station, along with dietary labels when the menu page includes them.
- Build an order, estimate its subtotal and tip, and show a receipt.
- Estimate a delivery wait based on residence and dining commons.
- Save order history when using the command-line version.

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

## Deploy on Vercel

The web app uses Flask and is set up for Vercel. Push the project to GitHub with `app.py` and `requirements.txt` in the repository's top-level folder. In Vercel, import that repository and deploy using the Flask preset. Vercel will install Flask from `requirements.txt`.

See [Vercel's Flask deployment guide](https://vercel.com/kb/guide/ship-a-flask-app-on-vercel).

## Menu data and estimated prices

The app reads the menu pages for [Berkshire](https://www.umassdining.com/locations-menus/berkshire/menu), [Worcester](https://www.umassdining.com/locations-menus/worcester/menu), [Franklin](https://www.umassdining.com/locations-menus/franklin/menu), and [Hampshire](https://www.umassdining.com/locations-menus/hampshire/menu). It loads the menu when a page is opened or an order is submitted. If the website changes its page layout, the menu reader may need to be updated.

Because UMass Dining doesn't list per-item prices on these pages, `estimate_price()` in `dining_delivery.py` assigns rough prices based on the station and dish name. They aren't official prices. Dietary labels may not be listed for every dish, so check the official menu or ask dining staff about ingredients and allergies.

## Files

- `app.py` - Flask web app and Vercel entry point.
- `dining_delivery.py` - menu reader, command-line app, and order calculations.
- `requirements.txt` - Flask dependency.
- `project_explanation.pdf` - short project write-up.

## Ideas for later

I could add automated tests, make the menu reader more reliable if the site changes, or look for a supported data source that includes item prices.
