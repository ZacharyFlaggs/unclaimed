"""Work out what a lot contains: how many items, and which different items, from its title.

parse_lot(title, cat, estimate) -> {
  'items': [{'n', 'what', 'unit', 'est', 'assumed'}],   # one row per distinct item
  'qty': total item count, 'total': retail price of the whole lot when new,
  'est': weakest estimate used, 'assumed': True if any count was guessed,
  'more': True if the title says "& more"/"etc", 'weight': True if sold by weight }
"""
import re

WORDNUM = {'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6, 'seven': 7, 'eight': 8, 'nine': 9, 'ten': 10,
           'eleven': 11, 'twelve': 12, 'fifteen': 15, 'twenty': 20, 'dozen': 12, 'a dozen': 12, 'a pair of': 2, 'pair of': 2, 'couple of': 2, 'a couple of': 2}
UNITS = r"(?:gpm|cfm|rpm|psi|kw|kva|btu|lpm|gph|mph|k|kt|karat|carat|ct|gb|tb|mb|mm|cm|in|inch|inches|ft|foot|feet|v|volt|amp|amps|a|w|watt|watts|hp|lb|lbs|oz|gal|gallon|qt|ton|yd|mah|mp|mhz|ghz|p|g|d|th|st|nd|rd|slot|port|piece set|pc set|cu|cc|psi|hz|series|gen|year|yr|day|hour|ml|l|\"|'|%|-?in-?1)"
STONES = r"(?:diamonds?|stones?|sapphires?|rubies|ruby|emeralds?|topaz|pearls?|opals?|gems?(?:tones?)?|cz|cubic|garnets?|amethysts?)"
INHERENT_PL = r"(?:headphones|earbuds|airpods|air ?buds|sunglasses|eyeglasses|glasses|jeans|pants|shorts|leggings|scissors|pliers|binoculars|goggles|overalls|tongs|clippers|shears|snips|cutters|boots|shoes|sneakers|heels|sandals|slippers|cleats|skis|gloves|mittens|socks|earrings|cufflinks|studs|tools|electronics|supplies|parts|accessories|goods|clothes|clothing|apparel|misc)"
GENERIC_PIECE = r"^(?:\+|approx\.?|about|over|at least|total|\s)*\d{1,4}\+?\s*(?:pcs\.?|pc\.?|pieces?|items?|units?|ct|count|total)?\.?$"
BULKWORD = re.compile(r"\b(bulk|mixed|assorted|misc\.?|miscellaneous|variety|various|group of|lot of|lots|pallet|gaylord|bin of|box of|bag of|tote of|crate of|collection|bundle|quantity|qty|several|multiple)\b", re.I)
LOTCTX = re.compile(r"\b(lot|lots|qty|quantity|bulk|assorted|mixed|pallet|bundle|pcs|pieces|units)\b", re.I)

# Accessories bought for a device: valued as the accessory, not the device it fits
ACC = [
 (r"saw blades?|drill bits?|router bits?|bit sets?|driver bits?", 30, 'blades or bits'),
 (r"docking stations?|\bdocks?\b(?! ?(?:lift|plate|leveler|board))", 150, 'docking station'),
 (r"(?:lcd|oled|screen|display|digitizer)s? (?:assembl(?:y|ies)|replacements?|panels?)|replacement (?:screens?|lcds?|displays?)", 120, 'replacement screen'),
 (r"screen protectors?|tempered glass", 8, 'screen protector'),
 (r"otterbox|lifeproof", 60, 'protective case'),
 (r"(?:phone |iphone |ipad |tablet |laptop |carrying |protective |folio )?cases?\b(?! ?(?:of|lot)\b)|covers?\b|skins?\b", 25, 'case'),
 (r"chargers?\b|charging (?:cables?|cords?|pads?|bricks?|blocks?)|power (?:adapters?|cords?|supplies|supply|bricks?)|ac adapters?|usb (?:cables?|cords?)|lightning cables?|\bcables?\b|\bcords?\b", 12, 'charger or cable'),
 (r"(?<!% )(?:tool |replacement |spare |laptop |phone |li-?ion |lithium )?batter(?:y|ies)\b(?! (?:health|life|powered|operated|charger|tender|backup))", 80, 'battery'),
 (r"watch ?bands?|watch ?straps?|\bbands?\b(?! saw)|\bstraps?\b", 30, 'band or strap'),
 (r"toner|ink cartridges?|cartridges?", 90, 'toner or ink'),
 (r"\bmounts?\b|\bstands?\b(?! ?(?:up|alone))|holders?|brackets?", 30, 'mount or stand'),
 (r"\bmice\b|\bmouse\b|keyboards? (?:for|case)|stylus|remotes?\b|remote controls?", 30, 'small accessory'),
]
ACC_OK = re.compile(r"apple pencil|(?:deli|display|trophy|bakery|refrigerated|curio|jewelry) cases?|showcase|standing desk|band ?saw|power supply unit|ups battery backup|battery backup|battery charger|charging (?:cart|station|locker|cabinet)|dock(?:ing)? (?:lift|plate)|stand ?mixer|music stand|display case|keyboard (?:amp|piano)|nightstand|tv stand|bike stand|work ?stand", re.I)

EXTRA_TYPES = [  # checked before the main TYPE table
 (r"travel trailers?|campers?|motor ?homes?|fifth wheels?|\brvs?\b", 30000),
 # federal surplus (GSA): medical, lab, grounds, office
 (r"colposcopes?", 15000), (r"ultrasound", 25000), (r"(?:curved array |ultrasound )?transducers?", 3000), (r"immunodiagnostic|chemistry analy[sz]ers?|hematology|analy[sz]ers?", 30000),
 (r"exoskeleton", 75000), (r"orthos[ie]s", 20000), (r"stretchers?|gurneys?", 4000), (r"(?:patient|hospital|electric|medical) beds?|versacare", 3000),
 (r"wheelchairs?", 800), (r"patient lifts?|\blifts?\b", 3000), (r"vital signs? monitors?|patient monitors?|cardiac monitors?", 3000), (r"suction units?|aspirators?", 800),
 (r"humidifiers?", 1500), (r"incubators?", 5000), (r"oxygen concentrators?", 1200), (r"dopplers?", 600), (r"hyfrecators?", 2500), (r"visual acuity|acuity (?:system|chart)", 2500),
 (r"parallel bars", 1500), (r"exercisers?|rehab machines?|therapy (?:\w+ )?machines?|rowing machines?|ergometers?", 4000), (r"splint bath|paraffin bath", 1500),
 (r"(?:isolation|medical|maw|crash|procedure|supply|utility|linen) carts?|\bcarts\b", 400), (r"scales\b|\bscale\b", 300), (r"medical supplies|expendable", 200),
 (r"bear[- ]?proof (?:garbage |trash )?(?:bins?|cans?|containers?)", 1400), (r"(?:metal )?trash cans?|garbage cans?|garbage bins?", 60),
 (r"snowmobiles?", 12000), (r"snow ?blowers?", 2500), (r"turf sweepers?", 8000), (r"(?:floor |ride[- ]on )?sweepers?|scrubbers?", 9000), (r"mowers\b", 4500), (r"rock rake", 3000),
 (r"balers?", 8000), (r"shredders?", 500), (r"fax machines?|intellifax", 300), (r"(?:upright |baby grand |grand )?pianos?", 4000), (r"re[gf]rigerators?|freezers?", 1500),
 (r"solar (?:electric )?(?:modules?|panels?)", 250), (r"electrical enclosures?|panelboards?|switchgear", 400), (r"spray bottles?", 3), (r"air quality testers?|gas detectors?", 1500),
 (r"wattmeters?|multimeters?|oscilloscopes?|signal generators?", 400), (r"food processors?", 150), (r"coffee makers?|espresso machines?", 150),
 (r"bookcases?|shelving|filing (?:cabinets?|systems?)|file cabinets?", 300), (r"office furniture|systems furniture|cubicles?|workstations?", 1200), (r"tone panel", 300),
 (r"(?:wireless |computer |usb |bluetooth )keyboards?|keyboard (?:and|&) mouse", 40), (r"\btires?\b", 180),
 (r"arcade (?:games?|machines?|cabinets?)|pinball", 3000), (r"(?:coffee|beverage|thermal|juice|drink|food|tea) servers?|(?:beverage|drink|juice) dispensers?|airpots?", 40),
 (r"(?:deli|display|trophy|bakery|refrigerated|curio|jewelry) cases?|showcases?|merchandisers?", 900), (r"\d{3,5}[- ]?gal(?:lon)?s? (?:\w+ )?(?:water |storage |fuel |poly )?tanks?", 2500), (r"\btanks?\b", 400),
 (r"child(?:ren)?'?s chairs?|kids'? chairs?|stacking chairs?|folding chairs?|student chairs?", 40),
 (r"macbooks?", 1299), (r"apple pencil", 129),
 (r"getac|toughbook|toughpad", 3000), (r"desk ?phones?|voip phones?|ip phones?|conference phones?", 150), (r"hot ?spots?|jetpacks?|mifi", 120),
 (r"firewalls?", 500), (r"card readers?|badge readers?", 120), (r"antennas?", 80), (r"charging (?:carts?|stations?|lockers?|cabinets?)", 1500),
 (r"safes?\b|lock ?box(?:es)?", 300), (r"padlocks?", 20), (r"recliners?|sofas?|couch(?:es)?|loveseats?", 700), (r"mattress(?:es)?", 600),
 (r"saxophones?|trumpets?|trombones?|clarinets?|flutes?|violins?|cellos?|tubas?|instruments?", 800), (r"\bpaper\b", 40),
 (r"valves?", 60), (r"plates|saucers|bowls|cups|mugs|glassware|dishes|silverware|utensils", 4), (r"carafes?|pitchers?|coffee servers?|thermal servers?", 35),
 (r"sinks?", 400), (r"light fixtures?|fixtures?|lights?\b|lamps?|lanterns?", 60), (r"glow sticks?", 1), (r"perfumes?|cologne|eau de (?:parfum|toilette)|fragrances?", 90),
 (r"bras?\b|underwear|lingerie", 30), (r"socks", 8), (r"hats?\b|caps?\b|beanies?", 25), (r"belts?\b", 35), (r"backpacks?", 60), (r"wallets?", 50),
 (r"games?\b(?! ?(?:console|system|table))", 40), (r"\bxbox\b(?! ?(?:games?|controllers?))|playstation\b(?! ?(?:games?|controllers?))", 400),
 (r"smart ?watch(?:es)?|apple ?watch(?:es)?", 300), (r"air ?buds|earbuds|ear ?pods", 80),
]
ROLL = {r"penn(?:y|ies)|cents?|wheat": 50, r"nickels?": 40, r"dimes?": 50, r"quarters?": 40, r"half dollars?|halves": 20}

def _num(s):
    s = s.strip().lower()
    return WORDNUM.get(s) or (int(s) if s.isdigit() else None)

def _ok(n):
    return n is not None and 1 <= n <= 5000

def clean(title):
    t = ' ' + title + ' '
    more = bool(re.search(r"(?:&|\band\b|\+|,)\s*more\b|\betc\.?|\band other\b|\bmisc(?:ellaneous)?\b(?! (?:electronics|jewelry|tools))", t, re.I))
    weight = bool(re.search(r"\d+\+?\s*(?:lbs?|pounds)\b|\bweight\b|\d+\s*#", t, re.I))
    t = re.sub(r"\((?:[^()]*?[#:][^()]*|[^()]*?[a-z]+-\d[^()]*|[^()]*?\d+-[a-z0-9]+[^()]*|no upc|both [^()]*|[a-z]\d?-case|[a-z]+ ?\d{3,}[^()]*)\)", ' ', t, flags=re.I)  # ID/storage codes
    t = re.sub(r"\b(?:lot|item)\s*(?:#|no\.?|number)\s*\d+[a-z]?(?:\s*of\s*\d+)?\b", ' ', t, flags=re.I)  # "Lot # 6 of 6"
    t = re.sub(r"\blot\s+\d+[a-wyz]?(?![\dx])(?=\s|$|[,:-])", ' ', t, flags=re.I)  # "Lot 49B", "Lot 55" (lot numbers)
    t = re.sub(r"\(lot\)|^\s*1\s+lot\b|\ba lot of\b", lambda m: ' lot of ' if 'of' in m.group(0).lower() else ' lot ', t, flags=re.I)
    t = re.sub(r"\b(?:free shipping|shipping available|will ship|\*will ship\*|brand new|new in (?:the )?box|new/old stock|nib|nwt|new with tags|in package|new\b|used\b|untested|as[- ]is|sold for parts|for parts|parts only|see description|grades? [a-d](?:-[a-d])?|ready for use|powers? on)\b", ' ', t, flags=re.I)
    t = re.sub(r"\d+\s*%\s*battery(?: health| life)?|battery (?:health|life)[^,;|–-]*", ' ', t, flags=re.I)
    t = re.sub(r"\b(?:including|incl\.?|includes|consisting of|such as|brands?:)\b[^,;|]*", ' ', t, flags=re.I)
    t = re.sub(r"\b(?:with|w/|in|plus a|comes with)\s+(?:[a-z0-9]+\s+){0,4}?(?:cases?|charging cases?|chargers?|cords?|cables?|box(?:es)?|cart|stand|hutch|accessories|bag|remote|controller)\b", ' ', t, flags=re.I)
    t = re.sub(r"\s(?:with|w/)\s[^,;|]*", ' ', t, flags=re.I)
    t = re.sub(r"(?:&|\band\b|\+|,)\s*more\b|\betc\.*|\band other items?\b", ' ', t, flags=re.I)
    return re.sub(r"\s+", ' ', t).strip(' -–—,;'), more, weight

SEPS = {}
BRANDWORD = re.compile(r"^(?:xbox|playstation|ps[345]|nintendo|switch|apple|samsung|dell|hp|lenovo|iphone|android|men'?s|women'?s|kids'?|nike|adidas|sony|lg)$", re.I)

def segments(t):
    bits = re.split(r"\s*(,|;|\||\s&\s|\s\+\s|\band\b|\bplus\b)\s*", t, flags=re.I)
    parts, seps, sep = [], [], ''
    for i, b in enumerate(bits):
        if i % 2: sep = b.strip().lower(); continue
        b = b.strip(' -–—.')
        if b: parts.append(b); seps.append(sep)
    SEPS.clear(); SEPS.update(zip(parts, seps))
    out = []
    for i, p in enumerate(parts):
        if out and BRANDWORD.match(out[-1]) and i == len(out):
            pass
        out.append(p)
    # fold a lone brand word into the following item
    res, carry = [], ''
    for p in out:
        if BRANDWORD.match(p) and p is not out[-1]: carry += p + ' / '; continue
        res.append((carry + p) if carry else p); carry = ''
    return res

UNITS_LOT = UNITS.replace('|hp|', '|')
COUNT_RX = [
 re.compile(r"\b(?:(?:lot|pallet|qty|quantity)\s*(?:of)?|(?:set|case|box|bag|bundle|group|collection|bin|tote|crate|pack)\s+of)\s*[:=–-]?\s*(?:qty\s*)?(?:approx(?:\.|imately)?\s*|about\s*)?\(?(\d{1,4})(?!\d)\)?\+?(?:\s*x\b)?(?!\s*" + UNITS_LOT + r"\b)", re.I),
 re.compile(r"^(?:approx(?:\.|imately)?\s*|about\s*)?\(?(\d{1,4})(?!\d)\)?\+?\s*(?:x\b|ea\.?\b|-|–)?\s*(?=[a-z(])(?!" + UNITS + r"\b)(?!(?:[a-z]+\s+){0,2}" + STONES + r")", re.I),
 re.compile(r"\((\d{1,4})\)\s*(?=[a-z0-9])(?!(?:[a-z]+\s+){0,2}" + STONES + r")", re.I),
 re.compile(r"\b(\d{1,4})\+?\s*(?:pcs\.?|pc\b|pieces?|units?|items?|count|pairs?|sets?)\b", re.I),
 re.compile(r"(?<=[a-z)])\s+x\s?(\d{1,3})\b(?!\s*(?:\d|mm|cm|in\b|\"|'|ft))", re.I),
 re.compile(r"\b(two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|a dozen|dozen|a pair of|pair of|a couple of|couple of)\b(?![-])\s+(?=(?:[a-z0-9\"']+\s+){0,3}?[a-z]+(?<!s)s\b)", re.I),
]
SUFFIX_RX = re.compile(r"\((\d{1,4})\)\s*$")

def seg_count(s, lotctx, vehicles=False):
    for i, rx in enumerate(COUNT_RX[:1] if vehicles else COUNT_RX):  # vehicles: only "lot of N" / "qty N" (a "(32)" is a seat count or unit number)
        m = rx.search(s)
        if not m: continue
        n = _num(m.group(1))
        if re.fullmatch(r"(19|20)\d\d", m.group(1)): continue
        if _ok(n):
            if i == 0: LOTOF.add(s)
            return n
    if lotctx and not vehicles:
        m = SUFFIX_RX.search(s)
        if m and _ok(int(m.group(1))): SUFFIXED.add(s); return int(m.group(1))
    return None
SUFFIXED = set(); LOTOF = set()

def match_item(s, cat, estimate):
    """(unit price, est kind, label, plural) for one segment, or None."""
    low = ' ' + s.lower() + ' '
    dev = None
    unit, est = estimate(s, cat)
    if est != 'category': dev = (unit, est)
    for rx, p in EXTRA_TYPES:
        m = re.search(r"\b(?:" + rx + r")", low)
        if m and (dev is None or dev[1] == 'type'):
            dev = (p, 'type'); break
    if cat != 'vehicles' and not ACC_OK.search(low):
        for rx, p, label in ACC:
            m = re.search(r"\b(?:" + rx + r")", low)
            if not m: continue
            after = low[m.end():]
            # a device named after the accessory word ("battery powered drill") is the item itself
            if dev and estimate(after, cat)[1] != 'category' and not re.search(r"\b(?:for|fits|compatible|dock)\b", after): break
            if label == 'band or strap' and cat == 'jewelry' and 'watch' not in low: continue  # a gold band is a ring
            plural = bool(re.search(r"(?:es|s)\b", m.group(0))) or 'batteries' in m.group(0)
            return p, 'type', label, plural
    if not dev: return None
    plural = _plural(low)
    return dev[0], dev[1], None, plural

def _plural(low):
    words = re.findall(r"[a-z]+", low)
    if not words: return False
    if re.search(r"\b" + INHERENT_PL + r"\b", low): return False
    nouns = [w for w in words if len(w) > 3 and w.endswith('s') and not w.endswith(('ss', 'us', 'is', 'ys')) and w not in ('series', 'plus', 'pros', 'glass', 'class', 'chess', 'canvas', 'mens', 'womens', 'kids', 'childrens', 'airpods', 'news', 'gps', 'oaks', 'hours', 'parts', 'dells', 'apples', 'samsungs')]
    return bool(nouns)

def _label(s):
    s = re.sub(r"^\W*(?:(?:lot|set|box|bag|pallet|bundle|group|collection|qty|quantity)\b)?\s*(?:of\b)?\s*:?\s*(?:approx(?:\.|imately)?\s*)?(?:\(?\d{1,4}\)?\+?(?=\s|x\b|-|–|$))?\s*(?:x\b|pcs\b\.?|pieces\b|ea\b\.?)?\s*[-–]?\s*", '', s, flags=re.I)
    s = re.sub(r"^\s*=?\s*qty\s*\d+\s*|\(\d+\s*(?:sets?|pcs?|pieces|units)\)|\(lot of \d+x?\)", ' ', s, flags=re.I)
    s = re.sub(r"\b(?:lot of|assorted|mixed|various|misc\.?|variety of)\b|\(\d+\)|\b\d+\+?\s*(?:pcs|pieces|items|units)\b", ' ', s, flags=re.I)
    s = re.sub(r"\s+", ' ', s).strip(' -–—,.:')
    return (s[:48] + '…') if len(s) > 49 else s

FAMILIES = [('phone', r"iphones?|galaxy (?!tab)|pixel|phones?|smartphones?"), ('tablet', r"ipads?|tablets?|galaxy tab|kindle|fire hd"),
            ('laptop', r"laptops?|macbooks?|notebooks?|chromebooks?|thinkpads?|latitude|elitebook|getac|toughbook"), ('desktop', r"desktops?|optiplex|towers?|imacs?|mac mini"),
            ('watch', r"watch(?:es)?"), ('earbuds', r"airpods|earbuds|air ?buds|headphones?|headsets?"), ('printer', r"printers?|copiers?"),
            ('monitor', r"monitors?"), ('tv', r"tvs?|televisions?"), ('ring', r"rings?"), ('coin', r"coins?|dollars?|quarters?|dimes?|cents?|penn(?:y|ies)")]
def family(s):
    for f, rx in FAMILIES:
        if re.search(r"\b(?:" + rx + r")\b", s, re.I): return f
    return None

def _is_code(s):
    toks = s.split()
    return 0 < len(toks) <= 3 and any(re.search(r"[a-z]", t, re.I) and re.search(r"\d", t) for t in toks) \
        and not re.search(r"\d\s*(?:gb|tb|mb|ghz|mhz|mp|mah|g|p|k)\b", s, re.I)

def parse_lot(title, cat, estimate):
    t, more, weight = clean(title)
    lotctx = bool(LOTCTX.search(title))
    bulk = bool(BULKWORD.search(title))
    segs = segments(t) if cat != 'vehicles' else [t]
    rows, codes, total_n, skipped = [], [], None, set()
    for s in segs:
        n = seg_count(s, lotctx or _plural(' ' + s.lower() + ' '), cat == 'vehicles')
        if re.match(GENERIC_PIECE, s, re.I):
            if n: total_n = n
            continue
        mi = match_item(s, cat, estimate)
        if mi:
            unit, est, label, plural = mi
            rows.append({'seg': s, 'n': n, 'fam': family(s), 'suffix': s in SUFFIXED, 'acc': label is not None, 'unit': unit, 'est': est, 'what': label or _label(s), 'plural': plural})
        elif _is_code(s) or (n and len(s.split()) <= 3):
            codes.append(n)
        elif n and not total_n and not rows:
            total_n = n  # "11 pcs., Bio-Rad PowerPac HC, ..." — count stated before the item names
        else:
            skipped.add(s)
    # coins sold by the roll
    if cat == 'coins':
        for r in rows:
            if re.search(r"\brolls?\b", r['seg'], re.I):
                for rx, size in ROLL.items():
                    if re.search(rx, r['seg'], re.I): r['unit'] *= size; r['what'] = 'roll of ' + r['what']; break

    def single(unit, est, what, plural, n=None, codes=(), suffix=False):
        assumed = False
        stated = [c for c in codes if c]
        if total_n and not n: n = total_n
        elif stated and lotctx and not total_n and (suffix or not n): n = (n or 0) + sum(stated)  # "iPad Pros - A1701 (6), A1673(3), A1709 (1)"
        elif not n and codes and not stated: n = 1 + len(codes)  # "ShoreTel IP420, IP480, and IP655 Desk Phones"
        if not n:
            if bulk and (plural or re.search(r"\b(assorted|mixed|misc|variety|various|bulk|pallet|gaylord|bin|tote)\b", title, re.I)):
                n, assumed = 4, True
            elif plural and lotctx:
                n, assumed = 3, True
            else:
                n = 1
        return [{'n': n, 'what': what, 'unit': unit, 'est': est, 'assumed': assumed}]

    if len(rows) >= 2:
        byname = {}
        for r in rows:
            k = r['what'].lower()
            if k in byname and (not r['n'] or not byname[k]['n']):
                byname[k]['n'] = byname[k]['n'] or r['n']; continue
            byname.setdefault(k, r) if k not in byname else byname.__setitem__(k + str(len(byname)), r)
        rows = list(byname.values())
        fam = {}
        for r in rows:
            f = r['fam']
            if f and f in fam and (not r['n'] or not fam[f]['n']):
                keep = fam[f]
                if r['est'] == 'model' and keep['est'] != 'model': keep.update(unit=r['unit'], est='model', what=r['what'])
                keep['n'] = keep['n'] or r['n']; r['drop'] = True
            elif f: fam.setdefault(f, r)
        rows = [r for r in rows if not r.get('drop')]
        if any(not r['acc'] for r in rows):  # an uncounted case or charger listed with a device comes with it
            rows = [r for r in rows if not (r['acc'] and not r['n'])] or rows
        joined = any(SEPS.get(r['seg']) in ('&', 'and', '+', 'plus') for r in rows[1:])
        if not (lotctx or bulk or more or joined or sum(1 for r in rows if r['n']) >= 2):
            rows = rows[:1]  # "Standing Desk Adjustable Height, Mobile Table with Wheels" is one desk
        counted = [r for r in rows if r['n']]
        if len(counted) == 1 and not total_n and (re.search(r"\d+\+?\s*(?:pcs|pieces|items|units)", counted[0]['seg'], re.I)
                                                  or (counted[0] is rows[0] and counted[0]['seg'] in LOTOF)):  # "Lot of 115 iPhones, Samsung Phones, Laptops & Jetpacks"
            total_n = counted[0]['n']; counted[0]['n'] = None
    if len(rows) >= 2:
        items = []
        stated = sum(r['n'] or 0 for r in rows)
        unstated = [r for r in rows if not r['n']]
        for r in rows:
            n, assumed = r['n'], False
            if not n:
                if total_n and total_n > stated:
                    k = unstated.index(r); left = total_n - stated
                    n = left // len(unstated) + (1 if k < left % len(unstated) else 0)
                    assumed = len({u['unit'] for u in unstated}) > 1  # the total is stated, the split between kinds is our guess
                elif r['plural']:
                    n, assumed = 2, True
                else:
                    n = 1
            items.append({'n': n, 'what': r['what'], 'unit': r['unit'], 'est': r['est'], 'assumed': assumed})
        # merge duplicates ("iPhone 16 / iPhone 16 Plus" style splits of one product)
        merged = {}
        for it in items:
            k = (it['what'].lower(), it['unit'])
            if k in merged: merged[k]['n'] += it['n']
            else: merged[k] = it
        items = list(merged.values())
    elif rows:
        r = rows[0]
        # price from the whole title when it matches better than the one segment ("18K gold (42) diamond & ... ring")
        unit, est, what = r['unit'], r['est'], r['what']
        if cat == 'jewelry' and len(segs) > 1:
            wu, we = estimate(t, cat)
            if we != 'category' and wu > unit: unit, est = wu, we
        if what not in [a[2] for a in ACC] and len(segs) > 1:
            i = segs.index(r['seg']); pre = []
            for p in reversed(segs[:i]):
                if p in skipped: pre.insert(0, p)
                else: break
            what = _label(' & '.join(pre + [r['seg']]))
        items = single(unit, est, what, r['plural'], r['n'], codes, r['suffix'])
    else:
        unit, est = estimate(t, cat)
        mi = match_item(t, cat, estimate)
        if mi: unit, est = mi[0], mi[1]
        items = single(unit, est, _label(t) or title[:48], _plural(' ' + t.lower() + ' '), seg_count(t, lotctx, cat == 'vehicles'))
    order = {'model': 0, 'type': 1, 'category': 2}
    worst = max((it['est'] for it in items), key=lambda e: order[e])
    assumed = any(it['assumed'] for it in items)
    return {'items': items, 'qty': sum(it['n'] for it in items), 'total': sum(it['n'] * it['unit'] for it in items),
            'est': 'category' if assumed else worst, 'assumed': assumed, 'more': more, 'weight': weight}
