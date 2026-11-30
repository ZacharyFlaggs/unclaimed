"""Build data/lots.json for the trading-board app from GSA Auctions API rows only.

Usage: python3 gsa_build.py RAW_GSA_JSON OUT_JSON
RAW rows come from api.gsa.gov/assets/gsaauctions/v2/auctions (fields renamed by the
collector: saleNo, lotNo, start, end, title, city, state, zip, status, bidders, bid,
reserve, inc, agency, bureau, url, desc).
"""
import json, re, sys, datetime
from refresh import classify, STATE_CENTER
import value

NOW = datetime.datetime.now(datetime.timezone.utc)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE = re.compile(r"\(?\b\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}\b")

def clean(s):
    s = EMAIL.sub('', s or ''); s = PHONE.sub('', s)
    s = re.sub(r"&quot;", '"', s); s = re.sub(r"&amp;", '&', s); s = re.sub(r"&#39;", "'", s)
    return re.sub(r"\s+", ' ', s).strip()

def tidy_title(t):
    t = re.sub(r"\s+", ' ', t or '').strip(' .')
    if t.isupper() and len(t) > 4:  # "LOGITECH HEADSETS (1 LOT)" -> "Logitech Headsets (1 Lot)"
        t = ' '.join(w if (len(w) <= 3 and w.isalpha() is False) or re.match(r"^[A-Z]{2,4}\d", w) else w.capitalize() for w in t.split())
    return t

def main(src, out):
    raw = json.load(open(src))
    rows, feed_updated = (raw["rows"], raw.get("feedUpdated")) if isinstance(raw, dict) else (raw, None)
    lots = []
    for r in rows:
        status = (r.get('status') or '').strip().lower()
        if status not in ('active', 'preview'): continue
        end = (r.get('end') or '')[:10]
        if not end: continue
        closes = f"{end}T22:00:00Z"
        if closes < NOW.strftime('%Y-%m-%dT%H:%M:%SZ'): continue
        m = re.search(r"/preview/(\d+)", r.get('url') or '')
        lid = 'gsa' + (m.group(1) if m else f"{r['saleNo']}-{r['lotNo']}")
        st = (r.get('state') or '').strip().upper()[:2]
        lat, lon = STATE_CENTER.get(st, (39.8, -98.6))
        title = tidy_title(r.get('title'))
        desc = clean(r.get('desc'))
        cat, tech = classify(title)
        if re.search(r"travel trailer|camper|motor ?home|fifth wheel|\brv\b|snowmobile|\batv\b|utv|golf cart", title, re.I): cat = 'vehicles'
        bid = r.get('bid')
        l = dict(id=lid, src='GSA Auctions', sale=r.get('saleNo'), lotNo=r.get('lotNo'), url=r.get('url') or 'https://www.gsaauctions.gov/',
                 title=title, cat=cat, tech=tech, status='open' if status == 'active' else 'preview',
                 opens=(r.get('start') or '')[:10], closes=closes, closeDay=True,
                 bid=float(bid) if bid is not None else 0.0, bids=int(r.get('bidders') or 0), bidsAre='bidders', hasBid=bid is not None,
                 inc=r.get('inc'), reserve=bool(r.get('reserve')),
                 agency=(r.get('agency') or '').strip(), seller=(r.get('bureau') or r.get('agency') or 'Federal agency').strip(),
                 city=(r.get('city') or '').strip().title(), state=st, zip=(r.get('zip') or '')[:5], county='',
                 lat=lat, lon=lon, approxLoc=True, loc=f"{(r.get('city') or '').strip().title()}, {st}",
                 grade='As-is', cond='Sold as-is, where-is by the federal government.', premium=None, miles=None,
                 summary=desc[:420] + ('…' if len(desc) > 420 else ''))
        value.enrich(l, desc, {})
        l['ship'] = 'pickup'; l['shipCost'] = None  # GSA sales are pickup unless the listing says otherwise
        if re.search(r"\bship(ping)? (is )?available|will ship|seller will ship", desc, re.I): l['ship'] = 'available'
        lots.append(l)
    lots.sort(key=lambda l: (l['closes'], l['id']))
    json.dump({'scrapedAt': NOW.strftime('%Y-%m-%dT%H:%M:%SZ'), 'feedUpdated': feed_updated, 'source': 'GSA Auctions API (api.gsa.gov)', 'lots': lots},
              open(out, 'w'), separators=(',', ':'))
    from collections import Counter
    print(len(lots), Counter(l['status'] for l in lots), Counter(l['cat'] for l in lots).most_common(9))

if __name__ == '__main__':
    main(*sys.argv[1:3])
