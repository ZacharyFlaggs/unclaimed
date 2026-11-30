"""Download every current lot from the official GSA Auctions API.

Usage: GSA_API_KEY=... python3 scripts/fetch_gsa.py OUT.json

The API answers with a redirect to a JSON file of all active and preview lots.
Rows are saved with the field names gsa_build.py expects. Lot descriptions are
stripped of HTML here; gsa_build.py later removes emails and phone numbers.
"""
import html, json, os, re, sys, urllib.request

API = "https://api.gsa.gov/assets/gsaauctions/v2/auctions?api_key={key}&format=JSON"


def strip(s, limit=2500):
    s = re.sub(r"<[^>]+>", " ", s or "")
    s = html.unescape(s).replace("\xa0", " ")
    return re.sub(r"\s+", " ", s).strip()[:limit]


def main(out):
    key = os.environ.get("GSA_API_KEY", "").strip()
    if not key:
        sys.exit("GSA_API_KEY is not set. Add it as a repository secret (see README).")
    req = urllib.request.Request(API.format(key=key), headers={"User-Agent": "unclaimed-board/1.0", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        data = json.load(r)
    rows = data.get("Results", data) if isinstance(data, dict) else data
    keep = [{
        "saleNo": r.get("saleNo"), "lotNo": r.get("lotNo"), "start": r.get("aucStartDt"), "end": r.get("aucEndDt"),
        "title": r.get("itemName"), "city": r.get("propertyCity"), "state": r.get("propertyState"), "zip": r.get("propertyZip"),
        "status": r.get("auctionStatus"), "bidders": r.get("biddersCount"), "bid": r.get("highBidAmount"),
        "reserve": r.get("reserve"), "inc": r.get("aucIncrement"), "agency": r.get("agencyName"), "bureau": r.get("bureauName"),
        "url": r.get("itemDescURL"), "desc": strip(r.get("lotInfo")),
    } for r in rows]
    if len(keep) < 10:
        sys.exit(f"The API returned only {len(keep)} lots; keeping the previous data.")
    json.dump(keep, open(out, "w"))
    print(f"fetched {len(keep)} lots")


if __name__ == "__main__":
    main(sys.argv[1])
