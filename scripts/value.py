"""Value-assessment enrichment for Unclaimed lots.

enrich(lot, desc=None, extra=None) sets, for every lot:
  msrp, est ('model' | 'type' | 'category'), qty, year, yearKnown,
  grade, gradeFrom ('listing' | 'title' | 'description' | 'default'), gradeWhy,
  parts (bool), partsWhy, ship ('free' | 'quoted' | 'available' | 'pickup'), shipCost.
The page turns these into a worth estimate and a Good / Fair / Over rating.
"""
import re
import lotparse, datetime

THIS_YEAR = datetime.date.today().year

# ---------- quality signals ----------
PARTS = re.compile(r"\b(parts only|for parts|sold for parts|parts/repair|parts or repair|not working|non[- ]?working|does not work|doesn'?t work|"
                   r"not functional|non[- ]?functional|icloud locked|activation lock(ed)?|locked to owner|carrier locked & blacklisted|blacklisted|"
                   r"no power|won'?t power on|does not power on|bad esn|does not run|doesn'?t run|non[- ]?running|inoperable|won'?t start|"
                   r"engine (seized|locked)|blown engine)\b", re.I)
GRADE_LETTER = re.compile(r"\bgrade\s*([a-d])\b", re.I)
LIKE_NEW = re.compile(r"\b(new in (the )?box|\bnib\b|brand new|factory sealed|sealed|unopened|new with tags|\bnwt\b|never used|unused|like new|mint condition|open box|new/unused|new old stock)\b", re.I)
GOOD = re.compile(r"\b(excellent|very good|good condition|good working|lightly used|minor (wear|scratches|scuffs)|works (great|well)|tested,? (and )?works|"
                  r"fully functional|runs and drives|runs & drives|runs/drives|ready for use|reset and activated|100% battery|battery health:? ?(8[5-9]|9\d|100)%|good with scratches|good)\b", re.I)
FAIR = re.compile(r"\b(fair|heavy (wear|use)|scratch(es|ed)|scuff(s|ed)?|dent(s|ed)?|wear and tear|needs (repair|work|tune[- ]?up|battery)|missing (parts|pieces|charger|cord)|"
                  r"check engine|high (miles|mileage)|runs rough|no charger|no keys?|keys missing|used)\b", re.I)
POOR = re.compile(r"\b(poor|structural damage|does not start|doesn'?t start|won'?t start|will not start|rebuilt salvage|no brakes|must be towed|cracked|shattered|damaged|rust(ed|y)?|bent|water damage|flood|needs (engine|transmission|motor)|salvage title|major damage|heavy damage|torn|broken (screen|glass|frame))\b", re.I)
UNTESTED = re.compile(r"\b(untested|not tested|as[- ]is|unknown condition|sold as is)\b", re.I)
GENERIC = re.compile(r"seller lists it as used/see description|sold as-is by a public agency|see the listing|^$", re.I)

def _grade_from(text):
    """Return (grade, why, parts, partsWhy) found in one piece of text, or None."""
    if not text: return None
    t = text
    m = PARTS.search(t)
    if m: return ('Poor', m.group(0), True, m.group(0))
    g = GRADE_LETTER.search(t)
    if g:
        return ({'a': 'Like new', 'b': 'Good', 'c': 'Fair', 'd': 'Poor'}[g.group(1).lower()], g.group(0), False, None)
    for rx, gr in ((POOR, 'Poor'), (LIKE_NEW, 'Like new'), (FAIR, 'Fair'), (GOOD, 'Good')):
        m = rx.search(t)
        if m:
            # "Good with scratches" style: a good word next to wear words means Good
            if gr == 'Fair' and GOOD.search(t) and re.search(r"good with|minor", t, re.I): return ('Good', GOOD.search(t).group(0), False, None)
            return (gr, m.group(0), False, None)
    if UNTESTED.search(t): return ('As-is', UNTESTED.search(t).group(0), False, None)
    return None

# ---------- quantity ----------
QTY = [re.compile(r"\blot of \(?(\d{1,4})\)?", re.I), re.compile(r"^\((\d{1,4})\)"), re.compile(r"\((\d{1,4})\)\s*[a-z]", re.I),
       re.compile(r"\b(\d{1,4})\+?\s?(?:x|pcs|pieces|piece|units|ct|count|pairs?|sets?)\b", re.I),
       re.compile(r"^(\d{1,3})\s+(?!k\b|kt\b|karat|gb|tb|mm|in\b|ft|v\b|amp|w\b|hp|lb|oz|gal|inch|ton|yd|pc\b)[a-z]", re.I)]
BULK = re.compile(r"\b(bulk|mixed|assorted|misc\.?|miscellaneous|variety|group of|lot\b)\b", re.I)

def quantity(title):
    for rx in QTY:
        m = rx.search(title)
        if m:
            n = int(m.group(1))
            if n == 1: return 1, True
            if 2 <= n <= 2000 and not re.match(r"(19|20)\d\d$", m.group(1)): return n, True
    return (4, False) if BULK.search(title) else (1, False)

# ---------- price tables (US retail when new, per unit) ----------
MODEL = [  # specific models: est='model'
 (r"iphone 17 pro max", 1199), (r"iphone 17 pro", 1099), (r"iphone 17", 799), (r"iphone air", 999), (r"iphone 16 pro max", 1199), (r"iphone 16 pro", 999),
 (r"iphone 16e", 599), (r"iphone 16", 799), (r"iphone 15 pro", 999), (r"iphone 15", 799), (r"iphone 14 pro", 999), (r"iphone 14", 799), (r"iphone 13 pro", 999),
 (r"iphone 13 mini", 699), (r"iphone 13", 799), (r"iphone 12", 799), (r"iphone 11", 699), (r"iphone xr|iphone xs", 749), (r"iphone se", 429), (r"iphone [678]", 549), (r"\biphones?\b", 500),
 (r"galaxy s2[3-6] ultra", 1299), (r"(galaxy |samsung )s2[0-6]", 799), (r"(galaxy )?z ?fold", 1799), (r"(galaxy )?z ?flip", 999), (r"galaxy a\d+", 299), (r"pixel \d+ pro", 999), (r"pixel \d+", 699),
 (r"ipad pros?", 999), (r"ipad airs?", 599), (r"ipad minis?", 499), (r"\bipads?\b", 349), (r"galaxy tab", 449), (r"fire (hd|tablet)|amazon fire", 100), (r"kindle", 120),
 (r"macbook pro", 1999), (r"macbook air", 1099), (r"\bimac\b", 1299), (r"mac mini", 599), (r"surface (laptop|pro|book)", 1099), (r"chromebook", 300),
 (r"thinkpad", 1100), (r"latitude", 1000), (r"elitebook", 1100),
 (r"air ?pods max", 549), (r"air ?pods pro", 249), (r"air ?pods", 129), (r"beats (studio|solo)", 300), (r"bose (quietcomfort|qc|700|nc)", 349), (r"sony wh-1000", 399),
 (r"ps5|playstation 5", 499), (r"xbox series x", 499), (r"xbox series s", 299), (r"switch 2", 449), (r"switch oled", 349), (r"nintendo switch", 299),
 (r"xbox one", 299), (r"ps4|playstation 4", 299), (r"steam deck", 399), (r"meta quest|oculus", 399), (r"dualsense|dualshock|xbox (wireless )?controller", 69),
 (r"apple watch ultra", 799), (r"apple watch", 399), (r"garmin (fenix|epix)", 799), (r"garmin", 300), (r"fitbit", 150),
 (r"gopro", 399), (r"dji (mini|mavic|air|phantom)", 899), (r"canon eos|nikon d\d|sony a\d", 900),
 (r"rolex", 9000), (r"omega", 5500), (r"tag heuer", 2500), (r"breitling", 5000), (r"movado", 700), (r"seiko", 350), (r"citizen", 300), (r"tissot", 600),
 (r"g-?shock|casio", 120), (r"fossil", 150), (r"michael kors", 250), (r"invicta", 120), (r"bulova", 400),
 (r"louis vuitton", 1800), (r"gucci", 1500), (r"coach", 350), (r"kate spade", 300), (r"ray-?ban", 180), (r"oakley", 180),
 (r"dewalt|milwaukee|makita", 220), (r"snap-?on", 400), (r"stihl|husqvarna", 450), (r"honda (eu|generator)", 1200), (r"lincoln electric|miller (welder|bobcat)", 1500),
 (r"motorola (apx|xts|xpr)", 900), (r"zebra", 800), (r"leatherman", 90), (r"yeti", 300), (r"dyson", 500), (r"vitamix", 450), (r"kitchenaid", 400),
 (r"morgan (silver )?dollar|peace (silver )?dollar", 55), (r"silver eagle", 45), (r"walking liberty|franklin|kennedy half|barber half", 18),
 (r"mercury dime|roosevelt dime", 4), (r"washington quarter|standing liberty", 8), (r"proof set|mint set", 20), (r"gold (eagle|coin|buffalo|maple)", 2500),
]
VEH = [
 (r"suburban", 58000), (r"tahoe", 52000), (r"expedition", 55000), (r"durango", 40000), (r"police interceptor|explorer", 42000), (r"f-?150", 42000),
 (r"f-?250|f-?350|f-?450|f-?550", 55000), (r"silverado 1500", 45000), (r"silverado (2500|3500)|sierra (2500|3500)", 55000), (r"silverado|sierra", 45000),
 (r"ram (1500)", 45000), (r"ram (2500|3500|4500|5500)", 55000), (r"charger", 34000), (r"taurus", 32000), (r"impala", 30000), (r"malibu", 25000),
 (r"cruze", 21000), (r"fusion", 24000), (r"camry", 27000), (r"accord", 28000), (r"civic", 24000), (r"corolla", 22000), (r"altima", 26000), (r"sentra", 21000),
 (r"caravan|pacifica|sienna|odyssey", 34000), (r"transit|sprinter|promaster", 45000), (r"e-?350|e-?450|savana|express|econoline", 38000),
 (r"escape|equinox|rav4|cr-?v|rogue|edge|terrain", 31000), (r"wrangler|grand cherokee|cherokee|4runner", 40000), (r"tacoma|colorado|ranger|frontier|canyon", 34000),
 (r"bronco sport", 33000), (r"bronco", 45000), (r"journey", 26000), (r"hemtt|oshkosh", 300000), (r"humvee|hmmwv", 80000), (r"tundra|titan", 50000), (r"prius", 27000), (r"model [3y]", 45000), (r"ford|chevrolet|chevy|dodge|gmc|toyota|nissan|honda|jeep|international|freightliner|mack|kenworth|peterbilt|hyundai|kia|subaru|volkswagen|mazda|buick|cadillac|lincoln|chrysler", 35000), (r"bolt|leaf", 32000), (r"crown victoria", 30000), (r"caprice", 32000), (r"grand marquis|town car", 33000),
]
TYPE = [  # item types: est='type'
 # vehicles & equipment
 (r"fire (truck|engine|apparatus)|pumper|ladder truck|tanker", 450000), (r"ambulance", 150000), (r"garbage truck|refuse|packer", 220000), (r"dump truck", 140000),
 (r"bucket truck|boom truck", 120000), (r"box truck|cube van|step van", 60000), (r"school bus|transit bus|\bbus\b", 110000), (r"street sweeper|sweeper truck", 250000),
 (r"motor ?grader|grader", 250000), (r"excavator", 160000), (r"backhoe", 110000), (r"wheel loader|front end loader|loader", 140000), (r"skid steer", 55000),
 (r"bulldozer|dozer", 200000), (r"\broller\b|compactor", 60000), (r"tractor", 55000), (r"forklift", 30000), (r"zero[- ]turn|riding mower|lawn tractor", 6000),
 (r"groundsmaster|commercial mower|wide area mower", 35000), (r"\bmower\b", 450), (r"trailer", 8000), (r"\bboat\b|pontoon", 25000), (r"motorcycle|harley|kawasaki|suzuki|yamaha", 11000), (r"atv|utv|side by side|gator|polaris", 14000),
 (r"golf cart|utility (cart|vehicle)|workman|mule", 14000), (r"snow ?plow|plow", 7000), (r"pickup|truck", 42000), (r"\bsuv\b", 38000), (r"\bvan\b", 36000), (r"sedan|\bcar\b|coupe", 26000),
 # electronics
 (r"laptops?|notebook", 800), (r"optiplex|elitedesk|prodesk|thinkcentre|\btower\b", 700), (r"desktops?|computers?|\bpc\b|workstation", 700), (r"servers?", 2500), (r"monitors?", 200), (r"tv|television", 450),
 (r"projector", 500), (r"printer|copier", 300), (r"cameras?", 500), (r"lens(es)?", 300), (r"drones?", 600), (r"smart ?phones?|cell ?phones?|phones?", 600),
 (r"tablets?", 300), (r"headphones?|earbuds|headsets?", 120), (r"speakers?|sound ?bar", 150), (r"radios?", 250), (r"routers?|switch(es)?\b|access points?", 150),
 (r"game consoles?|consoles?", 350), (r"video games?", 40), (r"controllers?", 60), (r"smart ?watch", 250), (r"hoverboard|scooter", 350), (r"vacuum", 250),
 # tools
 (r"generators?", 1200), (r"pressure washer", 450), (r"air compressor|compressor", 400), (r"welder", 900), (r"chain ?saw", 350), (r"leaf blower|blower", 220),
 (r"tool ?(box|chest|cabinet)", 450), (r"floor jack|jack stands?|\bjack\b", 150), (r"ladder", 250), (r"pump", 450), (r"drill|impact driver", 160),
 (r"saw", 220), (r"grinder|sander", 120), (r"socket set|wrench|tool set|hand tools?", 120), (r"tools?", 120), (r"dehumidifier", 1500), (r"heater", 250),
 # jewelry & coins
 (r"diamond (ring|engagement)", 1500), (r"(14|18)\s?k(t|arat)? .*ring|gold ring", 450), (r"10\s?k(t|arat)? .*ring", 250), (r"(14|18)\s?k(t)? .*(chain|necklace|bracelet)", 700),
 (r"10\s?k(t)? .*(chain|necklace|bracelet)", 350), (r"(gold|14k|14kt|10k|10kt).*(earring|pendant)", 250), (r"diamond (earrings?|studs?|pendant|bracelet)", 600),
 (r"sterling|\.925|silver (ring|chain|necklace|bracelet|earring|pendant)", 70), (r"watch(es)?", 120), (r"gold[- ]plated|costume|fashion jewelry|beaded", 20),
 (r"rings?|necklaces?|bracelets?|earrings?|pendants?|chains?|jewelry", 40),
 (r"silver dollar", 45), (r"half dollar", 15), (r"quarter", 6), (r"dime", 3), (r"cents?|penny|pennies|nickel", 1), (r"peso|commemorative|crown", 25), (r"coins?", 10),
 # fashion, sports, other
 (r"handbags?|purses?|wallet", 120), (r"sunglasses|eyeglasses", 120), (r"jackets?|coats?", 120), (r"boots", 120), (r"shoes|sneakers|heels", 80),
 (r"dress(es)?", 60), (r"shirts?|t-shirts?|hoodies?|jeans|pants", 35), (r"clothing|apparel", 40),
 (r"e-?bike|electric bike", 1300), (r"bikes?|bicycles?", 450), (r"golf (clubs|set)", 700), (r"(driver|iron|putter|wedge)\b", 250), (r"snowboard|skis?", 450),
 (r"kayak|canoe|paddle ?board", 600), (r"treadmill|elliptical|exercise bike", 1200), (r"fishing (rod|reel|pole)", 120), (r"tents?|camping", 200),
 (r"furniture|desk|chair|table|cabinet|shelving", 250), (r"appliance|refrigerator|freezer|washer|dryer|stove|oven", 900), (r"microwave", 150),
 (r"tires?|wheels?|rims?", 180), (r"batteries|battery", 120), (r"luggage|suitcase|backpack", 120), (r"musical|guitar|keyboard|drum|amplifier", 400),
]
DESC_QTY = re.compile(r"\b(?:qty|quantity|total of|lot of|lot consists of|consists of|includes)\s*[:#\-]?\s*\(?(\d{1,4})\)?(?!\s*(?:%|lbs?|pounds|gal|in\b|inch|ft|feet|mm|cm|v\b|volt|watt|hz|years?|months?|days?|hours?|miles))", re.I)
WATCH_BRANDS = {r"rolex", r"omega", r"tag heuer", r"breitling", r"movado", r"seiko", r"citizen", r"tissot", r"g-?shock|casio", r"fossil", r"invicta", r"bulova"}
CARKEYS = ('pickup', 'suv', r'\bvan', 'sedan', 'motorcycle', 'bus', 'fire (truck', 'ambulance', 'garbage', 'dump truck', 'bucket truck', 'box truck', 'boat')  # TYPE entries only a real vehicle should match
N_VEH_TYPES = next(i for i, (rx, _) in enumerate(TYPE) if rx.startswith('laptops'))
CAT_DEFAULT = {'vehicles': 30000, 'electronics': 200, 'tools': 150, 'jewelry': 60, 'coins': 15, 'fashion': 50, 'sports': 200, 'bikes': 450, 'other': 75}
AGE_DEFAULT = {'vehicles': 10, 'electronics': 3, 'tools': 4, 'jewelry': 6, 'coins': 0, 'fashion': 2, 'sports': 5, 'bikes': 4, 'other': 4}

def estimate(title, cat):
    t = title.lower()
    if cat == 'vehicles' and re.search(r"(\d+'? ?(?:ft )?bed|truck bed|tailgate|bumper|hood|doors?|seats?|engine|transmission|rims?|wheels?|tires?|parts|topper|camper shell|toolbox)\s*(?:only)?\s*$", t):
        cat = 'other'  # "2026 Ford F250 8' Bed" is a truck bed, not a truck
    watchy = cat in ('jewelry', 'fashion') or re.search(r"\bwatch", t)
    for table, est in ((MODEL, 'model'),):
        for rx, p in table:
            if rx in WATCH_BRANDS and not watchy: continue  # "Omega DP25B meter" is not an Omega watch
            if re.search(rx, t): return p, est
    if cat == 'vehicles':
        for rx, p in VEH:
            if re.search(r"\b(" + rx + r")\b", t): return p, 'model'
    real_vehicle = cat == 'vehicles' and (re.search(r"\b(19[5-9]\d|20[0-3]\d)\b", t) or any(re.search(r"\b(" + rx + r")\b", t) for rx, _ in VEH)
                                          or any(re.search(r"\b(" + rx + r")", t) for rx, _ in TYPE[:N_VEH_TYPES]))
    if cat == 'vehicles' and not real_vehicle: cat = 'other'
    for i, (rx, p) in enumerate(TYPE):
        if cat == 'vehicles' and i >= N_VEH_TYPES: break
        if cat != 'vehicles' and i < N_VEH_TYPES and any(k in rx for k in CARKEYS): continue  # a toy or model truck isn't a truck
        if re.search(r"\b(" + rx + r")", t): return p, 'type'
    return CAT_DEFAULT.get(cat, 75), 'category'

def enrich(l, desc=None, extra=None):
    title = l.get('title') or ''
    extra = extra or {}
    # quality: listing condition, then title, then description
    found, src = None, 'default'
    cond = l.get('cond') or ''
    if not GENERIC.search(cond.strip()):
        found = _grade_from(cond); src = 'listing' if found else src
    tf = _grade_from(title)
    if tf and (not found or tf[2] or (found[0] == 'As-is' and tf[0] != 'As-is')): found, src = tf, 'title'
    if desc:
        d = desc[:4000]
        df = _grade_from(d)
        if df and (not found or df[2] or found[0] == 'As-is'): found, src = df, 'description'
    if found:
        l['grade'], why, parts, pwhy = found
        l['gradeWhy'] = why
    else:
        l['grade'] = l.get('grade') or 'As-is'; parts, pwhy = False, None; l['gradeWhy'] = None
        if l.get('gradeFrom') == 'mileage': src = 'mileage'
    l['gradeFrom'] = src
    l['parts'] = bool(parts); l['partsWhy'] = pwhy
    # shipping
    blob = (title + ' ' + (desc or '')[:4000]).lower()
    if extra.get('free') or re.search(r"free shipping", blob): l['ship'], l['shipCost'] = 'free', 0
    elif extra.get('ship') is not None and not extra.get('free'): l['ship'], l['shipCost'] = 'quoted', round(float(extra['ship']), 2)
    elif re.search(r"shipping (is )?available|will ship|can ship", blob): l['ship'], l['shipCost'] = 'available', None
    else: l['ship'], l['shipCost'] = 'pickup', None
    # worth inputs
    if 'est' not in l: l['msrpHand'] = l.get('msrp')  # first pass: remember any earlier hand estimate
    lp = lotparse.parse_lot(title, l.get('cat') or 'other', estimate)
    if l.get('msrpHand') and lp['est'] == 'category' and not lp['assumed'] and lp['qty'] == 1 and len(lp['items']) == 1:
        lp['items'][0].update(unit=l['msrpHand'], est='type'); lp.update(total=l['msrpHand'], est='type')  # keep an earlier hand estimate over a category guess
    # a plural or vague title often leaves the count to the description ("Qty: 12", "lot of 25 units")
    if desc and len(lp['items']) == 1 and (lp['assumed'] or (lp['qty'] == 1 and lotparse._plural(' ' + title.lower() + ' '))):
        m = DESC_QTY.search(desc[:4000])
        if m and 2 <= int(m.group(1)) <= 2000 and not re.fullmatch(r"(19|20)\d\d", m.group(1)):
            it = lp['items'][0]; it['n'], it['assumed'] = int(m.group(1)), False
            lp.update(qty=it['n'], total=it['n'] * it['unit'], assumed=False, est=it['est']); l['qtyFrom'] = 'description'
    l['qty'] = lp['qty']
    l['items'] = [[it['n'], it['what'], int(round(it['unit'])), it['est'], it['assumed']] for it in lp['items']]
    l['qtyAssumed'] = lp['assumed']; l['more'] = lp['more']; l['byWeight'] = lp['weight']
    l['est'] = lp['est']
    l['msrp'] = int(round(lp['total']))
    yr = re.search(r"\b(19[5-9]\d|20[0-2]\d)\b", title)
    if yr and l.get('cat') == 'vehicles' or (yr and int(yr.group(1)) >= THIS_YEAR - 40 and not l.get('cat') == 'coins'):
        l['year'], l['yearKnown'] = int(yr.group(1)), True
    elif not l.get('year'):
        l['year'], l['yearKnown'] = THIS_YEAR - AGE_DEFAULT.get(l.get('cat'), 4), False
    m = re.search(r"iphone (\d{1,2})\b", title, re.I)
    if m and not l.get('yearKnown') and 6 <= int(m.group(1)) <= 20: l['year'], l['yearKnown'] = 2008 + int(m.group(1)), True
    if l.get('cat') == 'coins': l['year'], l['yearKnown'] = THIS_YEAR, False  # coins don't wear out with age here
    return l
