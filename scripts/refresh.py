"""Merge freshly scraped auction rows into data/lots.json for the Unclaimed app.

Usage:  python3 refresh.py OLD_LOTS_JSON RAW_DIR OUT_DIR
RAW_DIR holds the scraper rows as JSON arrays: pr.json (PropertyRoom),
gd.json (GovDeals), mb.json (Municibid), gsa.json (GSA Auctions, from the
official api.gsa.gov feed), hb.json (U.S. Marshals sales on HiBid). Any of them
may be missing; that source's still-open lots are then kept as they were.
Purple Wave and CWS Marketing Group have no scraper and are kept until they close.
A refreshed source also keeps old open lots that close after its newest fresh
lot (a capped scrape didn't reach them).

Writes OUT_DIR/lots.json and OUT_DIR/photo_jobs.json (new lots that need a
photo: [{id, url}]). Lots that were already listed keep their photo,
estimates, category and location; only bid, bid count and close time change.
"""
import json, re, sys, os, datetime
from urllib.parse import quote

NOW = datetime.datetime.now(datetime.timezone.utc)

STATE_CENTER = {
 'AL':(32.8,-86.8),'AK':(61.4,-152.3),'AZ':(34.2,-111.7),'AR':(34.9,-92.4),'CA':(36.8,-119.4),'CO':(39.0,-105.5),
 'CT':(41.6,-72.7),'DE':(39.0,-75.5),'DC':(38.9,-77.0),'FL':(28.6,-82.4),'GA':(32.7,-83.4),'HI':(20.8,-156.3),
 'ID':(44.4,-114.6),'IL':(40.0,-89.2),'IN':(39.9,-86.3),'IA':(42.1,-93.5),'KS':(38.5,-98.4),'KY':(37.5,-85.3),
 'LA':(31.1,-92.0),'ME':(45.4,-69.2),'MD':(39.0,-76.8),'MA':(42.3,-71.8),'MI':(44.3,-85.4),'MN':(46.3,-94.3),
 'MS':(32.7,-89.7),'MO':(38.4,-92.5),'MT':(47.0,-109.6),'NE':(41.5,-99.8),'NV':(39.3,-116.6),'NH':(43.7,-71.6),
 'NJ':(40.2,-74.7),'NM':(34.4,-106.1),'NY':(42.9,-75.5),'NC':(35.6,-79.4),'ND':(47.5,-100.5),'OH':(40.3,-82.8),
 'OK':(35.6,-97.5),'OR':(43.9,-120.6),'PA':(40.9,-77.8),'RI':(41.7,-71.5),'SC':(33.9,-80.9),'SD':(44.4,-100.2),
 'TN':(35.9,-86.4),'TX':(31.5,-99.3),'UT':(39.3,-111.7),'VT':(44.1,-72.7),'VA':(37.5,-78.9),'WA':(47.4,-120.5),
 'WV':(38.6,-80.6),'WI':(44.6,-89.9),'WY':(43.0,-107.6)}

WEAPON = re.compile(r"\b(firearm|rifle|shotgun|pistol|revolver|handgun|ammo|ammunition|crossbow|sword|machete|brass knuckles|switchblade|spear|taser|stun gun|knife|knifes|knives|dagger|bayonet|ka-?bar|fixed blade|tanto|karambit|throwing star|nunchaku|baton)\b|(?<!nail )(?<!heat )(?<!glue )(?<!spray )(?<!staple )\bgun\b", re.I)

def iso(s):
    if not s: return None
    s = str(s).replace(' ', 'T')
    if s.endswith('Z'): s = s[:-1] + '+00:00'
    try:
        d = datetime.datetime.fromisoformat(s)
    except ValueError:
        return None
    if d.tzinfo is None: d = d.replace(tzinfo=datetime.timezone.utc)
    return d.astimezone(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')

def is_open(closes):
    return closes and datetime.datetime.fromisoformat(closes.replace('Z', '+00:00')) > NOW

def num(x, d=0):
    try: return float(x) if x is not None and x != '' else d
    except (TypeError, ValueError): return d

def clean_num(x):
    x = num(x); return int(x) if x == int(x) else round(x, 2)

# ---------- classification ----------
TECH_RULES = [
 ('consoles', r"\b(ps5|ps4|playstation \d|playstation console|xbox (one|series)|xbox console|nintendo switch|switch oled|switch 2|steam deck)\b(?!.*\b(game|controller)s?\b)"),
 ('controllers', r"\b(dualsense|dualshock|xbox (wireless )?controller|joy-?con|pro controller|game controller)\b"),
 ('games', r"\b(video games?|ps[45] game|xbox game|switch game|game cartridges?)\b"),
 ('phones', r"\b(iphone|galaxy s\d+|galaxy z|galaxy a\d+|pixel \d|smart ?phones?|cell ?phones?|android phone)\b"),
 ('tablets', r"\b(ipad|tablets?|kindle|fire hd|galaxy tab)\b"),
 ('computers', r"\b(laptops?|macbook|chromebook|notebook computer|desktops?|computers?|imac|mac mini|thinkpad|surface (laptop|pro|book))\b"),
 ('audio', r"\b(headphones?|airpods|earbuds|headsets?|beats (studio|solo|fit|flex)|sound ?bar)\b"),
]
CAT_RULES = [
 ('coins', r"\b(coins?|proof set|mint set|silver dollar|half dollar|morgan|peso|bullion|silver eagle|gold eagle)\b"),
 ('jewelry', r"\b(rings?|necklaces?|bracelets?|earrings?|pendants?|jewelry|watch(es)?|rolex|chains?|14k|10k|18k|sterling)\b"),
 ('bikes', r"\b(bikes?|bicycles?|e-?bikes?|bmx)\b(?!.*\bmotor)"),
 ('vehicles', r"\b(\d{4} (ford|chevrolet|chevy|dodge|ram|toyota|honda|nissan|gmc|jeep|kia|hyundai|bmw|mercedes|tesla|subaru|mazda|volkswagen|vw|chrysler|buick|cadillac|lincoln|international|freightliner|mack|peterbilt|kenworth|harley|yamaha|kawasaki|suzuki|polaris|pierce)|sedan|suv|pickup|dump truck|box truck|bucket truck|fire truck|ambulance|motorcycle|police interceptor|van|bus)\b"),
 ('fashion', r"\b(shoes|sneakers|boots|dress|shirts?|jackets?|coats?|handbags?|purses?|clothing|apparel|sunglasses|hoodies?|jeans)\b"),
 ('sports', r"\b(golf|snowboard|skis?|kayak|fishing|treadmill|exercise|fitness|basketball|baseball|football|hockey|tennis)\b"),
 ('tools', r"\b(tools?|drills?|saws?|generators?|mowers?|compressors?|equipment|forklifts?|tractors?|excavators?|loaders?|welders?|pumps?|trailers?|machine|machinery|skid steer|backhoe|plows?|sweepers?|rollers?|dewalt|milwaukee|makita|ryobi|snap-on|craftsman)\b"),
 ('electronics', r"\b(tv|televisions?|monitors?|cameras?|printers?|speakers?|electronics|projectors?|drones?|radios?|routers?|servers?|ipods?|smart ?watch|apple watch)\b"),
]
CATPATH = [('vehicle', 'vehicles'), ('automobile', 'vehicles'), ('truck', 'vehicles'), ('suv', 'vehicles'), ('van', 'vehicles'), ('bus', 'vehicles'),
           ('motorcycle', 'vehicles'), ('coin', 'coins'), ('jewel', 'jewelry'), ('watch', 'jewelry'), ('bike', 'bikes'), ('bicycle', 'bikes'),
           ('fashion', 'fashion'), ('cloth', 'fashion'), ('shoe', 'fashion'), ('sport', 'sports'), ('golf', 'sports'), ('tool', 'tools'),
           ('equipment', 'tools'), ('construction', 'tools'), ('electronic', 'electronics'), ('computer', 'electronics'), ('phone', 'electronics')]

def classify(title, catpath=''):
    t = title.lower(); cp = (catpath or '').lower()
    tech = None
    for k, rx in TECH_RULES:
        if re.search(rx, t): tech = k; break
    if tech: return 'electronics', tech
    for k, v in CATPATH:
        if k in cp: return v, None
    for k, rx in CAT_RULES:
        if re.search(rx, t): return k, None
    return 'other', None

# ---------- rough original-price estimates (single items only) ----------
TECH_PRICE = [
 (r"iphone 17 pro max", 1199), (r"iphone 17 pro", 1099), (r"iphone 17", 799), (r"iphone air", 999),
 (r"iphone 16 pro max", 1199), (r"iphone 16 pro", 999), (r"iphone 16", 799), (r"iphone 15 pro", 999), (r"iphone 15", 799),
 (r"iphone 14 pro", 999), (r"iphone 14", 799), (r"iphone 13 pro", 999), (r"iphone 13", 699), (r"iphone 12", 699),
 (r"iphone 11", 699), (r"iphone se", 429), (r"galaxy s2\d", 899), (r"pixel \d", 699),
 (r"ipad pro", 999), (r"ipad air", 599), (r"ipad mini", 499), (r"\bipad\b", 349), (r"galaxy tab", 449),
 (r"macbook pro", 1999), (r"macbook air", 1099), (r"chromebook", 300), (r"surface (laptop|pro)", 1099), (r"\blaptop\b", 800),
 (r"airpods max", 549), (r"airpods pro", 249), (r"airpods", 129),
 (r"ps5|playstation 5", 499), (r"xbox series x", 499), (r"xbox series s", 299), (r"switch 2", 449), (r"switch oled", 349),
 (r"nintendo switch", 299), (r"xbox one", 299), (r"ps4|playstation 4", 299), (r"dualsense", 69), (r"apple watch", 399),
]
VEH_PRICE = [
 (r"suburban", 58000), (r"tahoe", 52000), (r"expedition", 55000), (r"durango", 40000), (r"police interceptor|explorer", 42000),
 (r"f-?150", 42000), (r"f-?250|f-?350", 52000), (r"silverado 1500", 45000), (r"silverado 2500|silverado 3500", 52000), (r"silverado", 45000),
 (r"ram 1500", 45000), (r"ram 2500|ram 3500", 52000), (r"charger", 34000), (r"taurus", 32000), (r"impala", 30000),
 (r"malibu", 25000), (r"cruze", 21000), (r"fusion", 24000), (r"camry", 27000), (r"accord", 28000), (r"civic", 24000),
 (r"corolla", 22000), (r"altima", 26000), (r"caravan|pacifica|sienna|odyssey", 34000), (r"transit|sprinter|promaster", 45000),
 (r"e-?350|e-?450|savana|express", 38000), (r"escape|equinox|rav4|cr-?v|rogue", 30000), (r"wrangler|grand cherokee|cherokee", 38000),
 (r"tacoma|colorado|ranger|frontier", 34000), (r"tundra|sierra", 48000), (r"pickup|truck", 42000), (r"\bsuv\b", 38000), (r"sedan", 26000),
]
LOT_RX = re.compile(r"\blot of\b|\(\d+\)|\b\d+ ?(x|pcs|pieces|units)\b|\bbulk\b|\bmixed\b|\bassorted\b|parts only", re.I)

def estimate(title, cat, tech):
    t = title.lower(); yr = re.search(r"\b(19[5-9]\d|20[0-2]\d)\b", title)
    year = int(yr.group(1)) if yr else None
    if LOT_RX.search(title): return None, year
    if tech:
        for rx, p in TECH_PRICE:
            if re.search(rx, t): return p, year
        return None, year
    if cat == 'vehicles' and year and year >= 1995:
        for rx, p in VEH_PRICE:
            if re.search(rx, t): return p, year
    return None, year

def grade_pr(c):
    t = (c or '').lower()
    if 'parts only' in t: return 'Poor'
    if 'untested' in t or 'as-is' in t: return 'As-is'
    if 'fair to poor' in t or 'poor' in t: return 'Poor'
    if t.startswith('new to good'): return 'Good'
    if t.startswith('new'): return 'Like new'
    if 'good' in t: return 'Good'
    if 'fair' in t: return 'Fair'
    return 'As-is'

def grade_miles(m):
    if m is None: return 'As-is'
    return 'Like new' if m < 1000 else 'Good' if m < 40000 else 'Fair' if m < 100000 else 'Poor'

# ---------- main ----------
def main(old_path, raw, out):
    OLDD = json.load(open(old_path)); old = OLDD['lots']; OLD_AT = OLDD.get('scrapedAt')
    by_id = {l['id']: l for l in old}
    place = {}; zipc = {}
    for l in old:
        if l.get('city') and l.get('state'):
            place.setdefault((l['city'].lower(), l['state']), (l['lat'], l['lon'], l.get('zip', ''), l.get('county', '')))
        if l.get('zip') and l.get('county'): zipc.setdefault(l['zip'], l['county'])

    def locate(city, st, zp=None, lat=None, lon=None):
        city = (city or '').strip().title(); st = (st or '').strip().upper()[:2]
        p = place.get((city.lower(), st))
        county = (zipc.get(zp) if zp else None) or (p[3] if p else '')
        approx = False
        if lat is None or lon is None:
            if p: lat, lon = p[0], p[1]
            else: lat, lon = STATE_CENTER.get(st, (39.8, -98.6)); approx = True  # the page moves these to the ZIP's spot
        zp = (str(zp)[:5] if zp else '') or (p[2] if p else '')
        return dict(city=city, state=st, zip=zp, county=county, lat=round(float(lat), 5), lon=round(float(lon), 5), loc=f"{city}, {st}", approxLoc=approx)

    lots, jobs, seen = [], [], set()
    DESC = {}

    def add(rec, photo_url):
        if rec['id'] in seen or not is_open(rec['closes']) or WEAPON.search(rec['title']): return
        seen.add(rec['id'])
        prev = by_id.get(rec['id'])
        if prev and rec['src'] == 'U.S. Marshals':  # fresh catalog has fuller location and condition notes: take them, keep the photo
            rec.pop('_catpath', None); keep = dict(prev); keep.update(rec); keep.pop('asOf', None)
            lots.append(keep); return
        if prev:  # keep photo, estimates and tidy fields; refresh the live numbers
            keep = dict(prev); keep.update(bid=rec['bid'], bids=rec['bids'], closes=rec['closes']); keep.pop('asOf', None)
            for k in ('bidHidden', 'bidOn', 'closeDay', 'bidsAre'):
                if k in rec: keep[k] = rec[k]
            lots.append(keep); return
        cat, tech = classify(rec['title'], rec.pop('_catpath', ''))
        msrp, year = estimate(rec['title'], cat, tech)
        rec.update(cat=cat, tech=tech, msrp=msrp, year=year, yearKnown=bool(year), img=None, spi=None)
        rec.setdefault('premium', None); rec.setdefault('miles', None)
        lots.append(rec)
        if photo_url: jobs.append({'id': rec['id'], 'url': photo_url})

    def load(name):
        p = os.path.join(raw, name)
        return json.load(open(p)) if os.path.exists(p) else None

    pr = load('pr.json')
    if pr is not None:
        for r in pr:
            t = r.get('title') or ''
            m = re.search(r"\(([^,()]+),\s*([A-Z]{2})\s*(\d{5})?\)\s*$", t)
            if m: city, st, zp = m.group(1), m.group(2), m.group(3); t = t[:m.start()].strip()
            else:
                il = (r.get('itemLocation') or '').split(','); city = il[0]; st = il[1].strip() if len(il) > 1 else ''; zp = None
                st = {'New York': 'NY', 'California': 'CA', 'Maryland': 'MD', 'Connecticut': 'CT'}.get(st, st)
            c = r.get('condition') or ''
            rec = dict(id='pr' + str(r['lotId']), src='PropertyRoom', url=r['lotUrl'], title=t, grade=grade_pr(c), cond=c or 'See the listing.',
                       bid=clean_num(r.get('currentPriceUsd')), bids=int(num(r.get('bidCount'))), closes=iso(r.get('closesAt')),
                       seller='Police/agency consignment via PropertyRoom', fmt=r.get('auctionFormat') or 'Auction', _catpath=r.get('categoryPath'),
                       **locate(city, st, zp))
            DESC[rec['id']] = {'d': r.get('description') or '', 'free': bool(r.get('freeShipping')),
                               'ship': r.get('shippingEstimateUsd')}
            u = r.get('titlePhotoUrl')
            add(rec, f"https://images.weserv.nl/?url={u.split('://',1)[1]}&w=320&h=240&fit=cover&output=webp&q=62" if u else None)
    gd = load('gd.json')
    if gd is not None:
        for r in gd:
            cat_txt = (r.get('category') or '') + ' ' + (r.get('parent_category') or '')
            if re.search(r"propert|land|real estate|lots? ?&? ?acreage", cat_txt, re.I): continue
            m = re.search(r"/asset/(\d+)/(\d+)", r.get('lot_url') or '')
            if not m: continue
            ag = r.get('agency') or ''
            miles = r.get('meter_reading') if (r.get('meter_unit') or '').lower().startswith('mile') else None
            cv = (r.get('condition') or 'used/see description').lower()
            cond = f"Seller lists it as {cv}; see the description." + (f" {int(miles):,} miles on the odometer." if miles else '')
            rec = dict(id=f"gd{m.group(1)}-{m.group(2)}", src='GovDeals', url=r['lot_url'], title=(r.get('title') or '').strip(),
                       cond=cond, bid=clean_num(r.get('current_bid')), bids=int(num(r.get('total_bids'))), closes=iso(r.get('end_date')),
                       seller='Commercial reseller' if re.match(r"Seller \d+", ag) else ag, fmt='Auction',
                       premium=r.get('buyer_premium_pct'), miles=miles, _catpath=cat_txt,
                       **locate(r.get('city'), r.get('state'), r.get('zipcode'), r.get('latitude'), r.get('longitude')))
            cat, _ = classify(rec['title'], cat_txt)
            rec['grade'] = grade_miles(miles) if cat == 'vehicles' and miles is not None else 'As-is'
            if cat == 'vehicles' and miles is not None: rec['gradeFrom'] = 'mileage'
            if r.get('description'): DESC[rec['id']] = {'d': r.get('description')}
            u = r.get('thumbnail')
            add(rec, (u.split('?')[0] + '?w=320') if u else None)
    mb = load('mb.json')
    if mb is not None:
        for r in mb:
            if (r.get('status') or 'active') != 'active': continue
            rec = dict(id='mb' + str(r['listing_id']), src='Municibid', url=r['lot_url'], title=(r.get('title') or '').strip(), grade='As-is',
                       cond='Sold as-is by a public agency; condition notes are in the listing.', bid=clean_num(r.get('current_price')),
                       bids=int(num(r.get('total_bids'))), closes=iso(r.get('end_time')), seller=r.get('seller') or 'Public agency',
                       fmt='Auction', premium=r.get('buyers_fee'), _catpath=r.get('category') or '',
                       **locate(r.get('city'), r.get('state'), r.get('zip')))
            DESC[rec['id']] = {'d': r.get('description') or ''}
            add(rec, r.get('thumbnail'))
    gsa = load('gsa.json')
    if gsa is not None:
        for r in gsa:
            if (r.get('status') or '').lower() != 'active': continue
            m = re.search(r"/preview/(\d+)", r.get('url') or '')
            gid = 'gsa' + (m.group(1) if m else f"{r['saleNo']}-{r['lotNo']}")
            end = (r.get('end') or '')[:10]
            if not end: continue
            bureau = (r.get('bureau') or r.get('agency') or 'Federal agency').strip()
            rec = dict(id=gid, src='GSA Auctions', url=r.get('url') or 'https://www.gsaauctions.gov/', title=re.sub(r"\s+", ' ', r.get('title') or '').strip(),
                       grade='As-is', cond='Sold as-is, where-is by the federal government; condition notes are in the listing.',
                       bid=clean_num(r.get('bid')), bids=int(num(r.get('bidders'))), bidsAre='bidders', closes=f"{end}T22:00:00Z", closeDay=True,
                       seller=bureau, fmt='Reserve auction' if r.get('reserve') else 'Auction', _catpath='',
                       **locate(r.get('city'), r.get('state'), r.get('zip')))
            u = r.get('image')
            add(rec, f"https://images.weserv.nl/?url={u.split('://',1)[1]}&w=320&h=240&fit=cover&output=webp&q=62" if u else None)
            DESC[gid] = {'d': r.get('desc') or ''}
    hb = load('hb.json')
    if hb is not None:
        for r in hb:
            t = r.get('title') or ''; t = re.sub(r"^\([A-Z]{2}\)\s*", '', t).strip()
            m = re.match(r"(.+?),\s*([A-Z]{2})\s*(\d{5})?", r.get('loc') or '')
            city, st, zp = (m.group(1), m.group(2), m.group(3)) if m else ('', '', None)
            odo = r.get('odo')
            cond = (r.get('notes') or 'See the listing.') + (f" {int(odo):,} miles on the odometer." if odo else '')
            hid = 'usms' + str(r['lot_id'])
            rec = dict(id=hid, src='U.S. Marshals', url=f"https://appletowing.hibid.com/lot/{r['lot_id']}", title=t, cond=cond,
                       grade=grade_miles(odo) if odo is not None else 'As-is', bid=0, bids=0, bidHidden=True, bidOn='HiBid',
                       closes=iso(r['ends'] + '-05:00'), seller='U.S. Marshals Service via Apple Towing Co.', fmt='Auction', miles=odo,
                       _catpath='vehicle', **locate(city, st, zp))
            if odo is not None: rec['gradeFrom'] = 'mileage'
            img = f"https://cdn.hibid.com/img.axd?id={r['img']}&wid=&rwl=false&p=&ext=&w=0&h=0&t=&lp=&c=true&wt=false&sz=MAX&checksum={r['ck']}" if r.get('img') else None
            add(rec, f"https://images.weserv.nl/?url={quote(img.split('://',1)[1], safe='')}&w=320&h=240&fit=cover&output=webp&q=62" if img else None)
            DESC[hid] = {'d': r.get('notes') or ''}
    # keep still-open lots from sources not refreshed this run, and from capped scrapes past their newest fresh lot
    fresh = {'PropertyRoom': pr, 'GovDeals': gd, 'Municibid': mb, 'GSA Auctions': gsa, 'U.S. Marshals': hb}
    last = {}
    for l in lots: last[l['src']] = max(last.get(l['src'], ''), l['closes'])
    for l in old:
        if l['id'] in seen or not is_open(l['closes']): continue
        if fresh.get(l['src']) is None or l['closes'] > last.get(l['src'], '9'):
            l = dict(l); l.setdefault('asOf', OLD_AT)  # this lot's bid wasn't refreshed this time
            seen.add(l['id']); lots.append(l)
    # value assessment for every lot (quality from listing/title/description, parts, shipping, price estimate)
    from value import enrich
    dpath = os.path.join(raw, 'desc.json'); desc = json.load(open(dpath)) if os.path.exists(dpath) else {}
    desc.update(DESC)
    for l in lots:
        x = desc.get(l['id'], {}); enrich(l, x.get('d'), x)
    os.makedirs(out, exist_ok=True)
    json.dump({'scrapedAt': NOW.strftime('%Y-%m-%dT%H:%M:%SZ'), 'lots': lots}, open(os.path.join(out, 'lots.json'), 'w'), separators=(',', ':'))
    json.dump(jobs, open(os.path.join(out, 'photo_jobs.json'), 'w'))
    from collections import Counter
    print('lots', len(lots), dict(Counter(l['src'] for l in lots)))
    print('kept from before', sum(1 for l in lots if l['id'] in by_id), 'new', len(lots) - sum(1 for l in lots if l['id'] in by_id), 'photo jobs', len(jobs))

if __name__ == '__main__':
    main(*sys.argv[1:4])
