"""Flask web app for the Campus Dining Delivery Simulator."""
from flask import Flask, abort, render_template_string, request
from urllib.error import URLError

from dining_delivery import (
    DISTANCES,
    DRIVERS,
    OFFICIAL_MENUS,
    DeliveryOrder,
    assign_wait_time,
    get_official_menu,
    get_wait_range,
)
import random

app = Flask(__name__)

PAGE = r"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Campus Dining Simulator</title>
  <style>
    :root { --red:#881c1c; --ink:#20252b; --muted:#667085; --line:#e6e8eb; --paper:#f7f7f5; }
    * { box-sizing:border-box; }
    body { margin:0; background:var(--paper); color:var(--ink); font:16px/1.5 system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif; }
    header { background:var(--red); color:#fff; padding:2.5rem max(1rem,calc((100% - 1050px)/2)); }
    header h1 { margin:0 0 .35rem; font-size:clamp(1.8rem,4vw,2.6rem); line-height:1.15; }
    header p { margin:0; color:#f4eaea; max-width:760px; }
    main { max-width:1050px; margin:1.5rem auto 4rem; padding:0 1rem; }
    .card { background:#fff; border:1px solid var(--line); border-radius:14px; padding:1.25rem; margin:1rem 0; box-shadow:0 2px 8px #18223008; }
    .controls { display:grid; grid-template-columns:repeat(auto-fit,minmax(190px,1fr)); gap:1rem; align-items:end; }
    label { display:block; font-weight:600; margin-bottom:.3rem; }
    select,input[type=text],input[type=number] { width:100%; border:1px solid #cdd2d8; border-radius:8px; padding:.68rem .75rem; background:#fff; color:var(--ink); font:inherit; }
    button,.button { border:0; border-radius:8px; padding:.72rem 1rem; background:var(--red); color:white; font:600 1rem inherit; cursor:pointer; text-decoration:none; display:inline-block; }
    button:hover,.button:hover { background:#671515; }
    .menu-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(280px,1fr)); gap:.85rem; }
    details { border:1px solid var(--line); border-radius:10px; background:#fff; padding:.8rem 1rem; }
    summary { cursor:pointer; font-weight:700; color:var(--red); }
    .dish { display:flex; gap:.65rem; padding:.55rem 0; border-bottom:1px solid #f0f1f2; align-items:flex-start; }
    .dish:last-child { border:0; }
    .dish input { margin-top:.35rem; accent-color:var(--red); }
    .price,.muted { color:var(--muted); font-size:.92rem; }
    .badge { display:inline-block; border-radius:99px; background:#f3e9e9; color:#6c2020; padding:.05rem .48rem; font-size:.78rem; margin:.15rem .2rem 0 0; }
    .notice { border-left:4px solid #c88a22; background:#fff8e8; padding:.85rem 1rem; border-radius:4px 8px 8px 4px; }
    .error { border-left-color:#b42318; background:#fff1f0; }
    pre { white-space:pre-wrap; overflow-wrap:anywhere; background:#f5f6f7; border-radius:10px; padding:1rem; }
    .row { display:flex; justify-content:space-between; align-items:center; gap:1rem; flex-wrap:wrap; }
    footer { color:var(--muted); font-size:.9rem; padding:1rem 0; }
    @media(max-width:600px) { header { padding:1.5rem 1rem; } main { margin-top:.8rem; } }
  </style>
</head>
<body>
<header>
  <h1>Campus Dining Delivery Simulator</h1>
  <p>Explore current dining commons menus and build a simulated order.</p>
</header>
<main>
  <div class="notice"><strong>Learning project:</strong> This app does not send orders to UMass Dining. Menu dishes come from the official menu page; prices below are estimates, not official prices.</div>
  <section class="card">
    <form method="get" action="/" class="controls">
      <div><label for="location">Dining commons</label>
        <select name="location" id="location">
        {% for name in locations %}<option value="{{name}}" {% if name==location %}selected{% endif %}>{{name}}</option>{% endfor %}
        </select>
      </div>
      <div><label for="residence">Your residence</label>
        <select name="residence" id="residence">
        {% for name in residences %}<option value="{{name}}" {% if name==residence %}selected{% endif %}>{{name}}</option>{% endfor %}
        </select>
      </div>
      <div><button type="submit">Load menu</button></div>
    </form>
    {% if source_url %}<p class="muted"><a href="{{source_url}}" target="_blank" rel="noopener">Check the official {{location}} menu</a></p>{% endif %}
  </section>

  {% if error %}<section class="card notice error"><strong>Menu unavailable.</strong> {{error}} Please try again or use the official menu link above.</section>{% endif %}

  {% if menu %}
  <section class="card">
    <div class="row"><div><h2>{{location}} menu</h2><p class="muted">Menu refreshed from UMass Dining for this request. Dishes are grouped by meal and station.</p></div>
      <span class="muted">Estimated wait: {{wait_low}}–{{wait_high}} minutes</span></div>
    <form method="post" action="/order">
      <input type="hidden" name="location" value="{{location}}"><input type="hidden" name="residence" value="{{residence}}">
      <div class="menu-grid">
      {% for section, dishes in menu.items() %}
        <details {% if loop.first %}open{% endif %}><summary>{{section}}</summary>
        {% for dish, (price, tags) in dishes.items() %}
          <label class="dish"><input type="checkbox" name="items" value="{{section}}|||{{dish}}">
            <span>{{dish}}<br><span class="price">Estimated ${{'%.2f'|format(price)}}</span>
            {% for tag in tags %}<span class="badge">{{tag}}</span>{% endfor %}</span>
          </label>
        {% endfor %}</details>
      {% endfor %}
      </div>
      <div class="controls" style="margin-top:1.2rem">
        <div><label for="customer">Name</label><input id="customer" name="customer" type="text" maxlength="60" required></div>
        <div><label for="tip">Tip estimate (%)</label><input id="tip" name="tip" type="number" min="0" max="30" value="15" required></div>
        <div><button type="submit">Calculate simulated order</button></div>
      </div>
    </form>
  </section>
  {% endif %}

  {% if receipt %}<section class="card"><h2>Simulated receipt</h2><pre>{{receipt}}</pre><p><strong>Estimated total: ${{'%.2f'|format(total)}}</strong> · No order was sent.</p></section>{% endif %}
  <footer>Estimates are for demonstration only. Confirm menu items, ingredients, dietary needs, and prices with UMass Dining. Dietary badges appear only when listed in the menu page.</footer>
</main>
</body></html>"""


def render_page(location, residence, menu=None, error=None, receipt=None, total=None):
    distance = DISTANCES[residence][location + " Dining Commons"]
    low, high = get_wait_range(distance)
    return render_template_string(
        PAGE,
        locations=list(OFFICIAL_MENUS),
        residences=list(DISTANCES),
        location=location,
        residence=residence,
        menu=menu,
        source_url=OFFICIAL_MENUS[location],
        error=error,
        wait_low=low,
        wait_high=high,
        receipt=receipt,
        total=total,
    )


def load_selected_menu(location):
    if location not in OFFICIAL_MENUS:
        abort(400, "Unknown dining commons.")
    return get_official_menu(location)


@app.route("/", methods=["GET"])
def index():
    location = request.args.get("location", "Berkshire")
    residence = request.args.get("residence", "Southwest")
    if location not in OFFICIAL_MENUS:
        location = "Berkshire"
    if residence not in DISTANCES:
        residence = "Southwest"
    try:
        menu = load_selected_menu(location)
        return render_page(location, residence, menu=menu)
    except (URLError, TimeoutError, OSError, ValueError) as error:
        return render_page(location, residence, error=str(error)), 502


@app.route("/order", methods=["POST"])
def place_order():
    location = request.form.get("location", "Berkshire")
    residence = request.form.get("residence", "Southwest")
    if location not in OFFICIAL_MENUS or residence not in DISTANCES:
        abort(400, "Invalid dining location or residence.")
    try:
        menu = load_selected_menu(location)
    except (URLError, TimeoutError, OSError, ValueError) as error:
        return render_page(location, residence, error=str(error)), 502

    customer = request.form.get("customer", "").replace("|", " ").strip()
    try:
        tip = float(request.form.get("tip", "15"))
    except ValueError:
        tip = 15.0
    if not customer or not 0 <= tip <= 30:
        return render_page(location, residence, menu=menu,
                           error="Enter your name and a tip from 0 to 30 percent."), 400

    selected = []
    for value in request.form.getlist("items"):
        if "|||" not in value:
            continue
        section, dish = value.split("|||", 1)
        price_tags = menu.get(section, {}).get(dish)
        if price_tags is not None:
            selected.append((dish, price_tags[0]))
    if not selected:
        return render_page(location, residence, menu=menu,
                           error="Select at least one dish from the menu."), 400

    distance = DISTANCES[residence][location + " Dining Commons"]
    order = DeliveryOrder(customer, residence, location, distance)
    for dish, price in selected:
        order.add_item(dish, price)
    order.tip_percent = tip
    order.wait_minutes = assign_wait_time(distance)
    order.driver = random.choice(DRIVERS)
    return render_page(location, residence, menu=menu,
                       receipt=order.receipt_text(), total=order.get_total())


if __name__ == "__main__":
    app.run(debug=True)
