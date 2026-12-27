import streamlit as st
import requests
import re
import json
from urllib.parse import quote

# ---------------- PAGE ----------------
st.set_page_config(page_title="Twiggy Genie | Food, delivered", page_icon="", layout="wide")

API = "https://twiggy-genie-uy4y.onrender.com"
st.session_state.setdefault("token", "")
st.session_state.setdefault("profile", {})
st.session_state.setdefault("restaurants", [])
st.session_state.setdefault("menu", [])
st.session_state.setdefault("selected_restaurant", {})
st.session_state.setdefault("preview", None)
st.session_state.setdefault("last_order", None)
st.session_state.setdefault("nav", "Home")

# Curated Unsplash food photography. Used as visual fallbacks when API data has no image.
FOOD_PHOTOS = {
    "default": "https://images.unsplash.com/photo-1546069901-ba9599a7e63cRs. w=900&q=85",
    "dosa": "https://images.unsplash.com/photo-1668236543090-82eba5ee5976Rs. w=900&q=85",
    "idli": "https://images.unsplash.com/photo-1589301760014-d929f3979dbcRs. w=900&q=85",
    "biryani": "https://images.unsplash.com/photo-1563379091339-03246963d96cRs. w=900&q=85",
    "pizza": "https://images.unsplash.com/photo-1513104890138-7c749659a591Rs. w=900&q=85",
    "burger": "https://images.unsplash.com/photo-1568901346375-23c9450c58cdRs. w=900&q=85",
    "noodles": "https://images.unsplash.com/photo-1569718212165-3a8278d5f624Rs. w=900&q=85",
    "rice": "https://images.unsplash.com/photo-1512058564366-18510be2db19Rs. w=900&q=85",
    "thali": "https://images.unsplash.com/photo-1546069901-ba9599a7e63cRs. w=900&q=85",
    "samosa": "https://images.unsplash.com/photo-1601050690597-df0568f70950Rs. w=900&q=85",
    "paneer": "https://images.unsplash.com/photo-1631452180519-c014fe946bc7Rs. w=900&q=85",
    "cake": "https://images.unsplash.com/photo-1578985545062-69928b1d9587Rs. w=900&q=85",
    "sweet": "https://images.unsplash.com/photo-1551024506-0 inRs. auto=format&w=900&q=85",
    "salad": "https://images.unsplash.com/photo-1512621776951-a57141f2eefdRs. w=900&q=85",
}

# Remove accidental malformed optional photo entries; valid defaults are selected below.
FOOD_PHOTOS.pop("thali", None)
FOOD_PHOTOS.pop("sweet", None)

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2Rs. family=Inter:wght@400;500;600;700;800;900&display=swap');
html, body, [class*="css"] {font-family: Inter, sans-serif;}
.stApp {background:#f7f7f7;}
.block-container {padding-top:1.2rem; padding-bottom:3rem; max-width:1240px;}
#MainMenu, footer {visibility:hidden;}
header[data-testid="stHeader"] {background:rgba(0,0,0,0);}
.hero {background:linear-gradient(115deg,#ff6b35 0%,#fc8019 55%,#ff9f43 100%);padding:28px 32px;border-radius:22px;color:white;margin-bottom:22px;box-shadow:0 10px 28px rgba(252,128,25,.18);}
.hero h1 {font-size:35px;font-weight:900;margin:0 0 6px 0;color:white;}
.hero p {font-size:15px;margin:0;color:#fff7f0;}
.eyebrow {font-size:12px;font-weight:800;letter-spacing:1.4px;text-transform:uppercase;opacity:.9;}
.section-title {font-size:24px;font-weight:850;color:#202124;margin:8px 0 3px;}
.muted {color:#777;font-size:13px;}
.food-card {background:white;border:1px solid #eee;border-radius:18px;padding:0 0 14px 0;overflow:hidden;box-shadow:0 3px 14px rgba(0,0,0,.045);height:100%;}
.food-card img {width:100%;height:165px;object-fit:cover;display:block;}
.food-card .pad {padding:13px 15px 0;}
.food-card h3 {font-size:17px;font-weight:800;margin:0 0 5px;color:#222;}
.price {font-size:17px;font-weight:800;color:#222;}
.pill {display:inline-block;background:#f0fff4;color:#16803c;border:1px solid #c8efd4;border-radius:6px;padding:2px 7px;font-size:11px;font-weight:700;}
.panel {background:white;border:1px solid #eee;border-radius:18px;padding:20px;margin:8px 0 16px;}
div.stButton > button {border-radius:10px;border:0;background:#fc8019;color:white;font-weight:750;min-height:42px;}
div.stButton > button:hover {background:#e96d0b;color:white;border:0;}
div[data-testid="stFormSubmitButton"] button {background:#fc8019;color:white;border-radius:10px;font-weight:750;}
div[data-testid="stMetric"] {background:white;border:1px solid #eee;padding:12px 15px;border-radius:14px;}
div[data-testid="stAlert"] {border-radius:12px;}
[data-testid="stSidebar"] {background:#fff;}
[data-testid="stSidebar"] .stRadio label {font-weight:650;}
hr {border-color:#eee;}
</style>
""", unsafe_allow_html=True)

def headers():
    return {"Authorization": f"Bearer {st.session_state.token}"} if st.session_state.token else {}

def api(method, path, body=None, params=None, auth=True):
    try:
        h = headers() if auth else {}
        r = requests.request(method, API + path, json=body, params=params, headers=h, timeout=25)
        try:
            data = r.json()
        except Exception:
            data = {"detail": r.text[:500]}
        if not r.ok:
            msg = data.get("detail", data) if isinstance(data, dict) else data
            st.error(f"{msg}")
            return None
        return data
    except requests.RequestException as e:
        st.error(f"Cannot reach Twiggy Genie backend. Make sure FastAPI is running. ({e})")
        return None

def dig(obj, keys):
    if isinstance(obj, dict):
        for k in keys:
            if k in obj and obj[k] not in (None, ""):
                return obj[k]
        for v in obj.values():
            found = dig(v, keys)
            if found not in (None, ""):
                return found
    elif isinstance(obj, list):
        for v in obj:
            found = dig(v, keys)
            if found not in (None, ""):
                return found
    return None

def as_list(data, keys):
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for k in keys:
            if isinstance(data.get(k), list):
                return data[k]
        for v in data.values():
            if isinstance(v, (dict, list)):
                found = as_list(v, keys)
                if found:
                    return found
    return []

def money(v):
    try:
        return f"{float(v):,.0f}" if float(v).is_integer() else f"{float(v):,.2f}"
    except Exception:
        return "Price unavailable"

def photo_for(name, explicit=None):
    if explicit and isinstance(explicit, str) and explicit.startswith(("http://", "https://")):
        return explicit
    n = str(name or "").lower()
    for word in ("dosa","idli","biryani","pizza","burger","noodles","rice","samosa","paneer","cake","salad"):
        if word in n:
            return FOOD_PHOTOS[word]
    return FOOD_PHOTOS["default"]

def val(obj, *keys, default=""):
    if not isinstance(obj, dict):
        return default
    for k in keys:
        if obj.get(k) is not None:
            return obj[k]
    return default

def clean_name(obj, fallback="Delicious food"):
    return str(val(obj, "name", "dish_name", "restaurant_name", "title", default=fallback))

def find_confirmation(obj):
    return dig(obj, ["confirmation_id", "confirmationId"])


def render_chat_response(content):
    raw = str(content or "")
    data = None

    decoder = json.JSONDecoder()
    for i, char in enumerate(raw):
        if char in "[{":
            try:
                data, _ = decoder.raw_decode(raw[i:])
                break
            except (ValueError, json.JSONDecodeError):
                continue

    def find_restaurants(obj):
        if isinstance(obj, list):
            if obj and all(isinstance(x, dict) for x in obj):
                if any(
                    any(k in x for k in ("cuisine", "restaurant_id", "rating"))
                    for x in obj
                ):
                    return obj

            for item in obj:
                found = find_restaurants(item)
                if found:
                    return found

        elif isinstance(obj, dict):
            for value in obj.values():
                found = find_restaurants(value)
                if found:
                    return found

        return []

    restaurants = find_restaurants(data) if data is not None else []

    if restaurants:
        st.markdown("### Restaurants found")
        st.caption(f"{len(restaurants)} restaurants available")

        for start_index in range(0, len(restaurants), 2):
            cols = st.columns(2)

            for offset, restaurant in enumerate(restaurants[start_index:start_index + 2]):
                with cols[offset]:
                    with st.container(border=True):
                        name = clean_name(restaurant, "Restaurant")
                        cuisine = val(restaurant, "cuisine", "category", default="Cuisine not specified")
                        city = val(restaurant, "city", default="")
                        rating = val(restaurant, "rating", "average_rating", default="N/A")
                        restaurant_id = val(restaurant, "restaurant_id", "id", default="")
                        hours = val(restaurant, "open_hours", "opening_hours", default="Hours unavailable")
                        is_open = val(restaurant, "is_open", default=None)
                        price_band = val(restaurant, "price_band", default=None)

                        st.image(photo_for(name), use_container_width=True)
                        st.markdown(f"#### {name}")
                        st.caption(f"{cuisine} | {city}")
                        st.markdown(f"**Rating:** {rating} / 5")

                        if is_open is not None:
                            if is_open in (1, True, "1", "true", "True"):
                                st.success("Currently open")
                            else:
                                st.warning("Currently closed")

                        st.caption(f"Opening hours: {hours}")

                        if price_band is not None:
                            st.caption(f"Price category: {'Rs. ' + str(price_band)}")

                        if restaurant_id:
                            st.code(f"Restaurant ID: {restaurant_id}", language=None)

        with st.expander("View original restaurant data"):
            st.code(raw, language="json")
        return

    # Render formatted menu responses as individual dish cards.
    if "MENU:" in raw and "Dish ID:" in raw:
        lines = raw.splitlines()
        restaurant_name = "Restaurant menu"
        restaurant_id = ""
        total_dishes = ""

        for line in lines:
            stripped = line.strip()
            if stripped.startswith("MENU:"):
                restaurant_name = stripped.replace("MENU:", "", 1).strip()
            elif stripped.startswith("Restaurant ID:"):
                restaurant_id = stripped.split(":", 1)[1].strip()
            elif stripped.startswith("TOTAL DISHES:"):
                total_dishes = stripped.split(":", 1)[1].strip()

        st.markdown(f"### Menu: {restaurant_name}")
        if restaurant_id:
            st.caption(f"Restaurant ID: {restaurant_id}")
        if total_dishes:
            st.caption(f"{total_dishes} dishes available")

        dish_blocks = re.split(r"\n(?=\s*\d+\. )", raw)

        for block in dish_blocks:
            name_match = re.search(r"^\s*\d+\.\s*(.+)", block, re.MULTILINE)
            id_match = re.search(r"Dish ID:\s*(\S+)", block)
            price_match = re.search(r"Price:.*?([0-9]+[.]?[0-9]*)", block)
            type_match = re.search(r"Type:\s*(.+)", block)
            jain_match = re.search(r"Jain-friendly:\s*(.+)", block)
            spice_match = re.search(r"Spice level:\s*([0-9]+/5)", block)
            prep_match = re.search(r"Preparation time:\s*([0-9]+\s*minutes)", block)
            allergen_match = re.search(r"Allergens:\s*(.+)", block)
            rating_match = re.search(r"Rating:\s*([0-9.]+)", block)

            if not name_match or not id_match:
                continue

            dish_name = name_match.group(1).strip()
            dish_id = id_match.group(1).strip()
            price = price_match.group(1) if price_match else "Unavailable"
            food_type = type_match.group(1).strip() if type_match else "Not specified"
            jain = jain_match.group(1).strip() if jain_match else "Not specified"
            spice = spice_match.group(1) if spice_match else "Not specified"
            prep = prep_match.group(1) if prep_match else "Not specified"
            allergens = allergen_match.group(1).strip() if allergen_match else "Not listed"
            rating = rating_match.group(1) if rating_match else "Not rated"

            with st.container(border=True):
                left, right = st.columns([1, 3])
                with left:
                    st.image(photo_for(dish_name), use_container_width=True)
                with right:
                    st.markdown(f"#### {dish_name}")
                    st.markdown(f"**Rs. {price}**")
                    st.caption(f"Dish ID: {dish_id} | Rating: {rating} / 5")
                    st.write(f"Food type: {food_type}")
                    st.write(f"Jain-friendly: {jain} | Spice: {spice}")
                    st.caption(f"Preparation: {prep}")
                    st.caption(f"Allergens: {allergens}")
                    st.info(f"To add this dish, ask Twiggy Genie: Add {dish_id} to my cart.")

        with st.expander("View original menu response"):
            st.text(raw)
        return

    # Structured order and tracking responses.
    if isinstance(data, dict) and any(
        key in data for key in ("order_id", "confirmation_id")
    ):
        with st.container(border=True):
            st.markdown("### Order information")

            order_id = val(data, "order_id", "id", default="")
            status = val(data, "status", default="")
            total = val(data, "total", "total_amount", default="")

            if order_id != "":
                st.write(f"**Order ID:** {order_id}")
            if status:
                if str(status).upper() == "CANCELLED":
                    st.warning(f"Status: {status}")
                else:
                    st.success(f"Status: {status}")
            if total != "":
                st.markdown(f"### Rs. {total}")

            items = data.get("items", [])
            if isinstance(items, list):
                for item in items:
                    if isinstance(item, dict):
                        st.write(
                            f"{val(item, 'name', default='Item')} "
                            f"x {val(item, 'quantity', default=1)}"
                        )

            with st.expander("View original order data"):
                st.code(raw, language="json")
        return

    st.markdown(raw)


def show_header():
    st.markdown('<div class="hero"><div class="eyebrow">GOOD FOOD. GOOD MOOD.</div><h1>CravingsRs.  Sorted. </h1><p>Discover your favourites, order with confidence, and enjoy every bite.</p></div>', unsafe_allow_html=True)

def change_page(page):
    st.session_state.nav = page


# ---------------- SIDEBAR ----------------
with st.sidebar:
    st.markdown("##  Twiggy Genie")
    st.caption("Your food, your way.")
    pages = ["Home", "Restaurants", "My Cart", "Checkout", "My Orders"]
    current = st.radio("Explore", pages, key="nav")
    st.divider()
    if st.session_state.token:
        p = st.session_state.profile
        st.success("You're signed in")
        st.write(f"**{p.get('city','Your city')}**")
        st.caption(f"{str(p.get('diet','')).title()}  Budget {money(p.get('budget',500))}")
        if st.button("Change profile / Sign out", width='stretch'):
            for k in ("token","profile","restaurants","menu","selected_restaurant","preview","last_order"):
                st.session_state[k] = "" if k == "token" else ({} if k in ("profile","selected_restaurant") else ([] if k in ("restaurants","menu") else None))
            st.rerun()
    else:
        st.info("Create your profile to start ordering.")

show_header()

# ---------------- HOME ----------------
if current == "Home":
    st.markdown('<div class="section-title">Food that makes your day </div><div class="muted">A few quick steps and your next favourite meal is on its way.</div>', unsafe_allow_html=True)
    c1,c2,c3 = st.columns(3)
    with c1: st.markdown("###  Discover"); st.caption("Explore restaurants and menus around you.")
    with c2: st.markdown("###  Your preferences"); st.caption("Respect your food choices and budget.")
    with c3: st.markdown("###  Easy ordering"); st.caption("Review your cart before confirming.")
    if not st.session_state.token:
        st.markdown("### Create your food profile")
        with st.form("profile_form"):
            a,b = st.columns(2)
            with a:
                diet = st.selectbox("Food preference", ["veg","jain","eggetarian","nonveg"], format_func=lambda x:x.title())
                city = st.text_input("Your city", "Bengaluru")
                budget = st.number_input("Your budget ()", min_value=1, value=500, step=50)
            with b:
                allergens = st.multiselect("Allergies to avoid", ["peanut","milk","dairy","gluten","soy","tree_nut","egg","shellfish"])
                address = st.text_input("Delivery address (optional)")
                st.caption("Your preferences help filter suitable food.")
            submitted = st.form_submit_button("Start exploring", width='stretch')
        if submitted:
            result = api("POST","/api/eval/token",{"diet":diet,"allergens":allergens,"city":city.strip(),"budget":budget,"address":address.strip()},auth=False)
            if result:
                token = dig(result, ["token","access_token"])
                if token:
                    st.session_state.token = token
                    st.session_state.profile = {"diet":diet,"allergens":allergens,"city":city.strip(),"budget":budget,"address":address.strip()}
                    st.success("Your profile is ready. Let's find something delicious!")
                    st.rerun()
                else:
                    st.error("Profile response did not include a sign-in token. Please share the message shown by the app.")
    else:
        st.markdown('<div class="panel"><h3>Welcome back! </h3><p class="muted">Your profile is ready. Head to Restaurants to discover your next meal.</p></div>',unsafe_allow_html=True)
        st.button("Explore restaurants", width='stretch',
                  on_click=change_page, args=("Restaurants",))

# ---------------- RESTAURANTS ----------------
elif current == "Restaurants":
    if not st.session_state.token:
        st.warning("Create your profile on Home first.")
    else:
        st.markdown('<div class="section-title">Restaurants near your cravings</div><div class="muted">Find a place and explore its menu.</div>',unsafe_allow_html=True)
        with st.form("search_form"):
            x,y = st.columns([2,1])
            cuisine = x.text_input("Cuisine (optional)", placeholder="e.g. South Indian")
            max_price = y.number_input("Maximum dish price ()", min_value=0, value=0, step=50, help="0 means no price filter")
            go = st.form_submit_button(" Find restaurants",width='stretch')
        if go:
            prof=st.session_state.profile
            payload={"city":prof.get("city","Bengaluru"),"diet":prof.get("diet","veg"),"cuisine":cuisine.strip() or None,"max_price":max_price or None}
            result=api("POST","/api/restaurants/search",payload)
            if result is not None:
                st.session_state.restaurants=as_list(result,["restaurants","results","items"])
                st.session_state.selected_restaurant={}
                st.session_state.menu=[]
                if not st.session_state.restaurants:
                    st.info("No restaurants found. Try a different cuisine or remove the price filter.")
        restaurants=st.session_state.restaurants
        if restaurants:
            st.caption(f"{len(restaurants)} places to explore")
            for start in range(0,len(restaurants),2):
                cols=st.columns(2)
                for col,rest in zip(cols,restaurants[start:start+2]):
                    name=clean_name(rest,"Restaurant")
                    rid=val(rest,"id","restaurant_id")
                    with col:
                        st.markdown(f'<div class="food-card"><img src="{photo_for(name,val(rest,"image_url","image"))}"><div class="pad"><h3>{name}</h3><div class="muted">{val(rest,"cuisine","category",default="Popular food")}   {val(rest,"rating",default="New")}</div><p class="muted">{val(rest,"description",default="Freshly prepared favourites.")}</p></div></div>',unsafe_allow_html=True)
                        if st.button("View menu",key=f"restaurant_{rid}",width='stretch'):
                            menu_result=api("GET",f"/api/restaurants/{quote(str(rid),safe='')}/menu")
                            if menu_result is not None:
                                st.session_state.selected_restaurant=rest
                                st.session_state.menu=as_list(menu_result,["dishes","menu","items","results"])
                                st.rerun()
        if st.session_state.menu:
            st.divider()
            rn=clean_name(st.session_state.selected_restaurant,"Restaurant")
            st.markdown(f'<div class="section-title">Menu  {rn}</div>',unsafe_allow_html=True)
            for start in range(0,len(st.session_state.menu),2):
                cols=st.columns(2)
                for col,dish in zip(cols,st.session_state.menu[start:start+2]):
                    name=clean_name(dish)
                    did=val(dish,"id","dish_id")
                    price=val(dish,"price","display_price",default=0)
                    veg=str(val(dish,"veg_type","diet","type",default="")).lower()
                    with col:
                        st.markdown(f'<div class="food-card"><img src="{photo_for(name,val(dish,"image_url","image"))}"><div class="pad"><h3>{name}</h3><div class="price">{money(price)}</div><div class="muted">{(" Vegetarian" if veg in ("veg","vegetarian") else " "+veg.title()) if veg else "Chefs selection"}   {val(dish,"rating",default="4.2")}</div><p class="muted">{val(dish,"description",default="Made fresh and served with care.")}</p></div></div>',unsafe_allow_html=True)
                        q=st.number_input("Quantity",1,20,1,key=f"qty_{did}")
                        if st.button(" Add to cart",key=f"add_{did}",width='stretch'):
                            result=api("POST","/api/cart/items",{"dish_id":str(did),"quantity":int(q)})
                            if result is not None: st.success(f"{name} added to your cart.")
# ---------------- CART ----------------
elif current == "My Cart":
    if not st.session_state.token: st.warning("Create your profile on Home first.")
    else:
        st.markdown('<div class="section-title">Your cart </div><div class="muted">A little happiness, ready for checkout.</div>',unsafe_allow_html=True)
        cart=api("GET","/api/cart")
        if cart:
            items=as_list(cart,["items","cart_items","dishes"])
            if items:
                total=0
                for item in items:
                    name=clean_name(item)
                    qty=val(item,"quantity","qty",default=1)
                    price=val(item,"price","unit_price",default=0)
                    line=val(item,"subtotal","total","item_total",default=None)
                    try: total += float(line if line is not None else price)*int(qty)
                    except Exception: pass
                    a,b,c=st.columns([1,4,1])
                    with a: st.image(photo_for(name,val(item,"image_url","image")),width='stretch')
                    with b:
                        st.markdown(f"**{name}**")
                        st.caption(f"{qty}  {money(price)}")
                    with c: st.markdown(f"**{money(line if line is not None else float(price or 0)*int(qty))}**")
                    st.divider()
                server_total=dig(cart,["total","grand_total","total_amount","amount"])
                st.markdown(f"### Total: {money(server_total if server_total is not None else total)}")
                st.button("Proceed to checkout", width='stretch',
                          on_click=change_page, args=("Checkout",))
            else:
                st.info("Your cart is empty. Explore restaurants and add a dish you love.")
        else:
            st.info("Your cart is empty or could not be loaded.")

# ---------------- CHECKOUT ----------------
elif current == "Checkout":
    if not st.session_state.token: st.warning("Create your profile on Home first.")
    else:
        st.markdown('<div class="section-title">Checkout</div><div class="muted">One last look before your order is placed.</div>',unsafe_allow_html=True)
        cart=api("GET","/api/cart")
        items=as_list(cart,["items","cart_items","dishes"]) if cart else []
        if items:
            for item in items:
                name=clean_name(item)
                qty=val(item,"quantity","qty",default=1)
                price=val(item,"price","unit_price",default=0)
                st.markdown(f"**{name}**    {qty}  {money(price)}")
            total=dig(cart,["total","grand_total","total_amount","amount"])
            if total is not None: st.markdown(f"### Payable amount: {money(total)}")
            if st.button("Review order",width='stretch'):
                result=api("POST","/api/orders/preview")
                if result is not None: st.session_state.preview=result
            preview=st.session_state.preview
            if preview:
                st.success("Order summary is ready")
                pitems=as_list(preview,["items","cart_items","dishes"])
                if pitems:
                    st.markdown("#### Order summary")
                    for item in pitems:
                        st.write(f" {clean_name(item)}  {val(item,'quantity','qty',default=1)}  {money(val(item,'subtotal','total','price',default=0))}")
                ptotal=dig(preview,["grand_total","total_amount","total","amount"])
                if ptotal is not None: st.markdown(f"### Total: {money(ptotal)}")
                cid=find_confirmation(preview)
                if cid:
                    st.info("Please confirm only if the items and total above are correct.")
                    if st.button("Confirm and place order",type="primary",width='stretch'):
                        placed=api("POST","/api/orders/place",params={"confirmation_id":cid})
                        if placed is not None:
                            st.session_state.last_order=placed
                            st.session_state.preview=None
                            st.success("Your order has been placed!")
                            st.rerun()
                else:
                    st.warning("The order preview did not return a confirmation. Please refresh the preview.")
        else:
            st.info("Your cart is empty. Add food before checkout.")

# ---------------- ORDERS ----------------
elif current == "My Orders":
    if not st.session_state.token: st.warning("Create your profile on Home first.")
    else:
        st.markdown('<div class="section-title">Your orders </div><div class="muted">Track an order or cancel it if plans change.</div>',unsafe_allow_html=True)
        if st.session_state.last_order:
            status=dig(st.session_state.last_order,["status"])
            st.success(f"Latest order update: {str(status).replace('_',' ').title() if status else 'Order placed'}")
        oid=st.number_input("Order number",min_value=1,step=1,value=1)
        if st.button("Track order",width='stretch'):
            result=api("GET",f"/api/orders/{int(oid)}/track")
            if result is not None:
                st.session_state["tracked_order"]=result
        tracked=st.session_state.get("tracked_order")
        if tracked:
            status=dig(tracked,["status"])
            total=dig(tracked,["total","total_amount","amount"])
            st.markdown('<div class="panel">',unsafe_allow_html=True)
            st.markdown(f"### Order status: {str(status).replace('_',' ').title() if status else 'Update available'}")
            if total is not None: st.markdown(f"**Order total:** {money(total)}")
            st.caption("Order details are shown without internal system identifiers.")
            st.markdown('</div>',unsafe_allow_html=True)
            if st.button("Cancel this order",width='stretch'):
                st.session_state["confirm_cancel"]=int(oid)
            if st.session_state.get("confirm_cancel")==int(oid):
                st.warning("Are you sure you want to cancel this orderRs. ")
                if st.button("Yes, cancel order",key="really_cancel"):
                    result=api("POST",f"/api/orders/{int(oid)}/cancel")
                    if result is not None:
                        st.success("Cancellation request completed.")
                        st.session_state["tracked_order"]=result
                        st.session_state["confirm_cancel"]=None
                        st.rerun()

st.markdown("<hr><div style='text-align:center;color:#999;font-size:12px'>Made with  by Twiggy Genie  Good food, delivered with care</div>",unsafe_allow_html=True)


# ============================================================
# TWIGGY GENIE - WEBSITE AI CHAT
# ============================================================

from web_chat import chat_turn

st.markdown("---")
st.markdown("## Twiggy Genie AI Assistant")
st.caption("Ask me to find restaurants, explore menus, manage your cart, or track your orders.")

if not st.session_state.token:
    st.info("Create your food profile on the Home page to start chatting with Twiggy Genie.")
else:
    st.session_state.setdefault("chat_history", [])
    st.session_state.setdefault("agent_messages", [])

    for chat_item in st.session_state.chat_history:
        with st.chat_message(chat_item["role"]):
            if chat_item["role"] == "assistant":
                render_chat_response(chat_item["content"])
            else:
                st.markdown(chat_item["content"])

    user_message = st.chat_input(
        "What would you like to eat today?",
        key="twiggy_chat_input"
    )

    if user_message:
        st.session_state.chat_history.append({
            "role": "user",
            "content": user_message
        })

        with st.chat_message("user"):
            st.markdown(user_message)

        with st.chat_message("assistant"):
            with st.spinner("Twiggy Genie is thinking..."):
                agent_state = {
                    "agent_messages": st.session_state.agent_messages,
                    "pending_confirmation_id": st.session_state.get("pending_confirmation_id"),
                    "last_order_id": st.session_state.get("last_order_id"),
                    "latest_preview": st.session_state.get("latest_preview"),
                    "last_menu_dishes": st.session_state.get("last_menu_dishes", []),
                    "last_restaurant": st.session_state.get("last_restaurant"),
                    "mcp_process": st.session_state.get("mcp_process"),
                    "mcp_port": st.session_state.get("mcp_port")
                }

                answer = chat_turn(
                    user_message,
                    st.session_state.token,
                    agent_state
                )

                st.session_state.agent_messages = agent_state.get("agent_messages", [])
                st.session_state.pending_confirmation_id = agent_state.get("pending_confirmation_id")
                st.session_state.last_order_id = agent_state.get("last_order_id")
                st.session_state.latest_preview = agent_state.get("latest_preview")
                st.session_state.last_menu_dishes = agent_state.get("last_menu_dishes", [])
                st.session_state.last_restaurant = agent_state.get("last_restaurant")
                st.session_state.mcp_process = agent_state.get("mcp_process")
                st.session_state.mcp_port = agent_state.get("mcp_port")

                render_chat_response(answer)

        st.session_state.chat_history.append({
            "role": "assistant",
            "content": answer
        })
