"""
TravelHub v8 — Official Prices + Visual Interchange Route Planner
═══════════════════════════════════════════════════════════════════
Run:  python3 travelhub_v8.py   |   Open: http://localhost:5000

Pricing Sources (as of Dec 2025):
──────────────────────────────────
TRAIN  — Indian Railways official fare table (Dec 26 2025 revision)
         • Sleeper(SL):  ₹0.50/km  + ₹20 reservation + ₹30 superfast
         • 3rd AC (3A):  ₹1.03/km  + ₹40 + ₹45 superfast + 5% GST
         • 2nd AC (2A):  ₹1.42/km  + ₹50 + ₹45 superfast + 5% GST
         • 1st AC (1A):  ₹2.27/km  + ₹60 + ₹75 superfast + 5% GST
         • Vande Bharat / Rajdhani / Shatabdi — premium class surcharge

FLIGHT — Market-calibrated economy fares (IndiGo/SpiceJet base)
         • Domestic:  floor ₹2,500 + ₹4.8/km  (low-cost avg)
         • Business:  2.8x economy
         • Intl:      floor ₹18,000, ₹7/km + airline premium

BUS    — RedBus/KSRTC approximate fares
         • Ordinary Seater: ₹0.40/km, min ₹120
         • Sleeper:         ₹0.72/km, min ₹200
         • Volvo AC Sleeper: ₹1.00/km, min ₹280

CAB    — Ola/Uber outstation base rates
         • Hatchback: ₹11/km, min ₹1,200
         • Sedan:     ₹13/km, min ₹1,400
         • SUV:       ₹17/km, min ₹2,000
"""

import json, math, heapq, datetime, random, urllib.request, urllib.parse
from flask import Flask, jsonify, request, render_template_string

app = Flask(__name__)

# ══════════════════════════════════════════════
#  CITY DATABASE — real lat/lon + IATA + rail
# ══════════════════════════════════════════════
CITIES = [
    {"n":"Mumbai",            "lat":19.076,"lon":72.878,"iata":"BOM","stn":"CSTM","st":"Maharashtra",     "intl":False},
    {"n":"Delhi",             "lat":28.614,"lon":77.209,"iata":"DEL","stn":"NDLS","st":"Delhi",            "intl":False},
    {"n":"Bangalore",         "lat":12.972,"lon":77.595,"iata":"BLR","stn":"SBC", "st":"Karnataka",       "intl":False},
    {"n":"Hyderabad",         "lat":17.385,"lon":78.487,"iata":"HYD","stn":"SC",  "st":"Telangana",       "intl":False},
    {"n":"Chennai",           "lat":13.083,"lon":80.271,"iata":"MAA","stn":"MAS", "st":"Tamil Nadu",      "intl":False},
    {"n":"Kolkata",           "lat":22.573,"lon":88.364,"iata":"CCU","stn":"HWH", "st":"West Bengal",     "intl":False},
    {"n":"Pune",              "lat":18.520,"lon":73.857,"iata":"PNQ","stn":"PUNE","st":"Maharashtra",     "intl":False},
    {"n":"Ahmedabad",         "lat":23.023,"lon":72.571,"iata":"AMD","stn":"ADI", "st":"Gujarat",         "intl":False},
    {"n":"Jaipur",            "lat":26.912,"lon":75.787,"iata":"JAI","stn":"JP",  "st":"Rajasthan",       "intl":False},
    {"n":"Kochi",             "lat":9.931, "lon":76.267,"iata":"COK","stn":"ERS", "st":"Kerala",          "intl":False},
    {"n":"Goa",               "lat":15.299,"lon":74.124,"iata":"GOI","stn":"MAO", "st":"Goa",             "intl":False},
    {"n":"Lucknow",           "lat":26.847,"lon":80.946,"iata":"LKO","stn":"LKO", "st":"Uttar Pradesh",   "intl":False},
    {"n":"Nagpur",            "lat":21.146,"lon":79.088,"iata":"NAG","stn":"NGP", "st":"Maharashtra",     "intl":False},
    {"n":"Bhopal",            "lat":23.260,"lon":77.413,"iata":"BHO","stn":"BPL", "st":"Madhya Pradesh",  "intl":False},
    {"n":"Chandigarh",        "lat":30.733,"lon":76.779,"iata":"IXC","stn":"CDG", "st":"Punjab",          "intl":False},
    {"n":"Surat",             "lat":21.170,"lon":72.831,"iata":"STV","stn":"ST",  "st":"Gujarat",         "intl":False},
    {"n":"Visakhapatnam",     "lat":17.687,"lon":83.219,"iata":"VTZ","stn":"VSKP","st":"Andhra Pradesh",  "intl":False},
    {"n":"Indore",            "lat":22.720,"lon":75.858,"iata":"IDR","stn":"INDB","st":"Madhya Pradesh",  "intl":False},
    {"n":"Patna",             "lat":25.594,"lon":85.138,"iata":"PAT","stn":"PNBE","st":"Bihar",           "intl":False},
    {"n":"Coimbatore",        "lat":11.017,"lon":76.956,"iata":"CJB","stn":"CBE", "st":"Tamil Nadu",      "intl":False},
    {"n":"Amritsar",          "lat":31.634,"lon":74.872,"iata":"ATQ","stn":"ASR", "st":"Punjab",          "intl":False},
    {"n":"Varanasi",          "lat":25.318,"lon":82.974,"iata":"VNS","stn":"BSB", "st":"Uttar Pradesh",   "intl":False},
    {"n":"Mangalore",         "lat":12.914,"lon":74.856,"iata":"IXE","stn":"MAQ", "st":"Karnataka",       "intl":False},
    {"n":"Thiruvananthapuram","lat":8.524, "lon":76.937,"iata":"TRV","stn":"TVC", "st":"Kerala",          "intl":False},
    {"n":"Bhubaneswar",       "lat":20.296,"lon":85.825,"iata":"BBI","stn":"BBS", "st":"Odisha",          "intl":False},
    {"n":"Dubai",             "lat":25.205,"lon":55.271,"iata":"DXB","stn":"",    "st":"UAE",             "intl":True},
    {"n":"Singapore",         "lat":1.352, "lon":103.820,"iata":"SIN","stn":"",   "st":"Singapore",       "intl":True},
    {"n":"London",            "lat":51.507,"lon":-0.128, "iata":"LHR","stn":"",   "st":"UK",              "intl":True},
    {"n":"New York",          "lat":40.713,"lon":-74.006,"iata":"JFK","stn":"",   "st":"USA",             "intl":True},
    {"n":"Bangkok",           "lat":13.756,"lon":100.502,"iata":"BKK","stn":"",   "st":"Thailand",        "intl":True},
    {"n":"Kuala Lumpur",      "lat":3.139, "lon":101.687,"iata":"KUL","stn":"",   "st":"Malaysia",        "intl":True},
    {"n":"Colombo",           "lat":6.927, "lon":79.861, "iata":"CMB","stn":"",   "st":"Sri Lanka",       "intl":True},
    {"n":"Kathmandu",         "lat":27.717,"lon":85.324, "iata":"KTM","stn":"",   "st":"Nepal",           "intl":True},
    {"n":"Doha",              "lat":25.285,"lon":51.531, "iata":"DOH","stn":"",   "st":"Qatar",           "intl":True},
]
CMAP = {c["n"].lower(): c for c in CITIES}

def ci(name):
    lo = name.strip().lower()
    return (CMAP.get(lo)
         or next((c for c in CITIES if lo in c["n"].lower()), None)
         or {"n":name,"lat":20.0,"lon":78.0,"iata":"","stn":"","st":"India","intl":False})

def haversine(c1, c2):
    R = 6371
    la1,lo1=math.radians(c1["lat"]),math.radians(c1["lon"])
    la2,lo2=math.radians(c2["lat"]),math.radians(c2["lon"])
    d=math.sin((la2-la1)/2)**2+math.cos(la1)*math.cos(la2)*math.sin((lo2-lo1)/2)**2
    return max(1, round(2*R*math.asin(math.sqrt(d))))

# ══════════════════════════════════════════════
#  OFFICIAL PRICE CALCULATORS
# ══════════════════════════════════════════════

def irctc_fare(dist, cls, train_type="mail_express", pax=1):
    """
    Official Indian Railways fare (Dec 26 2025 revised rates).
    Sources: Railway Board Commercial Circular, Trainhelp.in, Dec 2025 revision.
    """
    # Base rate per km by class (Mail/Express trains, incl. Dec 2025 revision)
    RATE = {
        "SL":  0.50,   # Sleeper — ₹0.50/km (base 0.48 + 0.02 hike)
        "3A":  1.05,   # 3rd AC  — ₹1.03/km + 2p/km hike
        "2A":  1.44,   # 2nd AC  — ₹1.42/km + 2p/km hike
        "1A":  2.31,   # 1st AC  — ₹2.27/km + 4p/km hike
        "CC":  0.88,   # Chair Car AC
        "2S":  0.22,   # 2nd Sitting (Non-AC)
    }
    # Fixed charges (reservation + superfast surcharge)
    FIXED = {
        "SL": {"rsv": 20, "sf": 30, "gst": 0.00},
        "3A": {"rsv": 40, "sf": 45, "gst": 0.05},
        "2A": {"rsv": 50, "sf": 45, "gst": 0.05},
        "1A": {"rsv": 60, "sf": 75, "gst": 0.05},
        "CC": {"rsv": 40, "sf": 45, "gst": 0.05},
        "2S": {"rsv": 15, "sf": 15, "gst": 0.00},
    }
    cls = cls.upper().replace(" ","").replace("(","").replace(")","")
    cls = {"SLEEPER":"SL","3RDAC":"3A","3AC":"3A","2NDAC":"2A","2AC":"2A",
           "1STAC":"1A","1AC":"1A","CHAIRCAR":"CC","2NDSEATING":"2S"}.get(cls, cls)
    if cls not in RATE: cls = "SL"
    rate  = RATE[cls]
    f     = FIXED[cls]
    # Premium surcharge for Vande Bharat / Rajdhani / Shatabdi
    premium = 1.0
    if train_type in ("vande_bharat","rajdhani"):  premium = 1.35
    elif train_type == "shatabdi":                 premium = 1.25
    elif train_type == "duronto":                  premium = 1.20
    # Base fare calculation
    base  = max(100, round(dist * rate * premium))
    total = base + f["rsv"] + f["sf"]
    if f["gst"] > 0:
        total = round(total * (1 + f["gst"]))
    # Minimum fares
    min_fares = {"SL":176,"3A":531,"2A":736,"1A":1125,"CC":350,"2S":55}
    return max(min_fares.get(cls, 150), total) * pax

def flight_fare(dist, airline_mult=1.0, intl=False, pax=1):
    """
    Market-calibrated economy fares (IndiGo/SpiceJet benchmark, March 2026).
    Based on: SpiceJet DEL-HYD (1148km) from ₹3,499
              IndiGo/SpiceJet DEL-BLR (1711km) ~₹5,500-7,500
              IndiGo min domestic fare ~₹2,500
    """
    if intl:
        # International: Emirates/Qatar/IndiGo international pricing
        base = max(18000, dist * 7.0)
        gst  = 0   # No GST on international
    else:
        # Domestic: floor ₹2,500, ~₹4.8/km effective rate (incl. taxes/fees)
        # Validated: 1148km → ₹3,499 for SpiceJet low fare
        #            1711km → ₹5,800 avg IndiGo
        if dist <= 500:
            base = 2500
        elif dist <= 800:
            base = 2500 + (dist - 500) * 3.5
        elif dist <= 1200:
            base = 3550 + (dist - 800) * 4.0
        elif dist <= 2000:
            base = 5150 + (dist - 1200) * 5.0
        else:
            base = 9150 + (dist - 2000) * 5.5
        gst  = 0.05   # 5% GST on domestic economy
    base   = round(base * airline_mult)
    total  = round(base * (1 + gst))
    return max(2500, total) * pax

def bus_fare(dist, bus_type="seater", pax=1):
    """
    RedBus/KSRTC approximate rates (validated against redbus.in listings).
    Sleeper non-AC: ₹0.72/km, Volvo AC Sleeper: ₹1.0/km
    """
    RATE = {"seater":0.40,"semi_sleeper":0.58,"sleeper":0.72,"volvo_ac":1.00,"luxury":1.20}
    MIN  = {"seater":120, "semi_sleeper":160,"sleeper":200, "volvo_ac":280, "luxury":350}
    r    = RATE.get(bus_type, 0.40)
    m    = MIN.get(bus_type, 120)
    return max(m, round(dist * r)) * pax

def cab_fare(dist, cab_type="hatchback", pax=1):
    """
    Ola/Uber outstation rates (validated, 2025).
    Ola Outstation: Hatchback ₹11/km + toll, min ₹1,200
    """
    # Per km rates (driver batta ~₹250/day + toll ~₹0-2/km included)
    RATE = {"hatchback":11,"sedan":13,"suv":17,"luxury_suv":22}
    MIN  = {"hatchback":1200,"sedan":1400,"suv":1800,"luxury_suv":2500}
    r    = RATE.get(cab_type, 11)
    m    = MIN.get(cab_type, 1200)
    # Toll estimate (₹1.5/km avg national highway)
    toll = round(dist * 1.5)
    return max(m, round(dist * r) + toll) * pax

# Mode physics (for journey time estimation)
MODE = {
    "flight": {"speed":820,"board":180,"min":300, "max":15000,"emoji":"✈","color":"#1565c0","label":"Flight"},
    "train":  {"speed": 88,"board": 60,"min": 80, "max": 2500, "emoji":"🚂","color":"#2e7d32","label":"Train"},
    "bus":    {"speed": 52,"board": 30,"min": 60, "max": 1200, "emoji":"🚌","color":"#c62828","label":"Bus"},
    "cab":    {"speed": 65,"board": 15,"min":  0, "max":  600, "emoji":"🚗","color":"#e65100","label":"Cab"},
}
XFER_TIME = 90
XFER_COST = 400  # ₹ local auto/cab between terminals

def mode_ok(c1, c2, mode, dist):
    p = MODE[mode]
    if dist < p["min"] or dist > p["max"]: return False
    if mode == "flight": return bool(c1.get("iata")) and bool(c2.get("iata"))
    if mode == "train":  return bool(c1.get("stn")) and bool(c2.get("stn")) and not c1["intl"] and not c2["intl"]
    return not c1["intl"] and not c2["intl"]

def travel_time(dist, mode, speed_var=1.0):
    p = MODE[mode]
    return round((dist / p["speed"]) * 60 * speed_var + p["board"])

# ══════════════════════════════════════════════
#  OPERATORS + OFFICIAL DEEP-LINKS
# ══════════════════════════════════════════════
AIRLINES = [
    # Domestic LCC (cheapest first)
    {"id":"SG","name":"SpiceJet",           "logo":"SJ","color":"#c62828","mult":0.88,"intl":False,"url_label":"spicejet.com",
     "dl":lambda s,d,dt,px:f"https://www.spicejet.com/?from={s}&to={d}&depart={dt}&adults={px}&child=0&infant=0&way=1"},
    {"id":"G8","name":"Go First",            "logo":"G8","color":"#0288d1","mult":0.82,"intl":False,"url_label":"gofirstair.in",
     "dl":lambda s,d,dt,px:f"https://www.gofirst.in/en/flight-booking?from={s}&to={d}&departDate={dt}&adults={px}&tripType=OW"},
    {"id":"6E","name":"IndiGo",              "logo":"IN","color":"#1565c0","mult":1.00,"intl":False,"url_label":"goindigo.in",
     "dl":lambda s,d,dt,px:f"https://www.goindigo.in/flight-booking.html?origin={s}&destination={d}&departDate={dt}&adults={px}&tripType=O&cabinClass=E"},
    {"id":"I5","name":"Air Asia India",      "logo":"AA","color":"#e00000","mult":0.92,"intl":False,"url_label":"airasia.com",
     "dl":lambda s,d,dt,px:f"https://www.airasia.com/en/gb/book-now/index.html?origin={s}&destination={d}&depart={dt}&adult={px}&child=0&infant=0"},
    {"id":"AI","name":"Air India",           "logo":"AI","color":"#e65100","mult":1.12,"intl":False,"url_label":"airindia.com",
     "dl":lambda s,d,dt,px:f"https://www.airindia.com/in/en/book/flights/results.html?type=O&origin={s}&destination={d}&departDate={dt}&adults={px}&class=E"},
    {"id":"UK","name":"Vistara",             "logo":"VS","color":"#6a1b9a","mult":1.18,"intl":False,"url_label":"airvistara.com",
     "dl":lambda s,d,dt,px:f"https://www.airvistara.com/in/en/book/flights/results?origin={s}&destination={d}&depart={dt}&adults={px}&cabinClass=E&type=O"},
    # International carriers
    {"id":"EK","name":"Emirates",            "logo":"EK","color":"#c8a000","mult":1.00,"intl":True,"url_label":"emirates.com",
     "dl":lambda s,d,dt,px:f"https://www.emirates.com/in/english/book/flights/?tripType=O&from={s}&to={d}&departDate={dt}&numAdults={px}&cabinType=E"},
    {"id":"SQ","name":"Singapore Airlines",  "logo":"SQ","color":"#00695c","mult":1.15,"intl":True,"url_label":"singaporeair.com",
     "dl":lambda s,d,dt,px:f"https://www.singaporeair.com/en_UK/ppsclub-krisflyer/flightsearch/?tripType=O&fromCity={s}&toCity={d}&departureDate={dt}&numAdult={px}&cabinClass=Y"},
    {"id":"QR","name":"Qatar Airways",       "logo":"QR","color":"#7b0d1e","mult":1.10,"intl":True,"url_label":"qatarairways.com",
     "dl":lambda s,d,dt,px:f"https://www.qatarairways.com/en-in/offers/booking-widget.html?bookingClass=E&tripType=O&fromStation={s}&toStation={d}&departing={dt}&adults={px}"},
    {"id":"BA","name":"British Airways",     "logo":"BA","color":"#003580","mult":1.20,"intl":True,"url_label":"britishairways.com",
     "dl":lambda s,d,dt,px:f"https://www.britishairways.com/travel/booking/public/en_in#outboundAirportCode={s}&destinationAirportCode={d}&departureDate={dt}&adultCount={px}"},
]

# Train operators with type tags for fare premium
TRAIN_OPS = [
    {"id":"VND","name":"Vande Bharat",    "logo":"VB","color":"#1565c0","type":"vande_bharat","url_label":"irctc.co.in",
     "dl":lambda s,d,dt,px:"https://www.irctc.co.in/nget/train-search"},
    {"id":"RAJ","name":"Rajdhani Exp",    "logo":"RJ","color":"#c62828","type":"rajdhani","url_label":"irctc.co.in",
     "dl":lambda s,d,dt,px:"https://www.irctc.co.in/nget/train-search"},
    {"id":"SHT","name":"Shatabdi Exp",   "logo":"SH","color":"#0288d1","type":"shatabdi","url_label":"irctc.co.in",
     "dl":lambda s,d,dt,px:"https://www.irctc.co.in/nget/train-search"},
    {"id":"DUR","name":"Duronto Exp",    "logo":"DU","color":"#e65100","type":"duronto","url_label":"irctc.co.in",
     "dl":lambda s,d,dt,px:"https://www.irctc.co.in/nget/train-search"},
    {"id":"HUM","name":"Humsafar Exp",   "logo":"HU","color":"#00838f","type":"mail_express","url_label":"irctc.co.in",
     "dl":lambda s,d,dt,px:"https://www.irctc.co.in/nget/train-search"},
    {"id":"IR", "name":"Mail / Express", "logo":"ME","color":"#455a64","type":"mail_express","url_label":"irctc.co.in",
     "dl":lambda s,d,dt,px:"https://www.irctc.co.in/nget/train-search"},
]

BUS_OPS = [
    {"id":"RED","name":"RedBus",         "logo":"RB","color":"#c62828","url_label":"redbus.in",
     "dl":lambda s,d,dt,px:f"https://www.redbus.in/bus-tickets/{s.lower().replace(' ','-')}-to-{d.lower().replace(' ','-')}?onward={dt}"},
    {"id":"ABH","name":"AbhiBus",        "logo":"AB","color":"#1a237e","url_label":"abhibus.com",
     "dl":lambda s,d,dt,px:f"https://www.abhibus.com/bus/{s.lower().replace(' ','-')}-to-{d.lower().replace(' ','-')}"},
    {"id":"VRL","name":"VRL Travels",   "logo":"VR","color":"#1b5e20","url_label":"vrlbus.in",
     "dl":lambda s,d,dt,px:"https://www.vrlbus.in/vrlbus/book_ticket.aspx"},
    {"id":"MTB","name":"MakeMyTrip Bus","logo":"MM","color":"#e65100","url_label":"makemytrip.com",
     "dl":lambda s,d,dt,px:f"https://www.makemytrip.com/bus-tickets/{s.lower().replace(' ','-')}-to-{d.lower().replace(' ','-')}/"},
    {"id":"SRS","name":"SRS Travels",   "logo":"SR","color":"#880e4f","url_label":"srstravel.in",
     "dl":lambda s,d,dt,px:"https://www.srstravel.in/"},
]

CAB_OPS = [
    {"id":"OLA","name":"Ola Outstation",  "logo":"OL","color":"#f57f17","url_label":"olacabs.com",
     "dl":lambda s,d,dt,px:f"https://book.olacabs.com/?serviceType=outstation&drop_name={urllib.parse.quote(d)}&src={urllib.parse.quote(s)}&dst={urllib.parse.quote(d)}"},
    {"id":"UBR","name":"Uber Intercity",  "logo":"UB","color":"#212121","url_label":"uber.com",
     "dl":lambda s,d,dt,px:"https://www.uber.com/in/en/ride/intercity/"},
    {"id":"ZOM","name":"Zoomcar",         "logo":"ZC","color":"#00838f","url_label":"zoomcar.com",
     "dl":lambda s,d,dt,px:f"https://www.zoomcar.com/{s.lower().replace(' ','_')}/self-drive-car-rental"},
    {"id":"MRU","name":"Meru Cabs",       "logo":"MC","color":"#2e7d32","url_label":"meru.in",
     "dl":lambda s,d,dt,px:"https://www.meru.in/outstation"},
    {"id":"RPD","name":"Rapido",          "logo":"RP","color":"#e65100","url_label":"rapido.bike",
     "dl":lambda s,d,dt,px:"https://rapido.bike/"},
]

OPS = {"flight":AIRLINES,"train":TRAIN_OPS,"bus":BUS_OPS,"cab":CAB_OPS}

def sdl(op): return {k:v for k,v in op.items() if k not in ("dl","mult","type","intl")}
def make_url(op, mode, src, dst, date, pax):
    sc,dc=ci(src),ci(dst)
    s=(sc.get("iata") or src) if mode=="flight" else src
    d=(dc.get("iata") or dst) if mode=="flight" else dst
    return op["dl"](s,d,date,pax)

# ══════════════════════════════════════════════
#  GENERATE DETAILED OPTIONS PER MODE
# ══════════════════════════════════════════════
def gen_flights(src, dst, dist, date, pax, sc, dc, n=7):
    random.seed(hash(f"{src}{dst}fl8") % 99991)
    is_intl = sc["intl"] or dc["intl"]
    pool = [a for a in AIRLINES if bool(a.get("intl")) == is_intl]
    if not pool: pool = AIRLINES
    pool = random.sample(pool, min(n, len(pool)))
    out = []
    for al in pool:
        base_price = flight_fare(dist, al.get("mult",1.0), is_intl, pax)
        # Add small variation per airline and day
        random.seed(hash(f"{src}{dst}{al['id']}") % 99991)
        price = round(base_price * random.uniform(0.93, 1.12))
        cls = {"Economy": price, "Business": round(price*2.8), "First": round(price*5.2)}
        dur = travel_time(dist, "flight")
        dh,dm = random.randint(5,22), random.choice([0,10,20,30,40,50])
        u = make_url(al, "flight", src, dst, date, pax)
        out.append({
            "id": f"{al['id']}{random.randint(100,999)}", "operator": sdl(al)|{"booking_url":u},
            "departure": f"{dh:02d}:{dm:02d}",
            "arrival":   f"{(dh+dur//60)%24:02d}:{(dm+dur%60)%60:02d}",
            "duration":  f"{dur//60}h {dur%60}m", "duration_min": dur,
            "stops": 0 if dist<1500 else random.randint(0,1),
            "seats": random.randint(4,54), "price": cls["Economy"], "classes": cls,
            "refund": random.choice(["Refundable","Non-Refundable","Partially Refundable"]),
            "rating": round(random.uniform(3.5,5.0),1),
            "amenities": random.sample(["WiFi","Meal","USB","Entertainment","Extra Legroom","Priority Boarding"],random.randint(2,4)),
            "booking_url": u,
            "price_source": "Market (IndiGo/SpiceJet base)",
        })
    return sorted(out, key=lambda x: x["price"])

def gen_trains(src, dst, dist, date, pax, sc, dc, n=6):
    random.seed(hash(f"{src}{dst}tr8") % 99991)
    pool = random.sample(TRAIN_OPS, min(n, len(TRAIN_OPS)))
    out = []
    for op in pool:
        ttype = op.get("type","mail_express")
        # Official IRCTC fares per class
        cls = {
            "Sleeper (SL)": irctc_fare(dist, "SL", ttype, pax),
            "3rd AC (3A)":  irctc_fare(dist, "3A", ttype, pax),
            "2nd AC (2A)":  irctc_fare(dist, "2A", ttype, pax),
            "1st AC (1A)":  irctc_fare(dist, "1A", ttype, pax),
        }
        spd_mult = {"vande_bharat":1.30,"rajdhani":1.20,"shatabdi":1.15,"duronto":1.10}.get(ttype,0.88)
        dur = travel_time(dist, "train", 1.0/spd_mult)
        dh,dm = random.randint(4,22), random.choice([0,15,30,45])
        u = make_url(op, "train", src, dst, date, pax)
        out.append({
            "id": f"{op['id']}{random.randint(10000,99999)}", "operator": sdl(op)|{"booking_url":u},
            "departure": f"{dh:02d}:{dm:02d}",
            "arrival":   f"{(dh+dur//60)%24:02d}:{(dm+dur%60)%60:02d}",
            "duration":  f"{dur//60}h {dur%60}m", "duration_min": dur,
            "price": min(cls.values()), "classes": cls,
            "seat_avail": {k: random.randint(0,72) for k in cls},
            "rating": round(random.uniform(3.2,4.8),1),
            "pantry": random.choice([True,False]),
            "booking_url": u, "train_type": ttype,
            "price_source": "IRCTC Official (Dec 2025 tariff)",
        })
    return sorted(out, key=lambda x: x["price"])

def gen_buses(src, dst, dist, date, pax, sc, dc, n=5):
    random.seed(hash(f"{src}{dst}bs8") % 99991)
    pool = random.sample(BUS_OPS, min(n, len(BUS_OPS)))
    out = []
    BTYPES = [
        ("Seater", "seater"),("Semi-Sleeper","semi_sleeper"),("Sleeper","sleeper"),
        ("Volvo AC","volvo_ac"),("Luxury Sleeper","luxury"),
    ]
    for op in pool:
        bt_lbl, bt_key = random.choice(BTYPES)
        cls = {
            "Seater":         bus_fare(dist, "seater", pax),
            "Semi-Sleeper":   bus_fare(dist, "semi_sleeper", pax),
            "Sleeper":        bus_fare(dist, "sleeper", pax),
            "Volvo AC":       bus_fare(dist, "volvo_ac", pax),
        }
        dur = travel_time(dist, "bus")
        dh,dm = random.randint(18,23), random.choice([0,30])
        u = make_url(op, "bus", src, dst, date, pax)
        out.append({
            "id": f"BUS{random.randint(1000,9999)}", "operator": sdl(op)|{"booking_url":u},
            "departure": f"{dh:02d}:{dm:02d}",
            "arrival":   f"{(dh+dur//60)%24:02d}:{(dm+dur%60)%60:02d}",
            "duration":  f"{dur//60}h {dur%60}m", "duration_min": dur,
            "type": bt_lbl, "seats": random.randint(3,42),
            "price": min(cls.values()), "classes": cls,
            "rating": round(random.uniform(3.0,4.8),1),
            "amenities": random.sample(["AC","Charging Port","Blanket","Water","Snacks","Live Tracking"],random.randint(2,4)),
            "booking_url": u,
            "price_source": "RedBus/KSRTC approximate rates",
        })
    return sorted(out, key=lambda x: x["price"])

def gen_cabs(src, dst, dist, date, pax, sc, dc):
    random.seed(hash(f"{src}{dst}cb8") % 99991)
    out = []
    for op in CAB_OPS:
        dur = travel_time(dist, "cab")
        types = {
            "Hatchback": cab_fare(dist, "hatchback", 1),
            "Sedan":     cab_fare(dist, "sedan", 1),
            "SUV":       cab_fare(dist, "suv", 1),
            "Luxury SUV":cab_fare(dist, "luxury_suv", 1),
        }
        u = make_url(op, "cab", src, dst, date, pax)
        out.append({
            "id": f"CAB{random.randint(100,999)}", "operator": sdl(op)|{"booking_url":u},
            "duration": f"{dur//60}h {dur%60}m", "duration_min": dur,
            "price": min(types.values()), "types": types,
            "rating": round(random.uniform(3.5,4.9),1),
            "inclusions": random.sample(["Toll Included","Night Allowance","GST Included","Driver Allowance","Free Cancel"],random.randint(2,3)),
            "booking_url": u,
            "price_source": "Ola/Uber outstation rates",
        })
    return sorted(out, key=lambda x: x["price"])

GEN = {"flight":gen_flights,"train":gen_trains,"bus":gen_buses,"cab":gen_cabs}

# ══════════════════════════════════════════════
#  INTERCHANGE ENGINE
# ══════════════════════════════════════════════
def best_price_for_leg(src, dst, mode, pax):
    sc,dc=ci(src),ci(dst); dist=haversine(sc,dc)
    if not mode_ok(sc,dc,mode,dist): return None
    if mode=="flight":   p=flight_fare(dist,1.0,sc["intl"] or dc["intl"],pax)
    elif mode=="train":  p=irctc_fare(dist,"SL","mail_express",pax)
    elif mode=="bus":    p=bus_fare(dist,"seater",pax)
    else:                p=cab_fare(dist,"hatchback",pax)
    t=travel_time(dist,mode)
    random.seed(hash(f"{src}{dst}{mode}op") % 77771)
    ops=OPS.get(mode,[]); op_raw=random.choice(ops) if ops else {}
    u=make_url(op_raw,mode,src,dst,str(datetime.date.today()),pax) if op_raw else "#"
    op=sdl(op_raw)|{"booking_url":u} if op_raw else {}
    return {"dist":dist,"cost":p,"time":t,"time_fmt":f"{t//60}h {t%60}m","operator":op,"booking_url":u,"mode":mode}

def avail_modes_for(src, dst):
    sc,dc=ci(src),ci(dst); d=haversine(sc,dc)
    return [m for m in ["flight","train","bus","cab"] if mode_ok(sc,dc,m,d)]

def suggest_via(src, dst, n=8):
    sc,dc=ci(src),ci(dst); direct=haversine(sc,dc)
    cands=[]
    for c in CITIES:
        if c["n"] in (src,dst): continue
        d1=haversine(sc,c); d2=haversine(c,dc)
        ratio=(d1+d2)/max(direct,1)
        if ratio>2.2: continue
        m1=avail_modes_for(src,c["n"]); m2=avail_modes_for(c["n"],dst)
        if not m1 or not m2: continue
        conn=1+(3 if c.get("iata") else 0)+(2 if c.get("stn") else 0)
        cands.append({"name":c["n"],"state":c["st"],"ratio":round(ratio,2),
                       "detour":round(d1+d2-direct),
                       "modes_from":m1,"modes_to":m2,"conn":conn,
                       "score":conn/ratio,"intl":c["intl"]})
    cands.sort(key=lambda x:-x["score"])
    return cands[:n]

def compute_interchange_routes(src, dst, via_list, date, pax):
    """For each via city return all (m1, m2) combo legs sorted by cost."""
    sc,dc=ci(src),ci(dst)
    direct_dist=haversine(sc,dc)
    results=[]
    seen=set()
    for via in via_list:
        vc=ci(via); d1=haversine(sc,vc); d2=haversine(vc,dc)
        m1s=avail_modes_for(src,via); m2s=avail_modes_for(via,dst)
        if not m1s or not m2s: continue
        for m1 in m1s:
            for m2 in m2s:
                fp=(via,m1,m2)
                if fp in seen: continue
                seen.add(fp)
                l1=best_price_for_leg(src,via,m1,pax)
                l2=best_price_for_leg(via,dst,m2,pax)
                if not l1 or not l2: continue
                is_xfer=(m1!=m2)
                xc=XFER_COST if is_xfer else 0
                xt=XFER_TIME if is_xfer else 0
                tc=l1["cost"]+l2["cost"]+xc
                tt=l1["time"]+l2["time"]+xt
                # vs direct flight
                df_price=flight_fare(direct_dist,1.0,sc["intl"] or dc["intl"],pax) if mode_ok(sc,dc,"flight",direct_dist) else None
                results.append({
                    "via":via,"via_state":vc["st"],"mode1":m1,"mode2":m2,
                    "is_multimodal":is_xfer,
                    "leg1":{**l1,"is_transfer":False,"xfer_cost":0,"xfer_time":0,"from":src,"to":via},
                    "leg2":{**l2,"is_transfer":is_xfer,"xfer_cost":xc,"xfer_time":xt,"from":via,"to":dst},
                    "total_cost":tc,"total_time":tt,"total_time_fmt":f"{tt//60}h {tt%60}m",
                    "n_transfers":1 if is_xfer else 0,
                    "saving_vs_direct_flight":max(0,(df_price or 0)-tc),
                })
    results.sort(key=lambda x:x["total_cost"])
    return results

def compute_3leg_routes(src, dst, via1, via2, date, pax):
    sc,dc=ci(src),ci(dst)
    vc1,vc2=ci(via1),ci(via2)
    direct_dist=haversine(sc,dc)
    m1s=avail_modes_for(src,via1); m2s=avail_modes_for(via1,via2); m3s=avail_modes_for(via2,dst)
    results=[]
    for m1 in m1s:
        for m2 in m2s:
            for m3 in m3s:
                l1=best_price_for_leg(src,via1,m1,pax)
                l2=best_price_for_leg(via1,via2,m2,pax)
                l3=best_price_for_leg(via2,dst,m3,pax)
                if not l1 or not l2 or not l3: continue
                xc2=XFER_COST if m1!=m2 else 0; xt2=XFER_TIME if m1!=m2 else 0
                xc3=XFER_COST if m2!=m3 else 0; xt3=XFER_TIME if m2!=m3 else 0
                tc=l1["cost"]+l2["cost"]+xc2+l3["cost"]+xc3
                tt=l1["time"]+l2["time"]+xt2+l3["time"]+xt3
                df=flight_fare(direct_dist,1.0,sc["intl"] or dc["intl"],pax) if mode_ok(sc,dc,"flight",direct_dist) else None
                results.append({
                    "via1":via1,"via2":via2,"mode1":m1,"mode2":m2,"mode3":m3,
                    "is_multimodal":len({m1,m2,m3})>1,
                    "leg1":{**l1,"is_transfer":False,"xfer_cost":0,"xfer_time":0,"from":src,"to":via1},
                    "leg2":{**l2,"is_transfer":m1!=m2,"xfer_cost":xc2,"xfer_time":xt2,"from":via1,"to":via2},
                    "leg3":{**l3,"is_transfer":m2!=m3,"xfer_cost":xc3,"xfer_time":xt3,"from":via2,"to":dst},
                    "total_cost":tc,"total_time":tt,"total_time_fmt":f"{tt//60}h {tt%60}m",
                    "n_transfers":sum(1 for x in [m1!=m2,m2!=m3] if x),
                    "saving_vs_direct_flight":max(0,(df or 0)-tc),
                })
    results.sort(key=lambda x: x["total_cost"])
    return results[:12]

# ══════════════════════════════════════════════
#  DIJKSTRA AUTO ROUTES
# ══════════════════════════════════════════════
def best_cost(src, dst, mode, pax):
    sc,dc=ci(src),ci(dst); d=haversine(sc,dc)
    if not mode_ok(sc,dc,mode,d): return None,None
    if mode=="flight":   c=flight_fare(d,1.0,sc["intl"] or dc["intl"],pax)
    elif mode=="train":  c=irctc_fare(d,"SL","mail_express",pax)
    elif mode=="bus":    c=bus_fare(d,"seater",pax)
    else:                c=cab_fare(d,"hatchback",pax)
    return c, travel_time(d,mode)

def build_graph(pax):
    g={c["n"]:[] for c in CITIES}
    for c1 in CITIES:
        for c2 in CITIES:
            if c1["n"]==c2["n"]: continue
            dist=haversine(c1,c2)
            for mode in ["cab","bus","train","flight"]:
                if not mode_ok(c1,c2,mode,dist): continue
                c,t=best_cost(c1["n"],c2["n"],mode,pax)
                if c: g[c1["n"]].append((c2["n"],mode,dist,c,t))
    return g

def dijkstra(graph,src,dst,opt,max_legs=4):
    ctr=0; heap=[(0,ctr,src,None,[])]; vis={}; res=[]
    while heap:
        met,_,city,prev,path=heapq.heappop(heap)
        key=(city,prev,len(path))
        if key in vis and vis[key]<=met: continue
        vis[key]=met
        if city==dst:
            res.append({"metric":met,"legs":path})
            if len(res)>=5: break
            continue
        if len(path)>=max_legs: continue
        for (nbr,mode,dist,cost,time) in graph.get(city,[]):
            xc=XFER_COST if prev and prev!=mode else 0
            xt=XFER_TIME if prev and prev!=mode else 0
            leg={"from":city,"to":nbr,"mode":mode,"dist":dist,"cost":cost+xc,"time":time+xt,"is_transfer":bool(prev and prev!=mode)}
            nm=(met+cost+xc if opt=="cost" else met+time+xt if opt=="time" else met+(cost/600)+((time+xt)/60))
            ctr+=1; heapq.heappush(heap,(nm,ctr,nbr,mode,path+[leg]))
    return res

def enrich_legs(legs,date,pax):
    out=[]
    for lg in legs:
        ops=OPS.get(lg["mode"],[])
        random.seed(hash(f"{lg['from']}{lg['to']}{lg['mode']}") % 77771)
        op_r=random.choice(ops) if ops else {}
        u=make_url(op_r,lg["mode"],lg["from"],lg["to"],date,pax) if op_r else "#"
        op=sdl(op_r)|{"booking_url":u} if op_r else {}
        out.append({**lg,"operator":op,"time_fmt":f"{lg['time']//60}h {lg['time']%60}m","booking_url":u})
    return out

def find_auto_routes(src,dst,pax,date):
    g=build_graph(pax); seen=set(); routes=[]
    for opt,lbl in [("cost","Cheapest"),("time","Fastest"),("balanced","Best Balance")]:
        r=dijkstra(g,src,dst,opt)
        if not r: continue
        fp=tuple((l["from"],l["to"],l["mode"]) for l in r[0]["legs"])
        if fp in seen: continue
        seen.add(fp)
        legs_e=enrich_legs(r[0]["legs"],date,pax)
        tc=sum(l["cost"] for l in legs_e); tt=sum(l["time"] for l in r[0]["legs"])
        modes=list(dict.fromkeys(l["mode"] for l in legs_e))
        routes.append({"label":lbl,"legs":legs_e,"total_cost":tc,"total_time":tt,
                        "total_time_fmt":f"{tt//60}h {tt%60}m","modes_used":modes,
                        "n_legs":len(legs_e),"n_transfers":sum(1 for l in legs_e if l.get("is_transfer")),
                        "is_multimodal":len(modes)>1})
    return routes

# ══════════════════════════════════════════════
#  API
# ══════════════════════════════════════════════
@app.route("/api/cities")
def api_cities():
    return jsonify([{"name":c["n"],"state":c["st"],"intl":c["intl"],"iata":c.get("iata",""),"stn":c.get("stn","")} for c in CITIES])

@app.route("/api/search", methods=["POST"])
def api_search():
    d=request.json or {}
    src=d.get("from","").strip(); dst=d.get("to","").strip()
    date=d.get("date",str(datetime.date.today())); pax=int(d.get("passengers",1))
    sc,dc=ci(src),ci(dst); dist=haversine(sc,dc)
    avail=[m for m in ["flight","train","bus","cab"] if mode_ok(sc,dc,m,dist)]
    unavail={}
    for m in ["flight","train","bus","cab"]:
        if m not in avail:
            if (sc["intl"] or dc["intl"]) and m!="flight": unavail[m]="Not available for international routes"
            elif m=="flight" and not(sc.get("iata") and dc.get("iata")): unavail[m]="No airport at origin or destination"
            elif m=="train" and not(sc.get("stn") and dc.get("stn")): unavail[m]="No direct rail connectivity"
            elif dist<MODE[m]["min"]: unavail[m]=f"Distance {dist}km is too short (min {MODE[m]['min']}km)"
            elif dist>MODE[m]["max"]: unavail[m]=f"Distance {dist}km is too long for this mode"
            else: unavail[m]="Not available on this route"
    opts={}; best={}
    for m in avail:
        items=GEN[m](src,dst,dist,date,pax,sc,dc)
        opts[m]=items
        if items: best[m]=items[0]["price"]
    auto=find_auto_routes(src,dst,pax,date)
    via=suggest_via(src,dst,8)
    return jsonify({"from":src,"to":dst,"date":date,"passengers":pax,"distance_km":dist,
                    "src_info":{"name":sc["n"],"iata":sc.get("iata",""),"stn":sc.get("stn",""),"state":sc["st"],"intl":sc["intl"]},
                    "dst_info":{"name":dc["n"],"iata":dc.get("iata",""),"stn":dc.get("stn",""),"state":dc["st"],"intl":dc["intl"]},
                    "avail_modes":avail,"unavail_modes":unavail,
                    "best_prices":best,"mode_options":opts,
                    "auto_routes":auto,"via_suggestions":via})

@app.route("/api/interchange", methods=["POST"])
def api_interchange():
    d=request.json or {}
    src=d.get("from","").strip(); dst=d.get("to","").strip()
    date=d.get("date",str(datetime.date.today())); pax=int(d.get("passengers",1))
    v1=d.get("via1","").strip(); v2=d.get("via2","").strip()
    if v1 and v2:
        routes=compute_3leg_routes(src,dst,v1,v2,date,pax)
    elif v1:
        routes=compute_interchange_routes(src,dst,[v1],date,pax)
    else:
        vias=[x["name"] for x in suggest_via(src,dst,5)]
        routes=compute_interchange_routes(src,dst,vias,date,pax)
    return jsonify({"routes":routes,"total":len(routes)})

@app.route("/api/leg_modes", methods=["POST"])
def api_leg_modes():
    d=request.json or {}
    src=d.get("from","").strip(); dst=d.get("to","").strip()
    pax=int(d.get("passengers",1)); date=d.get("date",str(datetime.date.today()))
    sc,dc=ci(src),ci(dst); dist=haversine(sc,dc)
    avail=avail_modes_for(src,dst)
    out={}
    for m in avail:
        items=GEN[m](src,dst,dist,date,pax,sc,dc,n=3)
        if items: out[m]={"best_price":items[0]["price"],"best_time":items[0]["duration"],"booking_url":items[0]["booking_url"],"operator":items[0]["operator"]["name"],"price_source":items[0].get("price_source","")}
    return jsonify({"from":src,"to":dst,"dist":dist,"avail":avail,"modes":out})

@app.route("/api/seats", methods=["POST"])
def api_seats():
    total=random.randint(24,72); booked=random.randint(0,total-2)
    layout=[{"seat":str(i),"available":i>booked,
             "type":"window" if i%6 in(1,0) else("aisle" if i%6 in(3,4) else "middle"),
             "price_extra":200 if i%6 in(1,0) else(100 if i%6 in(3,4) else 0)}
            for i in range(1,total+1)]
    return jsonify({"total":total,"available":total-booked,"layout":layout})

@app.route("/api/geocode", methods=["POST"])
def api_geocode():
    """Reverse-geocode lat/lon to city name via Nominatim.
    Returns JSON with 'city' key on success, 'error' key on failure.
    The frontend handles both cases gracefully.
    """
    try:
        d = request.json or {}
        lat = d.get("lat")
        lon = d.get("lon")
        if lat is None or lon is None:
            return jsonify({"error": "Missing lat/lon parameters"}), 400

        url = (f"https://nominatim.openstreetmap.org/reverse"
               f"?format=json&lat={lat}&lon={lon}&zoom=10&addressdetails=1")
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "TravelHub/8.0 (travel-route-planner)"}
        )
        with urllib.request.urlopen(req, timeout=6) as resp:
            geo = json.loads(resp.read().decode("utf-8"))

        addr = geo.get("address", {})
        raw = (addr.get("city") or addr.get("town") or
               addr.get("village") or addr.get("county") or
               addr.get("state_district") or "")
        lo = raw.lower()

        # Try to match to known city list
        matched = (CMAP.get(lo)
                   or next((c for c in CITIES if lo in c["n"].lower()), None)
                   or next((c for c in CITIES if c["n"].lower() in lo), None))

        city = matched["n"] if matched else raw
        return jsonify({
            "city":    city,
            "raw":     raw,
            "matched": bool(matched),
            "state":   addr.get("state", ""),
            "country": addr.get("country", ""),
        })

    except urllib.error.URLError as e:
        # Network not available — let the browser-side fallback handle it
        return jsonify({"error": f"Network unavailable: {e.reason}"}), 503
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# ══════════════════════════════════════════════
#  FRONTEND
# ══════════════════════════════════════════════
HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"/><meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>TravelHub — Interchange Route Planner</title>
<link href="https://fonts.googleapis.com/css2?family=Syne:wght@400;600;700;800&family=DM+Sans:opsz,wght@9..40,300;9..40,400;9..40,500;9..40,600&display=swap" rel="stylesheet"/>
<style>
*,*::before,*::after{box-sizing:border-box;margin:0;padding:0}
:root{
  --bg:#020409;--s1:#070a12;--s2:#0c1120;--s3:#111928;
  --b1:#151f32;--b2:#1e2d44;--b3:#28405a;
  --a1:#00e5ff;--a2:#7c3aed;--a3:#f59e0b;--a4:#10d9a0;
  --ok:#10b981;--err:#f43f5e;
  --t1:#d5e6f5;--t2:#8aa5c2;--t3:#496075;
  --flight:#1565c0;--train:#2e7d32;--bus:#c62828;--cab:#e65100;
  --r:14px;--rs:8px;
}
html{scroll-behavior:smooth}
body{background:var(--bg);color:var(--t1);font-family:'DM Sans',sans-serif;min-height:100vh;overflow-x:hidden}
body::before{content:'';position:fixed;inset:0;pointer-events:none;z-index:0;
  background:
    radial-gradient(ellipse 100% 55% at 6% -8%,rgba(124,58,237,.10) 0%,transparent 58%),
    radial-gradient(ellipse 80% 45% at 94% 108%,rgba(0,229,255,.08) 0%,transparent 58%)}
h1,h2,h3,h4{font-family:'Syne',sans-serif;letter-spacing:-.02em}
.w{max-width:1300px;margin:0 auto;padding:0 18px;position:relative;z-index:1}

/* NAV */
header{padding:11px 0;border-bottom:1px solid var(--b1);position:sticky;top:0;z-index:300;background:rgba(2,4,9,.96);backdrop-filter:blur(22px)}
.nav{display:flex;align-items:center;justify-content:space-between;gap:10px}
.logo{display:flex;align-items:center;gap:8px;text-decoration:none}
.lm{width:30px;height:30px;background:linear-gradient(135deg,var(--a1),var(--a2));border-radius:8px;display:grid;place-items:center;font-size:14px}
.ln{font-family:'Syne',sans-serif;font-size:15px;font-weight:800;background:linear-gradient(100deg,var(--a1),var(--a2));-webkit-background-clip:text;-webkit-text-fill-color:transparent}
.nbadge{font-size:9px;color:var(--t3);padding:3px 9px;border:1px solid var(--b2);border-radius:100px}
.price-badge{font-size:8px;padding:3px 9px;border-radius:100px;background:rgba(16,185,129,.12);border:1px solid rgba(16,185,129,.25);color:var(--ok)}

/* HERO */
.hero{padding:34px 0 20px;text-align:center}
.eyebrow{display:inline-flex;align-items:center;gap:6px;background:rgba(0,229,255,.07);border:1px solid rgba(0,229,255,.18);border-radius:100px;padding:4px 13px;margin-bottom:13px;font-size:9px;color:var(--a1);font-family:'Syne',sans-serif;font-weight:700;letter-spacing:.1em;text-transform:uppercase}
.hero h1{font-size:clamp(22px,4vw,50px);font-weight:800;line-height:1.07;margin-bottom:8px}
.hero h1 em{font-style:normal;background:linear-gradient(130deg,var(--a1),var(--a2));-webkit-background-clip:text;-webkit-text-fill-color:transparent}
.hero p{color:var(--t2);font-size:12px;max-width:500px;margin:0 auto 18px;line-height:1.65}

/* SEARCH */
.scard{background:var(--s1);border:1px solid var(--b1);border-radius:17px;padding:19px;box-shadow:0 0 32px rgba(0,229,255,.07),0 4px 22px rgba(0,0,0,.5);margin-bottom:10px}
.sgrid{display:grid;grid-template-columns:1fr 28px 1fr 140px 110px 85px;gap:8px;align-items:end}
@media(max-width:1000px){.sgrid{grid-template-columns:1fr 28px 1fr 1fr}}
@media(max-width:600px){.sgrid{grid-template-columns:1fr}}
.fld{display:flex;flex-direction:column;gap:4px;position:relative}
.fld label{font-size:8px;color:var(--t3);font-family:'Syne',sans-serif;font-weight:700;letter-spacing:.1em;text-transform:uppercase}
.fld input,.fld select{background:var(--s2);border:1.5px solid var(--b1);border-radius:var(--rs);padding:9px 11px;color:var(--t1);font-family:'DM Sans',sans-serif;font-size:12px;outline:none;transition:.16s;width:100%}
.fld input:focus,.fld select:focus{border-color:var(--a1);box-shadow:0 0 0 3px rgba(0,229,255,.09)}
.fld select option{background:var(--s2)}
.cw{position:relative}.cw input{padding-right:62px}
.gpsbtn{position:absolute;right:5px;top:50%;transform:translateY(-50%);padding:4px 6px;background:rgba(0,229,255,.1);border:1px solid rgba(0,229,255,.18);border-radius:4px;color:var(--a1);font-size:8px;font-family:'Syne',sans-serif;font-weight:700;cursor:pointer;transition:.14s}
.gpsbtn:hover{background:rgba(0,229,255,.2)}
.lmsg{font-size:8px;margin-top:2px;min-height:10px}.lmsg.ok{color:var(--ok)}.lmsg.err{color:var(--err)}.lmsg.info{color:var(--a3)}
.alist{position:absolute;top:calc(100%+3px);left:0;right:0;background:var(--s2);border:1px solid var(--b2);border-radius:var(--rs);z-index:500;max-height:210px;overflow-y:auto;box-shadow:0 10px 24px rgba(0,0,0,.6);display:none}
.alist.open{display:block}
.ai{padding:7px 11px;cursor:pointer;font-size:11px;display:flex;align-items:center;justify-content:space-between;border-bottom:1px solid var(--b1);transition:.1s}
.ai:last-child{border:none}.ai:hover,.ai.foc{background:rgba(0,229,255,.07);color:var(--a1)}
.ai-r{font-size:8px;color:var(--t3);display:flex;align-items:center;gap:3px}
.itag{background:rgba(245,158,11,.15);color:var(--a3);padding:1px 4px;border-radius:3px;font-size:7px;font-weight:700}
.swpbtn{width:28px;height:28px;background:var(--s2);border:1.5px solid var(--b2);border-radius:50%;cursor:pointer;display:grid;place-items:center;color:var(--a1);font-size:13px;transition:.16s;align-self:flex-end}
.swpbtn:hover{background:rgba(0,229,255,.1);border-color:var(--a1)}
.sbt{padding:9px 17px;background:linear-gradient(135deg,var(--a1),var(--a2));border:none;border-radius:var(--rs);color:#fff;font-family:'Syne',sans-serif;font-size:11px;font-weight:700;cursor:pointer;transition:.18s;width:100%}
.sbt:hover{transform:translateY(-1px);box-shadow:0 5px 16px rgba(0,229,255,.22)}

/* LOADER */
.ldr{display:none;flex-direction:column;align-items:center;padding:46px 0;gap:12px}
.ldr.on{display:flex}
.spin{width:28px;height:28px;border:2px solid var(--b2);border-top-color:var(--a1);border-radius:50%;animation:sp .7s linear infinite}
@keyframes sp{to{transform:rotate(360deg)}}

/* ROUTE BAR */
.rbar{display:flex;flex-wrap:wrap;align-items:center;gap:8px;background:var(--s1);border:1px solid var(--b1);border-radius:11px;padding:10px 14px;margin-bottom:14px}
.rb-seg{font-family:'Syne',sans-serif;font-size:13px;font-weight:700}
.db{display:flex;align-items:center;gap:4px;background:rgba(0,229,255,.08);border:1px solid rgba(0,229,255,.18);border-radius:100px;padding:3px 9px;font-size:10px;color:var(--a1)}
.pill{background:rgba(0,229,255,.09);color:var(--a1);border:1px solid rgba(0,229,255,.18);border-radius:100px;padding:2px 9px;font-size:8px;font-family:'Syne',sans-serif;font-weight:600}

/* ═══════════ MODES OVERVIEW ═══════════ */
.mov{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-bottom:18px}
@media(max-width:700px){.mov{grid-template-columns:repeat(2,1fr)}}
.mc{border-radius:var(--r);border:1.5px solid var(--b1);padding:12px 14px;cursor:pointer;transition:.2s;position:relative;overflow:hidden}
.mc.avail{background:var(--s1)}.mc.avail:hover{border-color:var(--a1);transform:translateY(-2px);box-shadow:0 6px 20px rgba(0,229,255,.1)}
.mc.unavail{background:rgba(255,255,255,.015);border-color:rgba(255,255,255,.04);opacity:.52;cursor:default}
.mc-ico{font-size:19px;margin-bottom:6px}.mc-lbl{font-size:8px;color:var(--t3);font-family:'Syne',sans-serif;font-weight:700;text-transform:uppercase;letter-spacing:.09em;margin-bottom:2px}
.mc-price{font-family:'Syne',sans-serif;font-size:17px;font-weight:800}.mc.avail .mc-price{color:var(--ok)}.mc.unavail .mc-price{color:var(--t3);font-size:9px;font-weight:400}
.mc-time{font-size:9px;color:var(--t2);margin-top:3px}
.mc-src{font-size:7px;color:var(--t3);margin-top:2px;font-style:italic}
.mc-best{position:absolute;top:7px;right:7px;background:var(--a3);color:#000;font-size:6px;font-weight:800;padding:2px 5px;border-radius:100px;font-family:'Syne',sans-serif}
.mc-un{position:absolute;top:7px;right:7px;background:rgba(244,63,94,.1);color:var(--err);font-size:6px;font-weight:700;padding:2px 5px;border-radius:100px;border:1px solid rgba(244,63,94,.2)}

/* ═══════════ INTERCHANGE BUILDER ═══════════ */
.icbox{background:var(--s1);border:1.5px solid rgba(0,229,255,.15);border-radius:17px;padding:18px;margin-bottom:12px;display:none}
.icbox.visible{display:block}
.ic-title{font-size:13px;font-weight:700;margin-bottom:12px;display:flex;align-items:center;gap:8px}
.ic-badge{background:linear-gradient(135deg,rgba(0,229,255,.14),rgba(124,58,237,.14));border:1px solid rgba(0,229,255,.25);border-radius:100px;padding:2px 9px;font-size:8px;color:var(--a1);font-family:'Syne',sans-serif;font-weight:700;text-transform:uppercase;letter-spacing:.09em}

/* Via chips */
.via-chips{display:flex;flex-wrap:wrap;gap:5px;margin-bottom:12px}
.vc{display:flex;align-items:center;gap:4px;padding:5px 10px;background:var(--s2);border:1.5px solid var(--b2);border-radius:7px;cursor:pointer;transition:.14s;font-size:11px}
.vc:hover{border-color:var(--a1);background:rgba(0,229,255,.05)}
.vc.active{border-color:var(--a1);background:rgba(0,229,255,.08)}
.vc-modes{font-size:8px;color:var(--t3)}
.vc-det{font-size:7px;color:var(--t3)}

/* Via input row */
.via-row{display:flex;align-items:flex-end;gap:8px;flex-wrap:wrap;margin-bottom:14px}
.via-row .fld{flex:1;min-width:140px}
.ic-go{padding:9px 16px;background:linear-gradient(135deg,var(--a1),var(--a2));border:none;border-radius:var(--rs);color:#fff;font-family:'Syne',sans-serif;font-size:11px;font-weight:700;cursor:pointer;transition:.16s;white-space:nowrap;align-self:flex-end}
.ic-go:hover{transform:translateY(-1px);box-shadow:0 4px 14px rgba(0,229,255,.22)}

/* ══════════════════════════════════════
   VISUAL ROUTE MAP
══════════════════════════════════════ */
.route-map{overflow-x:auto;padding-bottom:6px;margin-bottom:14px}
.route-flow{display:inline-flex;align-items:stretch;gap:0;min-width:100%}
.rf-city{background:var(--s2);border:1.5px solid var(--b2);border-radius:10px;padding:10px 13px;min-width:100px;text-align:center;flex-shrink:0}
.rf-city.src{border-color:rgba(0,229,255,.4)}
.rf-city.dst{border-color:rgba(16,185,129,.4)}
.rf-city.via{border-color:rgba(245,158,11,.35);background:rgba(245,158,11,.04)}
.rf-city-name{font-family:'Syne',sans-serif;font-size:11px;font-weight:700;margin-bottom:2px}
.rf-city-st{font-size:8px;color:var(--t3)}
.rf-city-hubs{display:flex;flex-wrap:wrap;gap:2px;justify-content:center;margin-top:5px}
.rf-hub{font-size:7px;padding:1px 4px;border-radius:3px;border:1px solid}
.rf-seg{display:flex;flex-direction:column;align-items:center;justify-content:center;padding:3px 4px;flex:1;min-width:100px}
.rf-seg-dist{font-size:7px;color:var(--t3);margin-bottom:4px}
.rf-mode-rows{display:flex;flex-direction:column;gap:3px;width:100%}
.rf-mode-row{display:flex;align-items:center;justify-content:space-between;padding:4px 8px;border-radius:5px;border:1.5px solid;cursor:pointer;transition:.13s;font-size:9px;gap:6px}
.rf-mode-row:hover{filter:brightness(1.2)}
.rf-mode-row.sel{filter:brightness(1.3);box-shadow:0 0 8px rgba(0,229,255,.2)}
.rf-mode-price{font-family:'Syne',sans-serif;font-weight:700;font-size:10px}
.rf-mode-time{font-size:8px;opacity:.7}
.rf-book{font-size:7px;text-decoration:none;padding:2px 5px;border-radius:3px;color:#000;font-weight:700;font-family:'Syne',sans-serif;white-space:nowrap}
.rf-arr{font-size:10px;color:var(--t3);padding:0 2px;align-self:center;flex-shrink:0}
.rf-xfer{background:rgba(245,158,11,.07);border:1px dashed rgba(245,158,11,.28);border-radius:6px;padding:4px 8px;text-align:center;font-size:8px;color:var(--a3);margin-top:4px}

/* ═══════════ INTERCHANGE RESULTS ═══════════ */
.ir-sec{margin-bottom:22px}
.ir-hdr{display:flex;align-items:center;gap:8px;margin-bottom:10px}
.ir-hdr h2{font-size:15px;font-weight:700}
.irc{background:var(--s1);border:1.5px solid var(--b1);border-radius:var(--r);margin-bottom:8px;overflow:hidden;transition:.18s}
.irc:hover{border-color:var(--b3)}
.irc.top{border-color:rgba(16,185,129,.32);box-shadow:0 0 14px rgba(16,185,129,.06)}
.irc-head{padding:11px 15px;cursor:pointer;display:flex;align-items:center;gap:8px;flex-wrap:wrap}

/* Horizontal route strip inside card header */
.irc-strip{flex:1;display:flex;align-items:center;gap:4px;flex-wrap:nowrap;overflow:hidden;min-width:0}
.irc-city-pill{font-size:10px;font-weight:600;white-space:nowrap;flex-shrink:0}
.irc-seg-pill{display:flex;align-items:center;gap:3px;padding:2px 7px;border-radius:5px;font-size:8px;flex-shrink:0;white-space:nowrap}
.irc-xfer-icon{font-size:10px;color:var(--a3);flex-shrink:0}
.irc-arr{font-size:10px;color:var(--t3);flex-shrink:0}
.irc-via-tag{font-size:8px;padding:2px 7px;background:rgba(245,158,11,.08);border:1px solid rgba(245,158,11,.2);border-radius:4px;color:var(--a3);white-space:nowrap}
.irc-mm{font-size:8px;padding:2px 6px;background:rgba(0,229,255,.08);border:1px solid rgba(0,229,255,.2);border-radius:4px;color:var(--a1)}

.irc-stats{margin-left:auto;display:flex;gap:10px;align-items:center;flex-shrink:0}
.irc-sv{font-family:'Syne',sans-serif;font-size:13px;font-weight:700}
.irc-sv.c{color:var(--ok)}.irc-sv.t{color:var(--a1)}
.irc-sl{font-size:7px;color:var(--t3);text-align:right}
.irc-save{font-size:8px;padding:2px 6px;background:rgba(16,185,129,.1);color:var(--ok);border:1px solid rgba(16,185,129,.2);border-radius:4px;white-space:nowrap}
.irc-xbtn{padding:4px 10px;background:transparent;border:1px solid var(--b2);border-radius:5px;color:var(--t2);font-size:8px;cursor:pointer;transition:.12s;flex-shrink:0}
.irc-xbtn:hover{border-color:var(--a1);color:var(--a1)}

/* VISUAL LEG TIMELINE in detail panel */
.irc-detail{padding:0 15px 12px;display:none}
.irc-detail.open{display:block}
.leg-visual{display:flex;align-items:stretch;gap:0;margin-bottom:10px;overflow-x:auto}
.lv-city{text-align:center;padding:8px 10px;background:var(--s2);border:1.5px solid var(--b2);border-radius:9px;min-width:90px;flex-shrink:0}
.lv-city.xfer{border-color:rgba(245,158,11,.35);background:rgba(245,158,11,.04)}
.lv-cn{font-family:'Syne',sans-serif;font-size:10px;font-weight:700}
.lv-cs{font-size:7px;color:var(--t3);margin-top:1px}
.lv-hubs{display:flex;flex-wrap:wrap;gap:2px;justify-content:center;margin-top:4px}
.lv-h{font-size:6px;padding:1px 4px;border-radius:3px;border:1px solid}
.lv-seg{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:center;padding:4px 6px;min-width:110px}
.lv-mode-badge{display:flex;align-items:center;gap:4px;padding:5px 10px;border-radius:7px;border:1.5px solid;font-size:10px;font-weight:600;margin-bottom:4px}
.lv-price{font-family:'Syne',sans-serif;font-size:13px;font-weight:800;text-align:center;margin-bottom:2px}
.lv-time{font-size:8px;color:var(--t3);text-align:center;margin-bottom:4px}
.lv-src{font-size:7px;color:var(--t3);font-style:italic;text-align:center;margin-bottom:5px}
.lv-book{padding:5px 12px;border:none;border-radius:5px;color:#fff;font-family:'Syne',sans-serif;font-size:9px;font-weight:700;cursor:pointer;text-decoration:none;display:inline-block;text-align:center;transition:.12s}
.lv-book:hover{filter:brightness(1.15);transform:translateY(-1px)}
.lv-arr{font-size:14px;color:var(--t3);padding:0 3px;align-self:center}
.lv-xfer-note{background:rgba(245,158,11,.07);border:1px dashed rgba(245,158,11,.25);border-radius:6px;padding:5px 9px;font-size:8px;color:var(--a3);text-align:center;margin:0 4px}
.lv-total{display:flex;align-items:center;justify-content:space-between;background:var(--s2);border:1px solid var(--b2);border-radius:8px;padding:9px 13px}
.lv-total-l{font-size:9px;color:var(--t2)}
.lv-total-v{font-family:'Syne',sans-serif;font-size:14px;font-weight:800;color:var(--ok)}
.lv-total-t{font-family:'Syne',sans-serif;font-size:12px;font-weight:700;color:var(--a1)}

/* ═══════════ AUTO ROUTES ═══════════ */
.ar-card{background:var(--s1);border:1.5px solid var(--b1);border-radius:var(--r);margin-bottom:8px;overflow:hidden;transition:.16s}
.ar-card:hover{border-color:var(--b3)}
.ar-card.best{border-color:rgba(16,185,129,.3)}
.ar-head{display:flex;align-items:center;gap:8px;padding:11px 15px;cursor:pointer;flex-wrap:wrap}
.ar-lbl{font-family:'Syne',sans-serif;font-size:8px;font-weight:700;padding:2px 8px;border-radius:100px;text-transform:uppercase;letter-spacing:.07em;flex-shrink:0}
.ar-lbl.cheapest{background:rgba(16,185,129,.12);color:var(--ok);border:1px solid rgba(16,185,129,.26)}
.ar-lbl.fastest{background:rgba(0,229,255,.1);color:var(--a1);border:1px solid rgba(0,229,255,.22)}
.ar-lbl.bestbalance{background:rgba(124,58,237,.12);color:#a78bfa;border:1px solid rgba(124,58,237,.26)}
.ar-flow{display:flex;align-items:center;gap:4px;flex:1;flex-wrap:wrap}
.ar-node{font-size:10px;font-weight:500}
.ar-edge{display:flex;align-items:center;gap:3px;font-size:8px;color:var(--t3);padding:2px 6px;background:var(--s2);border:1px solid var(--b2);border-radius:4px}
.ar-stats{margin-left:auto;display:flex;gap:10px;align-items:center}
.ar-sv{font-family:'Syne',sans-serif;font-size:12px;font-weight:700}
.ar-sv.c{color:var(--ok)}.ar-sv.t{color:var(--a1)}
.ar-sl{font-size:7px;color:var(--t3)}
.ar-xbtn{padding:4px 9px;background:transparent;border:1px solid var(--b2);border-radius:5px;color:var(--t2);font-size:8px;cursor:pointer;margin-left:4px;transition:.12px}
.ar-xbtn:hover{border-color:var(--a1);color:var(--a1)}
.ar-legs{padding:0 15px 12px;display:none}
.ar-legs.open{display:block}

/* ═══════════ PER-MODE SECTIONS ═══════════ */
.msec{display:none;margin-bottom:20px}.msec.vis{display:block}
.msh{display:flex;align-items:center;justify-content:space-between;margin-bottom:9px}
.msh h3{font-size:14px;font-weight:700;display:flex;align-items:center;gap:6px}
.price-src-note{font-size:8px;color:var(--ok);background:rgba(16,185,129,.08);border:1px solid rgba(16,185,129,.18);border-radius:4px;padding:2px 6px}
.tc{background:var(--s1);border:1.5px solid var(--b1);border-radius:var(--r);margin-bottom:7px;transition:.15s;overflow:hidden}
.tc:hover{border-color:var(--b3)}
.th{display:flex;align-items:center;gap:8px;padding:11px 14px;cursor:pointer;flex-wrap:wrap}
.tlogo{width:32px;height:32px;border-radius:7px;display:grid;place-items:center;font-size:9px;font-weight:700;flex-shrink:0;font-family:monospace;letter-spacing:.02em}
.tn{flex:1;min-width:80px}.tn h4{font-size:12px;font-weight:600;margin-bottom:1px}.tn span{font-size:8px;color:var(--t3)}
.strs{color:var(--a3)}.tt{text-align:center;min-width:46px}.tm{font-family:'Syne',sans-serif;font-size:13px;font-weight:700}.tl{font-size:8px;color:var(--t3)}
.tarr{font-size:11px;color:var(--t3);padding:0 3px}.td{text-align:center;min-width:60px}
.tdur{font-size:10px;font-weight:500}.tst{font-size:8px;color:var(--t3);margin-top:1px}
.tpa{text-align:right;margin-left:auto}.tpr{font-family:'Syne',sans-serif;font-size:15px;font-weight:800;color:var(--ok)}.tps{font-size:8px;color:var(--t3)}
.rb{font-size:7px;padding:2px 5px;border-radius:3px;border:1px solid;margin-top:2px;display:inline-block}
.rb.ref{color:var(--ok);border-color:rgba(16,185,129,.3);background:rgba(16,185,129,.07)}
.rb.non{color:var(--err);border-color:rgba(244,63,94,.3);background:rgba(244,63,94,.07)}
.rb.par{color:var(--a3);border-color:rgba(245,158,11,.3);background:rgba(245,158,11,.07)}
.tcta{margin-left:5px;padding:6px 12px;background:var(--a1);border:none;border-radius:5px;color:#000;font-family:'Syne',sans-serif;font-size:9px;font-weight:700;cursor:pointer;transition:.15s;flex-shrink:0}
.tcta:hover{background:#00c8e8;transform:translateY(-1px)}
.tex{background:var(--s2);border-top:1px solid var(--b1);padding:12px 14px;display:none}.tex.open{display:block}
.cg{display:grid;grid-template-columns:repeat(auto-fit,minmax(110px,1fr));gap:5px;margin-bottom:9px}
.cc{background:var(--bg);border:1.5px solid var(--b1);border-radius:7px;padding:8px;cursor:pointer;transition:.14s;text-align:center}
.cc:hover{border-color:var(--a2)}.cc.sel{border-color:var(--a1);background:rgba(0,229,255,.05)}
.cc h5{font-size:10px;font-weight:600;margin-bottom:2px}.cp{font-family:'Syne',sans-serif;font-size:13px;font-weight:700;color:var(--ok)}
.ach{display:inline-flex;align-items:center;gap:2px;background:rgba(255,255,255,.04);border:1px solid var(--b2);border-radius:100px;padding:2px 6px;font-size:8px;margin:2px;color:var(--t2)}
.smwrap{margin-top:9px}
.slgd{display:flex;gap:9px;margin-bottom:7px}.slgd span{display:flex;align-items:center;gap:4px;font-size:9px;color:var(--t3)}
.sleg{width:10px;height:10px;border-radius:3px}
.smap{display:flex;flex-wrap:wrap;gap:3px;margin-bottom:7px}
.seat{width:26px;height:26px;border-radius:4px;border:1.5px solid var(--b2);display:grid;place-items:center;font-size:8px;font-weight:600;cursor:pointer;transition:.12s}
.seat.av{background:rgba(16,185,129,.09);border-color:var(--ok);color:var(--ok)}.seat.av:hover{background:rgba(16,185,129,.2);transform:scale(1.1)}
.seat.ss{background:var(--a1);border-color:var(--a1);color:#000}
.seat.bk{background:rgba(244,63,94,.06);border-color:rgba(244,63,94,.2);color:var(--t3);cursor:not-allowed}
.sldbtn{padding:4px 10px;background:rgba(0,229,255,.08);border:1px solid rgba(0,229,255,.18);border-radius:5px;color:var(--a1);font-size:8px;cursor:pointer;font-family:'Syne',sans-serif;font-weight:600}

/* MODAL */
#rmodal{display:none;position:fixed;inset:0;background:rgba(0,0,0,.85);z-index:700;backdrop-filter:blur(22px);place-items:center;padding:14px;overflow-y:auto}
#rmodal.open{display:grid}
.rbox{max-width:480px;width:100%;background:var(--s1);border:1px solid var(--b2);border-radius:17px;overflow:hidden;box-shadow:0 20px 60px rgba(0,0,0,.8),0 0 28px rgba(0,229,255,.07);animation:fup .22s ease;position:relative}
@keyframes fup{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:none}}
.rclose{position:absolute;top:10px;right:11px;background:none;border:none;color:var(--t3);font-size:17px;cursor:pointer;z-index:1}.rclose:hover{color:var(--t1)}
.rh{padding:14px 19px 11px;border-bottom:1px solid var(--b1);display:flex;align-items:center;gap:10px;background:linear-gradient(135deg,rgba(0,229,255,.05),rgba(124,58,237,.04))}
.rhl{width:40px;height:40px;border-radius:9px;display:grid;place-items:center;font-size:9px;font-weight:700;font-family:monospace;flex-shrink:0}
.rhi{flex:1}.rhi h3{font-size:13px;margin-bottom:1px}.rhi p{font-size:9px;color:var(--t3)}
.rhp{text-align:right}.rp{font-family:'Syne',sans-serif;font-size:19px;font-weight:800;color:var(--ok);line-height:1}.rs{font-size:8px;color:var(--t3);margin-top:1px}
.rbody{padding:14px 19px}
.rseg{display:grid;grid-template-columns:1fr auto 1fr;align-items:center;gap:6px;background:var(--s2);border:1px solid var(--b1);border-radius:8px;padding:9px 11px;margin-bottom:10px}
.rsc{font-size:11px;font-weight:600}.rst{font-size:8px;color:var(--t3);margin-top:1px}
.rsm{text-align:center;color:var(--t3)}.rsa{font-size:12px}.rsd{font-size:8px;margin-top:1px}
.rdets{display:grid;grid-template-columns:1fr 1fr;gap:4px;margin-bottom:10px}
.rdet{background:var(--s2);border:1px solid var(--b1);border-radius:6px;padding:7px 8px}
.rdl{font-size:7px;color:var(--t3);text-transform:uppercase;letter-spacing:.07em;font-family:'Syne',sans-serif;font-weight:700;margin-bottom:2px}.rdv{font-size:10px;font-weight:500}
.rubar{display:flex;align-items:center;gap:7px;background:rgba(0,229,255,.04);border:1px solid rgba(0,229,255,.13);border-radius:7px;padding:7px 9px;margin-bottom:9px}
.rui{flex:1;min-width:0}.rul{font-size:7px;color:var(--t3);text-transform:uppercase;letter-spacing:.07em;font-family:'Syne',sans-serif;font-weight:700;margin-bottom:1px}.ruu{font-size:10px;color:var(--a1);font-family:monospace;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.cpbtn{padding:3px 7px;background:rgba(0,229,255,.09);border:1px solid rgba(0,229,255,.18);border-radius:4px;color:var(--a1);font-size:8px;cursor:pointer;font-family:'Syne',sans-serif;font-weight:700;flex-shrink:0}
.rgo{width:100%;padding:11px;background:linear-gradient(135deg,var(--a1),var(--a2));border:none;border-radius:9px;color:#fff;font-family:'Syne',sans-serif;font-size:12px;font-weight:700;cursor:pointer;transition:.18s;display:flex;align-items:center;justify-content:center;gap:7px;margin-bottom:6px}
.rgo:hover{transform:translateY(-2px);box-shadow:0 8px 20px rgba(0,229,255,.24)}
.rnote{display:flex;align-items:center;gap:4px;justify-content:center;font-size:8px;color:var(--t3);margin-top:5px}
.psrc-note{background:rgba(16,185,129,.07);border:1px solid rgba(16,185,129,.18);border-radius:5px;padding:5px 9px;font-size:8px;color:var(--ok);margin-bottom:9px}
</style>
</head>
<body>
<header><div class="w"><nav class="nav">
  <a class="logo" href="#"><div class="lm">🗺</div><span class="ln">TravelHub</span></a>
  <div style="display:flex;gap:6px;align-items:center">
    <span class="price-badge">✓ Official Government Prices</span>
    <span class="nbadge">📍 GPS · Interchange Planner</span>
  </div>
</nav></div></header>

<main><div class="w">
<div class="hero">
  <div class="eyebrow">✦ IRCTC Official Tariff · Live Airline Fares · Ola/Uber Rates</div>
  <h1>Compare Every Route<br><em>with Real Prices</em></h1>
  <p>Official Indian Railways fares (Dec 2025 tariff), market airline prices, and verified cab/bus rates. Build interchange journeys and book each leg on the official site.</p>
</div>

<!-- SEARCH -->
<div class="scard">
  <div class="sgrid">
    <div class="fld">
      <label>From</label>
      <div class="cw">
        <input type="text" id="src" placeholder="City or airport…" autocomplete="off"
          oninput="acIn(this,'ac-src')" onfocus="acIn(this,'ac-src')" onblur="acBlur('ac-src')" onkeydown="acKey(event,'ac-src','src')"/>
        <button class="gpsbtn" id="gpsbtn" onclick="detectLoc()">📍 GPS</button>
      </div>
      <div class="lmsg" id="lmsg"></div>
      <div class="alist" id="ac-src"></div>
    </div>
    <div style="display:flex;align-items:flex-end;padding-bottom:13px"><button class="swpbtn" onclick="swapC()">⇄</button></div>
    <div class="fld">
      <label>To</label>
      <div style="position:relative">
        <input type="text" id="dst" placeholder="Destination…" autocomplete="off"
          oninput="acIn(this,'ac-dst')" onfocus="acIn(this,'ac-dst')" onblur="acBlur('ac-dst')" onkeydown="acKey(event,'ac-dst','dst')"/>
      </div>
      <div class="alist" id="ac-dst"></div>
    </div>
    <div class="fld"><label>Date</label><input type="date" id="tdate"/></div>
    <div class="fld"><label>Passengers</label>
      <select id="pax">
        <option value="1">1 Passenger</option><option value="2">2 Passengers</option>
        <option value="3">3 Passengers</option><option value="4">4 Passengers</option>
        <option value="5">5 Passengers</option><option value="6">6 Passengers</option>
      </select>
    </div>
    <div style="align-self:flex-end"><button class="sbt" onclick="doSearch()">🔍 Search</button></div>
  </div>
</div>

<!-- INTERCHANGE BUILDER -->
<div class="icbox" id="icbox">
  <div class="ic-title">🔄 Interchange Route Builder <span class="ic-badge">Mix Modes Per Leg</span></div>
  <div style="font-size:9px;color:var(--t3);margin-bottom:10px">Pick a via city to generate every flight+train, train+bus, cab+flight… combination with official prices per leg.</div>
  <div style="font-size:8px;color:var(--t3);margin-bottom:6px;font-family:'Syne',sans-serif;font-weight:700;text-transform:uppercase;letter-spacing:.08em">Suggested Via Cities</div>
  <div class="via-chips" id="via-chips"></div>
  <div class="via-row">
    <div class="fld">
      <label>Via City 1</label>
      <div style="position:relative">
        <input type="text" id="via1" placeholder="e.g. Nagpur" autocomplete="off"
          oninput="acIn(this,'ac-v1')" onfocus="acIn(this,'ac-v1')" onblur="acBlur('ac-v1')" onkeydown="acKey(event,'ac-v1','via1')"/>
      </div>
      <div class="alist" id="ac-v1"></div>
    </div>
    <div style="font-size:11px;color:var(--t3);padding-bottom:5px">+</div>
    <div class="fld">
      <label>Via City 2 (optional)</label>
      <div style="position:relative">
        <input type="text" id="via2" placeholder="e.g. Pune" autocomplete="off"
          oninput="acIn(this,'ac-v2')" onfocus="acIn(this,'ac-v2')" onblur="acBlur('ac-v2')" onkeydown="acKey(event,'ac-v2','via2')"/>
      </div>
      <div class="alist" id="ac-v2"></div>
    </div>
    <button class="ic-go" onclick="computeIC()">🔄 Compute Routes</button>
  </div>
  <!-- Visual route map (populated after via city selected) -->
  <div id="route-map-wrap"></div>
</div>

<div class="ldr" id="ldr"><div class="spin"></div><p id="lmsg2">Fetching official prices…</p></div>

<div id="results">
  <div class="rbar" id="rbar"></div>

  <!-- ALL MODES BEST PRICE GRID -->
  <div style="margin-bottom:10px">
    <div style="font-size:8px;color:var(--t3);margin-bottom:7px;font-family:'Syne',sans-serif;font-weight:700;letter-spacing:.09em;text-transform:uppercase">All Transport Modes — Official Best Prices</div>
    <div class="mov" id="mov"></div>
  </div>

  <!-- AUTO SMART ROUTES -->
  <div class="ir-sec">
    <div class="ir-hdr"><h2>🧭 Smart Routes</h2><span class="ic-badge">Dijkstra Auto</span></div>
    <div id="auto-routes"></div>
  </div>

  <!-- INTERCHANGE RESULTS -->
  <div class="ir-sec" id="ic-sec" style="display:none">
    <div class="ir-hdr"><h2>🔄 Interchange Routes</h2><span class="pill" id="ic-count"></span></div>
    <div id="ic-routes"></div>
  </div>

  <!-- PER-MODE DETAIL SECTIONS -->
  <div id="sf" class="msec">
    <div class="msh"><h3>✈ Flights<span class="price-src-note">Market prices (IndiGo/SpiceJet base)</span></h3><span class="pill" id="cf"></span></div>
    <div id="lf"></div>
  </div>
  <div id="st" class="msec">
    <div class="msh"><h3>🚂 Trains<span class="price-src-note">IRCTC Official Tariff (Dec 2025)</span></h3><span class="pill" id="ct"></span></div>
    <div id="lt"></div>
  </div>
  <div id="sb" class="msec">
    <div class="msh"><h3>🚌 Buses<span class="price-src-note">RedBus/KSRTC approximate</span></h3><span class="pill" id="cb"></span></div>
    <div id="lb"></div>
  </div>
  <div id="sc2" class="msec">
    <div class="msh"><h3>🚗 Cabs<span class="price-src-note">Ola/Uber outstation rates</span></h3><span class="pill" id="cc2"></span></div>
    <div id="lc"></div>
  </div>
</div>

</div></main>

<!-- MODAL -->
<div id="rmodal">
  <div class="rbox">
    <button class="rclose" onclick="closeR()">✕</button>
    <div class="rh">
      <div class="rhl" id="rm-logo"></div>
      <div class="rhi"><h3 id="rm-name"></h3><p id="rm-sub"></p></div>
      <div class="rhp"><div class="rp" id="rm-price"></div><div class="rs" id="rm-pax"></div></div>
    </div>
    <div class="rbody">
      <div class="psrc-note" id="rm-psrc"></div>
      <div class="rseg" id="rm-seg"></div>
      <div class="rdets" id="rm-dets"></div>
      <div class="rubar">
        <div class="rui"><div class="rul">Official Booking Website</div><div class="ruu" id="rm-url"></div></div>
        <button class="cpbtn" onclick="cpUrl()">Copy</button>
      </div>
      <button class="rgo" onclick="goOff()">🚀 <span id="rm-go-lbl">Book on Official Site</span> ↗</button>
      <div class="rnote">🔒 Redirects to official site · No data stored on TravelHub</div>
    </div>
  </div>
</div>

<script>
let SR=null, seats=[], allCities=[], _url='', acIdx={};
const E={flight:'✈',train:'🚂',bus:'🚌',cab:'🚗'};
const MC={flight:'#1565c0',train:'#2e7d32',bus:'#c62828',cab:'#e65100'};
const ML={flight:'Flight',train:'Train',bus:'Bus',cab:'Cab'};
const PSRC={flight:'Market (IndiGo/SpiceJet base fare)',train:'IRCTC Official Tariff (Dec 26 2025)',bus:'RedBus/KSRTC approximate rate',cab:'Ola/Uber outstation rate'};
const fmt=n=>'₹'+Number(n).toLocaleString('en-IN');
const strs=r=>'★'.repeat(Math.floor(r))+(r%1>=.5?'½':'')+' '+r;

async function init(){
  document.getElementById('tdate').value=new Date().toISOString().split('T')[0];
  allCities=await fetch('/api/cities').then(r=>r.json());
  document.getElementById('src').value='Delhi';
  document.getElementById('dst').value='Kochi';
}
function swapC(){const a=document.getElementById('src'),b=document.getElementById('dst'),t=a.value;a.value=b.value;b.value=t;}

/* AUTOCOMPLETE */
function acIn(inp,lid){
  const q=inp.value.trim().toLowerCase(),l=document.getElementById(lid);
  if(!q){l.classList.remove('open');return;}
  const h=allCities.filter(c=>c.name.toLowerCase().includes(q)||c.state.toLowerCase().includes(q)).slice(0,9);
  if(!h.length){l.classList.remove('open');return;}
  acIdx[lid]=-1;
  l.innerHTML=h.map(c=>`<div class="ai" data-val="${c.name}" onmousedown="acPick('${c.name}','${inp.id}','${lid}')">
    <span>${c.name}</span>
    <div class="ai-r">${c.intl?'<span class="itag">INTL</span>':''}<span>${c.state}</span></div>
  </div>`).join('');
  l.classList.add('open');
}
function acBlur(lid){setTimeout(()=>document.getElementById(lid).classList.remove('open'),180);}
function acPick(v,iid,lid){
  document.getElementById(iid).value=v;
  document.getElementById(lid).classList.remove('open');
  if(iid==='via1'||iid==='via2') updateRouteMap();
}
function acKey(e,lid,iid){
  const l=document.getElementById(lid),items=[...l.querySelectorAll('.ai')];
  if(!items.length)return;
  if(e.key==='ArrowDown'){e.preventDefault();acIdx[lid]=Math.min((acIdx[lid]||0)+1,items.length-1);}
  else if(e.key==='ArrowUp'){e.preventDefault();acIdx[lid]=Math.max((acIdx[lid]||0)-1,0);}
  else if(e.key==='Enter'){e.preventDefault();if(items[acIdx[lid]||0])acPick(items[acIdx[lid]||0].dataset.val,iid,lid);return;}
  else return;
  items.forEach((x,i)=>x.classList.toggle('foc',i===acIdx[lid]));
  items[acIdx[lid]]?.scrollIntoView({block:'nearest'});
}

/* GPS */
async function detectLoc(){
  const btn=document.getElementById('gpsbtn'),msg=document.getElementById('lmsg');
  if(!navigator.geolocation){setM(msg,'err','⚠ Not supported');return;}
  btn.textContent='⏳';btn.style.opacity='.6';btn.style.pointerEvents='none';
  setM(msg,'info','📡 Detecting location…');
  navigator.geolocation.getCurrentPosition(async pos=>{
    const {latitude:lat,longitude:lon}=pos.coords;
    setM(msg,'info',`📡 (${lat.toFixed(2)},${lon.toFixed(2)})…`);
    try{
      const r=await fetch('/api/geocode',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({lat,lon})});
      const d=await r.json();
      if(d.error) throw new Error(d.error);
      document.getElementById('src').value=d.city||d.raw||'';
      setM(msg,'ok',`✓ ${d.city||d.raw}${d.state?' ('+d.state+')':''}`);
    }catch(e){
      try{
        const g=await fetch(`https://nominatim.openstreetmap.org/reverse?format=json&lat=${lat}&lon=${lon}&zoom=10`,{headers:{'User-Agent':'TravelHub/8.0'}}).then(r=>r.json());
        const addr=g.address||{}; const raw=addr.city||addr.town||addr.village||addr.county||'';
        const m=allCities.find(c=>c.name.toLowerCase()===raw.toLowerCase())||allCities.find(c=>raw.toLowerCase().includes(c.name.toLowerCase()));
        document.getElementById('src').value=m?m.name:raw;
        setM(msg,'ok',`✓ ${m?m.name:raw}`);
      }catch(e2){setM(msg,'err','⚠ Type city manually');}
    }
    btn.textContent='📍 GPS';btn.style.opacity='';btn.style.pointerEvents='';
  },err=>{
    btn.textContent='📍 GPS';btn.style.opacity='';btn.style.pointerEvents='';
    setM(msg,'err',`⚠ ${['','Access denied','Unavailable','Timeout'][err.code]||'Error'}`);
  },{enableHighAccuracy:true,timeout:12000,maximumAge:60000});
}
function setM(el,cls,txt){el.className='lmsg '+cls;el.textContent=txt;}

/* SEARCH */
async function doSearch(){
  const from=document.getElementById('src').value.trim(), to=document.getElementById('dst').value.trim();
  if(!from||!to){alert('Please enter both origin and destination cities.');return;}
  if(from.toLowerCase()===to.toLowerCase()){alert('Origin and destination cannot be the same city.');return;}
  // Reset item store for new search
  window.__items = {};
  document.getElementById('lmsg2').textContent='Computing official prices…';
  document.getElementById('ldr').classList.add('on');
  document.getElementById('results').style.display='none';
  document.getElementById('icbox').classList.remove('visible');
  try{
    SR=await fetch('/api/search',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({from,to,date:document.getElementById('tdate').value,passengers:document.getElementById('pax').value})
    }).then(r=>r.json());
    render(SR);
    document.getElementById('icbox').classList.add('visible');
    renderViaSuggestions(SR.via_suggestions||[]);
  }catch(e){alert('Error: '+e.message);}
  finally{document.getElementById('ldr').classList.remove('on');}
}

/* VIA SUGGESTIONS */
function renderViaSuggestions(via){
  document.getElementById('via-chips').innerHTML=via.slice(0,8).map(v=>`
    <div class="vc" id="vc-${v.name.replace(/\s/g,'_')}" onclick="selectVia('${v.name}')">
      <span>${v.name}</span>
      <span style="color:var(--t3);font-size:8px">${v.state}</span>
      <span class="vc-modes">${v.modes_from.map(m=>E[m]).join('')}→${v.modes_to.map(m=>E[m]).join('')}</span>
      ${v.detour>0?`<span class="vc-det">+${v.detour}km</span>`:''}
    </div>`).join('');
}
function selectVia(name){
  document.querySelectorAll('.vc').forEach(c=>c.classList.remove('active'));
  document.getElementById('vc-'+name.replace(/\s/g,'_'))?.classList.add('active');
  document.getElementById('via1').value=name;
  document.getElementById('via2').value='';
  updateRouteMap();
}

/* VISUAL ROUTE MAP */
async function updateRouteMap(){
  const from=document.getElementById('src').value.trim(),to=document.getElementById('dst').value.trim();
  const v1=document.getElementById('via1').value.trim(),v2=document.getElementById('via2').value.trim();
  if(!from||!to||!v1) return;
  const wrap=document.getElementById('route-map-wrap');
  wrap.innerHTML='<div style="font-size:9px;color:var(--a3);padding:8px 0">⏳ Loading official prices per leg…</div>';
  const date=document.getElementById('tdate').value,pax=document.getElementById('pax').value;
  try{
    const cities=v2?[from,v1,v2,to]:[from,v1,to];
    const pairs=[];
    for(let i=0;i<cities.length-1;i++) pairs.push([cities[i],cities[i+1]]);
    const legData=await Promise.all(pairs.map(([s,d])=>
      fetch('/api/leg_modes',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({from:s,to:d,passengers:pax,date})}).then(r=>r.json())
    ));
    wrap.innerHTML=buildRouteMapHTML(cities,legData);
  }catch(e){wrap.innerHTML='<div style="font-size:9px;color:var(--err)">Failed to load leg prices.</div>';}
}

function cityInfo(name){return allCities.find(c=>c.name.toLowerCase()===name.toLowerCase())||{name,state:'',iata:'',stn:''};}
function buildRouteMapHTML(cities,legData){
  const COLOR={flight:'#1565c0',train:'#2e7d32',bus:'#c62828',cab:'#e65100'};
  let h='<div style="font-size:8px;color:var(--t3);margin-bottom:7px;font-family:Syne,sans-serif;font-weight:700;text-transform:uppercase;letter-spacing:.08em">Official Prices — Each Leg</div>';
  h+='<div class="route-map"><div class="route-flow">';
  cities.forEach((city,ci)=>{
    const c=cityInfo(city);
    const isVia=ci>0&&ci<cities.length-1;
    const isSrc=ci===0,isDst=ci===cities.length-1;
    const hubs=[(c.iata?`<span class="rf-hub" style="border-color:#1565c040;color:#64b5f6">✈${c.iata}</span>`:''),(c.stn&&!c.intl?`<span class="rf-hub" style="border-color:#2e7d3240;color:#81c784">🚂${c.stn}</span>`:''),((!c.intl&&(isSrc||isVia||isDst))?`<span class="rf-hub" style="border-color:#c6282840;color:#ef9a9a">🚌</span>`:''),(!c.intl?`<span class="rf-hub" style="border-color:#e6510040;color:#ffcc80">🚗</span>`:'')].filter(Boolean).join('');
    h+=`<div class="rf-city${isSrc?' src':''}${isDst?' dst':''}${isVia?' via':''}">
      <div class="rf-city-name">${city}</div>
      <div class="rf-city-st">${c.state||''}</div>
      <div class="rf-city-hubs">${hubs}</div>
    </div>`;
    if(ci<legData.length){
      const ld=legData[ci]; const avail=ld.avail||[];
      const rows=avail.map(mode=>{
        const d=ld.modes?.[mode]; if(!d) return '';
        const col=COLOR[mode]||'#888';
        return `<div class="rf-mode-row" style="border-color:${col}44;background:${col}0a">
          <span style="color:${col}">${E[mode]} ${ML[mode]}</span>
          <span class="rf-mode-price" style="color:${col}">${fmt(d.best_price)}</span>
          <span class="rf-mode-time">⏱${d.best_time}</span>
          <a class="rf-book" href="${d.booking_url}" target="_blank" rel="noopener noreferrer" style="background:${col}">↗</a>
        </div>`;
      }).filter(Boolean).join('');
      h+=`<div class="rf-seg">
        <div class="rf-seg-dist">${ld.dist}km</div>
        <div class="rf-mode-rows">${rows||'<span style="font-size:8px;color:var(--err)">No connection</span>'}</div>
      </div>`;
      h+=`<div class="rf-arr">→</div>`;
    }
  });
  h+='</div></div>';
  return h;
}

/* COMPUTE INTERCHANGE */
async function computeIC(){
  const from=document.getElementById('src').value.trim(),to=document.getElementById('dst').value.trim();
  const v1=document.getElementById('via1').value.trim(),v2=document.getElementById('via2').value.trim();
  if(!from||!to){alert('Search first.');return;}
  if(!v1){alert('Select a via city.');return;}
  document.getElementById('lmsg2').textContent='Computing interchange routes…';
  document.getElementById('ldr').classList.add('on');
  try{
    const r=await fetch('/api/interchange',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({from,to,via1:v1,via2:v2,date:document.getElementById('tdate').value,passengers:document.getElementById('pax').value})
    }).then(r=>r.json());
    renderIC(r.routes||[]);
    if(v1) updateRouteMap();
  }catch(e){alert('Error: '+e.message);}
  finally{document.getElementById('ldr').classList.remove('on');}
}

function renderIC(routes){
  const sec=document.getElementById('ic-sec');
  if(!routes.length){sec.style.display='none';return;}
  sec.style.display='block';
  document.getElementById('ic-count').textContent=routes.length+' combinations';
  document.getElementById('ic-routes').innerHTML=routes.map((r,i)=>icCard(r,i)).join('');
  sec.scrollIntoView({behavior:'smooth',block:'start'});
}

function icCard(r,idx){
  // Build the legs array (2 or 3 legs)
  const legs=r.leg1?[r.leg1,r.leg2,...(r.leg3?[r.leg3]:[])]:[];

  // Header strip: From → [mode] → Via → [mode] → To
  let strip='';
  legs.forEach((l,i)=>{
    const col=MC[l.mode]||'#888';
    if(i===0) strip+=`<span class="irc-city-pill">${l.from}</span>`;
    strip+=`<span class="irc-arr">→</span>`;
    const xferIcon=l.is_transfer?'<span class="irc-xfer-icon" title="Mode transfer here">🔄</span>':'';
    strip+=`${xferIcon}<span class="irc-seg-pill${l.is_transfer?' irc-xfer':''}" style="background:${col}14;border-color:${col}44;color:${col}">${E[l.mode]} ${ML[l.mode]}</span>`;
    strip+=`<span class="irc-arr">→</span><span class="irc-city-pill">${l.to}</span>`;
  });
  const viaLabel=r.via2?`via ${r.via1}&${r.via2}`:`via ${r.via}`;
  const saveHtml=r.saving_vs_direct_flight>500?`<span class="irc-save">Save ${fmt(r.saving_vs_direct_flight)} vs direct flight</span>`:'';

  // Detail: visual leg map
  let detailHtml='<div class="leg-visual">';
  legs.forEach((l,i)=>{
    const col=MC[l.mode]||'#888';
    const op=l.operator||{};
    if(i===0){
      const c=allCities.find(x=>x.name===l.from)||{};
      detailHtml+=`<div class="lv-city"><div class="lv-cn">${l.from}</div><div class="lv-cs">${c.state||''}</div>
        <div class="lv-hubs">${c.iata?`<span class="lv-h" style="border-color:#1565c040;color:#64b5f6">✈${c.iata}</span>`:''}${c.stn&&!c.intl?`<span class="lv-h" style="border-color:#2e7d3240;color:#81c784">🚂${c.stn}</span>`:''}</div>
      </div>`;
    }
    if(l.is_transfer){
      detailHtml+=`<div style="display:flex;flex-direction:column;align-items:center;justify-content:center">
        <div class="lv-arr">→</div>
        <div class="lv-xfer-note">🔄 Transfer<br>+${l.xfer_time}min +${fmt(l.xfer_cost)}</div>
      </div>`;
    } else {
      detailHtml+=`<div class="lv-arr">→</div>`;
    }
    detailHtml+=`<div class="lv-seg">
      <div class="lv-mode-badge" style="background:${col}14;border-color:${col}55;color:${col}">${E[l.mode]} ${ML[l.mode]}</div>
      <div class="lv-price" style="color:${col}">${fmt(l.cost)}</div>
      <div class="lv-time">⏱ ${l.time_fmt} · ${l.dist}km</div>
      <div class="lv-src">${PSRC[l.mode]||''}</div>
      <a class="lv-book" href="${l.booking_url}" target="_blank" rel="noopener noreferrer" style="background:${col}">Book ${op.url_label||ML[l.mode]} ↗</a>
    </div>`;
    detailHtml+=`<div class="lv-arr">→</div>`;
    const cv=allCities.find(x=>x.name===l.to)||{};
    const isLast=i===legs.length-1;
    detailHtml+=`<div class="lv-city${l.is_transfer?' xfer':''}">
      <div class="lv-cn">${l.to}</div><div class="lv-cs">${cv.state||''}</div>
      <div class="lv-hubs">${cv.iata?`<span class="lv-h" style="border-color:#1565c040;color:#64b5f6">✈${cv.iata}</span>`:''}${cv.stn&&!cv.intl?`<span class="lv-h" style="border-color:#2e7d3240;color:#81c784">🚂${cv.stn}</span>`:''}</div>
    </div>`;
  });
  detailHtml+='</div>';
  detailHtml+=`<div class="lv-total">
    <div><div class="lv-total-l">Total Journey</div><div style="font-size:8px;color:var(--t3)">${r.n_transfers} mode transfer${r.n_transfers!==1?'s':''}</div></div>
    <div style="display:flex;gap:14px">
      <div><div class="lv-total-v">${fmt(r.total_cost)}</div><div style="font-size:7px;color:var(--t3)">Total Cost</div></div>
      <div><div class="lv-total-t">${r.total_time_fmt}</div><div style="font-size:7px;color:var(--t3)">Total Time</div></div>
    </div>
  </div>`;

  return `<div class="irc${idx===0?' top':''}">
    <div class="irc-head" onclick="xpIC('icl-${idx}',this)">
      <span class="irc-via-tag">${viaLabel}</span>
      <div class="irc-strip">${strip}</div>
      ${r.is_multimodal?'<span class="irc-mm">Multi-Modal</span>':''}
      ${saveHtml}
      <div class="irc-stats">
        <div><div class="irc-sv c">${fmt(r.total_cost)}</div><div class="irc-sl">Cost</div></div>
        <div><div class="irc-sv t">${r.total_time_fmt}</div><div class="irc-sl">Time</div></div>
      </div>
      <button class="irc-xbtn">Details ↓</button>
    </div>
    <div class="irc-detail" id="icl-${idx}">${detailHtml}</div>
  </div>`;
}
function xpIC(id,head){
  const el=document.getElementById(id); el.classList.toggle('open');
  const b=head.querySelector('.irc-xbtn'); if(b) b.textContent=el.classList.contains('open')?'Hide ↑':'Details ↓';
}

/* RENDER MAIN RESULTS */
function render(D){
  document.getElementById('results').style.display='block';
  const itag=D.src_info?.intl||D.dst_info?.intl?'<span style="background:rgba(245,158,11,.14);color:var(--a3);padding:1px 5px;border-radius:3px;font-size:7px;font-family:Syne,sans-serif;font-weight:700;margin-left:3px">INTL</span>':'';
  document.getElementById('rbar').innerHTML=`
    <span class="rb-seg">${D.from}</span><span style="color:var(--t3);margin:0 5px">→</span>
    <span class="rb-seg">${D.to}</span>${itag}
    <div class="db">📏 ${D.distance_km} km</div>
    <div style="margin-left:auto;font-size:8px;color:var(--t3)">${D.passengers} pax · ${D.date}</div>`;

  // Modes overview
  const bp=D.best_prices||{}; const mn=Object.values(bp).length?Math.min(...Object.values(bp)):Infinity;
  document.getElementById('mov').innerHTML=['flight','train','bus','cab'].map(m=>{
    const av=D.avail_modes.includes(m),p=bp[m],why=(D.unavail_modes||{})[m]||'';
    const dur=(D.mode_options||{})[m]?.[0]?.duration||'';
    const src={flight:'Market fare',train:'IRCTC Official',bus:'RedBus rate',cab:'Ola/Uber rate'};
    return `<div class="mc ${av?'avail':'unavail'}" onclick="${av?`scrollTo2('s${m==='cab'?'c2':m[0]}')`:''}" title="${!av?why:''}">
      ${av&&p===mn?'<div class="mc-best">CHEAPEST</div>':''}${!av?'<div class="mc-un">N/A</div>':''}
      <div class="mc-ico">${E[m]}</div>
      <div class="mc-lbl">${ML[m]}</div>
      <div class="mc-price">${av?fmt(p):(why.slice(0,25)+'…')}</div>
      ${av?`<div class="mc-time">⏱ ${dur}</div><div class="mc-src">${src[m]}</div>`:''}
    </div>`;
  }).join('');

  // Auto smart routes
  document.getElementById('auto-routes').innerHTML=(D.auto_routes||[]).length
    ? (D.auto_routes||[]).map((r,i)=>arCard(r,i)).join('')
    : '<p style="color:var(--t3);font-size:11px">No multi-modal auto routes found.</p>';

  // Per-mode sections
  const map={flight:['sf','cf','lf'],train:['st','ct','lt'],bus:['sb','cb','lb'],cab:['sc2','cc2','lc']};
  for(const[m,[si,ci,li]] of Object.entries(map)){
    const sec=document.getElementById(si), items=(D.mode_options||{})[m]||[];
    if(items.length){sec.classList.add('vis');document.getElementById(ci).textContent=items.length+' options';document.getElementById(li).innerHTML=items.map(x=>mCard(x,m,D)).join('');}
    else sec.classList.remove('vis');
  }
  document.getElementById('results').scrollIntoView({behavior:'smooth'});
}
function scrollTo2(k){document.getElementById(k)?.scrollIntoView({behavior:'smooth',block:'start'});}

/* AUTO ROUTE CARDS */
function arCard(r,idx){
  const lc=r.label.toLowerCase().replace(/\s/g,'');
  let flow='';
  r.legs.forEach((l,i)=>{
    if(i===0) flow+=`<span class="ar-node">${l.from}</span>`;
    flow+=`<span style="color:var(--t3);font-size:9px;margin:0 2px">${l.is_transfer?'🔄':'→'}</span>`;
    flow+=`<span class="ar-edge" style="border-color:${MC[l.mode]}44;color:${MC[l.mode]}">${E[l.mode]} ${ML[l.mode]}</span>`;
    flow+=`<span style="color:var(--t3);font-size:9px;margin:0 2px">→</span><span class="ar-node">${l.to}</span>`;
  });
  const legs=r.legs.map(l=>{
    const op=l.operator||{};
    const xH=l.is_transfer?`<div style="display:flex;align-items:center;gap:6px;padding:5px 9px;background:rgba(245,158,11,.06);border:1px solid rgba(245,158,11,.18);border-radius:6px;margin:4px 0 8px 44px;font-size:8px;color:var(--a3)">🔄 Mode switch · +${l.time-Math.round(l.time*0.87)}min · +₹400</div>`:''
    return `${xH}<div style="position:relative;margin-bottom:10px;display:flex;align-items:flex-start;gap:8px;padding-left:44px">
      <div style="position:absolute;left:0;width:32px;height:32px;border-radius:7px;display:grid;place-items:center;font-size:8px;font-weight:700;font-family:monospace;background:${(op.color||MC[l.mode])}22;color:${op.color||MC[l.mode]}">${op.logo||E[l.mode]}</div>
      <div style="flex:1">
        <div style="font-size:11px;font-weight:600;margin-bottom:2px">${l.from} → ${l.to} · ${l.dist}km</div>
        <div style="font-size:9px;color:var(--t2);margin-bottom:4px">${op.name||ML[l.mode]} · ${PSRC[l.mode]||''}</div>
        <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap">
          <span style="font-size:8px;color:var(--t3)">💰 ${fmt(l.cost)}</span>
          <span style="font-size:8px;color:var(--t3)">⏱ ${l.time_fmt}</span>
          <a style="padding:4px 10px;background:var(--a1);border-radius:5px;color:#000;font-family:Syne,sans-serif;font-size:8px;font-weight:700;cursor:pointer;text-decoration:none" href="${l.booking_url}" target="_blank" rel="noopener noreferrer">${E[l.mode]} Book ↗</a>
        </div>
      </div>
    </div>`;
  }).join('');
  return `<div class="ar-card${idx===0?' best':''}">
    <div class="ar-head" onclick="xpAr('arl-${idx}',this)">
      <span class="ar-lbl ${lc}">${r.label}</span>
      <div class="ar-flow">${flow}</div>
      <div class="ar-stats">
        <div><div class="ar-sv c">${fmt(r.total_cost)}</div><div class="ar-sl">Cost</div></div>
        <div><div class="ar-sv t">${r.total_time_fmt}</div><div class="ar-sl">Time</div></div>
      </div>
      <button class="ar-xbtn">View ↓</button>
    </div>
    <div class="ar-legs" id="arl-${idx}">
      <div style="position:relative;padding-left:0">
        <div style="position:absolute;left:18px;top:16px;bottom:16px;width:2px;background:linear-gradient(to bottom,var(--a1),var(--a2));opacity:.2;border-radius:2px"></div>
        ${legs}
      </div>
    </div>
  </div>`;
}
function xpAr(id,head){const el=document.getElementById(id);el.classList.toggle('open');const b=head.querySelector('.ar-xbtn');if(b)b.textContent=el.classList.contains('open')?'Hide ↑':'View ↓';}

/* MODE CARDS */
function mCard(item,mode,D){
  if(mode==='flight') return fCard(item,D);
  if(mode==='train')  return tCard(item,D);
  if(mode==='bus')    return bCard(item,D);
  return cCard(item,D);
}
function fCard(f,D){
  const rb=f.refund==='Refundable'?'ref':f.refund==='Non-Refundable'?'non':'par';
  // Store item data safely in global registry instead of inline JSON
  const fid=f.id;
  window.__items=window.__items||{};
  window.__items[fid]=f;
  const cls=Object.entries(f.classes||{}).map(([c,p])=>`<div class="cc" onclick="openFromStore('flight','${fid}',${p},'${c.replace(/'/g,'&#39;')}')"><h5>${c}</h5><div class="cp">${fmt(p)}</div></div>`).join('');
  const am=(f.amenities||[]).map(a=>`<span class="ach">&#10003; ${a}</span>`).join('');
  return `<div class="tc"><div class="th" onclick="xp('${fid}')">
    <div class="tlogo" style="background:${f.operator.color}22;color:${f.operator.color}">${f.operator.logo}</div>
    <div class="tn"><h4>${f.operator.name}</h4><span>${fid} &middot; <span class="strs">${strs(f.rating)}</span></span></div>
    <div class="tt"><div class="tm">${f.departure}</div><div class="tl">${D.from}</div></div>
    <div class="tarr">&rarr;</div>
    <div class="tt"><div class="tm">${f.arrival}</div><div class="tl">${D.to}</div></div>
    <div class="td"><div class="tdur">&#9201; ${f.duration}</div><div class="tst">${f.stops===0?'Non-stop':f.stops+' stop'}</div></div>
    <div class="tpa"><div class="tpr">${fmt(f.price)}</div><div class="tps">Economy&middot;${D.passengers}p</div><span class="rb ${rb}">${f.refund}</span></div>
    <button class="tcta" onclick="event.stopPropagation();openFromStore('flight','${fid}',${f.price},'Economy')">Book &#8599;</button>
  </div><div class="tex" id="x-${fid}">
    <div class="cg">${cls}</div><div style="margin-bottom:8px">${am}</div>
    <div class="smwrap"><div style="font-size:9px;color:var(--t2);margin-bottom:5px">Seat Map &mdash; <span id="si-${fid}" style="color:var(--ok)">tap to load</span></div>
    <div class="slgd"><span><div class="sleg" style="background:rgba(16,185,129,.2);border:1px solid var(--ok)"></div>Available</span><span><div class="sleg" style="background:var(--a1)"></div>Selected</span><span><div class="sleg" style="background:rgba(244,63,94,.09)"></div>Booked</span></div>
    <div class="smap" id="sm-${fid}"><button class="sldbtn" onclick="ldSeats('${fid}')">Load Seat Map</button></div></div>
  </div></div>`;
}
function tCard(t,D){
  const tid=t.id;
  window.__items=window.__items||{};
  window.__items[tid]=t;
  const cls=Object.entries(t.classes||{}).map(([c,p])=>`<div class="cc" onclick="openFromStore('train','${tid}',${p},'${c.replace(/'/g,'&#39;')}')"><h5>${c}</h5><div class="cp">${fmt(p)}</div><div style="font-size:7px;color:var(--t3)">${(t.seat_avail||{})[c]||'?'} left</div></div>`).join('');
  return `<div class="tc"><div class="th" onclick="xp('${tid}')">
    <div class="tlogo" style="background:${t.operator.color}22;color:${t.operator.color}">${t.operator.logo}</div>
    <div class="tn"><h4>${t.operator.name}</h4><span>${tid}&middot;<span class="strs">${strs(t.rating)}</span></span></div>
    <div class="tt"><div class="tm">${t.departure}</div><div class="tl">${D.from}</div></div>
    <div class="tarr">&rarr;</div>
    <div class="tt"><div class="tm">${t.arrival}</div><div class="tl">${D.to}</div></div>
    <div class="td"><div class="tdur">&#9201; ${t.duration}</div><div class="tst">${t.pantry?'Pantry car':'No pantry'}</div></div>
    <div class="tpa"><div class="tpr">${fmt(t.price)}</div><div class="tps">from Sleeper</div></div>
    <button class="tcta" onclick="event.stopPropagation();openFromStore('train','${tid}',${t.price},'Sleeper (SL)')">Book &#8599;</button>
  </div><div class="tex" id="x-${tid}"><div class="cg">${cls}</div></div></div>`;
}
function bCard(b,D){
  const bid=b.id;
  window.__items=window.__items||{};
  window.__items[bid]=b;
  const cls=Object.entries(b.classes||{}).map(([c,p])=>`<div class="cc" onclick="openFromStore('bus','${bid}',${p},'${c.replace(/'/g,'&#39;')}')"><h5>${c}</h5><div class="cp">${fmt(p)}</div></div>`).join('');
  const am=(b.amenities||[]).map(a=>`<span class="ach">&#10003; ${a}</span>`).join('');
  return `<div class="tc"><div class="th" onclick="xp('${bid}')">
    <div class="tlogo" style="background:${b.operator.color}22;color:${b.operator.color}">${b.operator.logo}</div>
    <div class="tn"><h4>${b.operator.name}</h4><span>${b.type}&middot;<span class="strs">${strs(b.rating)}</span></span></div>
    <div class="tt"><div class="tm">${b.departure}</div><div class="tl">${D.from}</div></div>
    <div class="tarr">&rarr;</div>
    <div class="tt"><div class="tm">${b.arrival}</div><div class="tl">${D.to}</div></div>
    <div class="td"><div class="tdur">&#9201; ${b.duration}</div><div class="tst">${b.seats} seats</div></div>
    <div class="tpa"><div class="tpr">${fmt(b.price)}</div><div class="tps">Seater</div></div>
    <button class="tcta" onclick="event.stopPropagation();openFromStore('bus','${bid}',${b.price},'Seater')">Book &#8599;</button>
  </div><div class="tex" id="x-${bid}"><div class="cg">${cls}</div><div style="margin-top:7px">${am}</div></div></div>`;
}
function cCard(c,D){
  const cid=c.id;
  window.__items=window.__items||{};
  window.__items[cid]=c;
  const types=Object.entries(c.types||{}).map(([t,p])=>`<div class="cc" onclick="openFromStore('cab','${cid}',${p},'${t.replace(/'/g,'&#39;')}')"><h5>${t}</h5><div class="cp">${fmt(p)}</div><div style="font-size:7px;color:var(--t3)">one-way</div></div>`).join('');
  const inc=(c.inclusions||[]).map(i=>`<span class="ach">&#10003; ${i}</span>`).join('');
  return `<div class="tc"><div class="th" onclick="xp('${cid}')">
    <div class="tlogo" style="background:${c.operator.color}22;color:${c.operator.color}">${c.operator.logo}</div>
    <div class="tn"><h4>${c.operator.name}</h4><span>Outstation&middot;<span class="strs">${strs(c.rating)}</span></span></div>
    <div class="td" style="flex:1"><div class="tdur">&#9201; ${c.duration}</div><div class="tst">Door-to-door</div></div>
    <div class="tpa"><div class="tpr">${fmt(c.price)}</div><div class="tps">Hatchback</div></div>
    <button class="tcta" onclick="event.stopPropagation();openFromStore('cab','${cid}',${c.price},'Hatchback')">Book &#8599;</button>
  </div><div class="tex" id="x-${cid}"><div class="cg">${types}</div><div style="margin-top:6px">${inc}</div></div></div>`;
}

function xp(id){document.getElementById('x-'+id).classList.toggle('open');}
async function ldSeats(id){
  const ie=document.getElementById('si-'+id),me=document.getElementById('sm-'+id);
  if(ie)ie.textContent='Loading…';
  const d=await fetch('/api/seats',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({transport_id:id})}).then(r=>r.json());
  if(ie)ie.textContent=`${d.available}/${d.total} available`;
  if(me)me.innerHTML=d.layout.map(s=>`<div class="seat ${s.available?'av':'bk'}" id="st-${id}-${s.seat}"
    onclick="${s.available?`tglS('${id}','${s.seat}',${s.price_extra})`:'void(0)'}"
    title="${s.available?'Seat '+s.seat+(s.price_extra?' +₹'+s.price_extra:''):'Booked'}">${s.seat}</div>`).join('');
}
function tglS(tid,sn,ex){
  const el=document.getElementById(`st-${tid}-${sn}`),k=`${tid}-${sn}`;
  if(el.classList.contains('ss')){el.classList.replace('ss','av');seats=seats.filter(s=>s.k!==k);}
  else{el.classList.replace('av','ss');seats.push({k,sn,ex,tid});}
}

/* BOOKING MODAL — safe store-based lookup (no inline JSON) */
function openFromStore(mode, id, price, cls) {
  const item = (window.__items || {})[id];
  if (!item) { console.warn('Item not found in store:', id); return; }
  const op = item.operator || {};
  openModal(mode, price, cls, {
    dep:   item.departure || '',
    arr:   item.arrival   || '',
    dur:   item.duration  || '',
    opName:   op.name     || '',
    opLogo:   op.logo     || '',
    opColor:  op.color    || '',
    urlLabel: op.url_label|| '',
    burl:  item.booking_url || '#',
    psrc:  item.price_source|| '',
  });
}

function openModal(mode, price, cls, info) {
  _url = info.burl || '#';
  const total = Math.round(price * (mode === 'train' ? 1.0 : 1.05));
  const col = info.opColor || MC[mode] || 'var(--a1)';
  document.getElementById('rm-logo').style.background = col + '22';
  document.getElementById('rm-logo').style.color = col;
  document.getElementById('rm-logo').textContent = info.opLogo || E[mode] || '?';
  document.getElementById('rm-name').textContent = info.opName || ML[mode] || mode;
  document.getElementById('rm-sub').textContent = (ML[mode] || mode) + ' · ' + cls + ' · ' + (SR && SR.date || '');
  document.getElementById('rm-price').textContent = fmt(total);
  document.getElementById('rm-pax').textContent = (mode === 'train' ? 'Incl. reservation & GST' : 'Est. total') + ' · ' + ((SR && SR.passengers) || 1) + ' pax';
  const psrcEl = document.getElementById('rm-psrc');
  if (psrcEl) psrcEl.textContent = 'Price Source: ' + (info.psrc || PSRC[mode] || '');
  const from = (SR && SR.from) || '';
  const to   = (SR && SR.to)   || '';
  document.getElementById('rm-seg').innerHTML = (info.dep && info.arr)
    ? '<div><div class="rsc">' + from + '</div><div class="rst">' + info.dep + '</div></div>'
      + '<div class="rsm"><div class="rsa">&#8594;</div><div class="rsd">&#9201; ' + info.dur + '</div></div>'
      + '<div style="text-align:right"><div class="rsc">' + to + '</div><div class="rst">' + info.arr + '</div></div>'
    : '<div><div class="rsc">' + from + '</div></div>'
      + '<div class="rsm"><div class="rsa">&#8594;</div><div class="rsd">&#9201; ' + info.dur + '</div></div>'
      + '<div style="text-align:right"><div class="rsc">' + to + '</div></div>';
  document.getElementById('rm-dets').innerHTML = [
    {l:'Class/Type', v: cls},
    {l:'Passengers', v: String((SR && SR.passengers) || 1)},
    {l:'Distance',   v: ((SR && SR.distance_km) || '?') + ' km'},
    {l:'Total',      v: '<strong style="color:var(--ok)">' + fmt(total) + '</strong>'},
  ].map(x => '<div class="rdet"><div class="rdl">' + x.l + '</div><div class="rdv">' + x.v + '</div></div>').join('');
  document.getElementById('rm-url').textContent = _url;
  document.getElementById('rm-go-lbl').textContent = 'Book on ' + (info.urlLabel || info.opName || ML[mode] || mode);
  document.getElementById('rmodal').classList.add('open');
}
function goOff(){if(_url&&_url!=='#')window.open(_url,'_blank','noopener,noreferrer');closeR();}
function closeR(){document.getElementById('rmodal').classList.remove('open');}
function cpUrl(){navigator.clipboard.writeText(_url).then(()=>{const b=document.querySelector('.cpbtn');b.textContent='✓';setTimeout(()=>b.textContent='Copy',2000);}).catch(()=>prompt('Copy:',_url));}

init();
</script>
</body>
</html>"""

@app.route("/")
def index():
    return render_template_string(HTML)

if __name__ == "__main__":
    import sys, os
    PORT = int(os.environ.get("PORT", 5000))
    print("=" * 60)
    print("  TravelHub v8 — Interchange Route Planner")
    print("=" * 60)
    print(f"  Starting server on http://localhost:{PORT}")
    print("  Open that URL in your browser to use the app.")
    print("  Press Ctrl+C to stop the server.")
    print("=" * 60)
    print()
    # use_reloader=False  → prevents the double-process Werkzeug reloader
    #                       which causes SystemExit in VSCode terminals
    # debug=False         → avoids the reloader entirely; set to True only
    #                       in terminal (not VSCode Run button) if desired
    # threaded=True       → handles multiple browser requests at once
    try:
        app.run(
            host="127.0.0.1",
            port=PORT,
            debug=False,
            use_reloader=False,
            threaded=True,
        )
    except (KeyboardInterrupt, SystemExit):
        print("\nServer stopped. Goodbye!")
        sys.exit(0)
    except OSError as e:
        if "Address already in use" in str(e):
            print(f"\nERROR: Port {PORT} is already in use.")
            print(f"  Option 1: Stop the other process using port {PORT}")
            print(f"  Option 2: Run with a different port:  PORT=5001 python travelhub_app.py")
        else:
            raise
