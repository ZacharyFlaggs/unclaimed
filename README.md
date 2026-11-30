# Unclaimed: Government Surplus Board

A live board of every federal surplus auction lot from the official GSA Auctions API, with an estimated value and a buy / hold / over signal for each lot.

**Website:** https://zacharyflaggs.github.io/unclaimed/

## How it updates

GitHub runs the "Update board" job every 5 minutes (busy times can delay a run). It:

1. calls the GSA Auctions API with the key saved in this repository's secrets,
2. estimates each lot's value (item counts, condition, age, parts-only),
3. republishes the website with the new data. If GSA can't be reached, the current board stays up.

An open page checks for new data every minute and updates bids, values and signals in place. Changed bids flash green (up) or red (down); new lots flash purple.

No Claude or Apify usage is involved. To refresh right away: **Actions** tab → **Update board** → **Run workflow**.

## One-time setup

1. **Add the API key:** Settings → Secrets and variables → Actions → **New repository secret**. Name: `GSA_API_KEY`. Secret: your api.data.gov key.
2. **Turn on the website:** Settings → Pages → under "Build and deployment", set **Source** to **GitHub Actions**.
3. Run the job once: Actions → Update board → Run workflow.

## What's in here

| Path | What it is |
|---|---|
| `site/index.html` | The board itself |
| `site/data/lots.json` | A starter copy of the data; the live site gets a fresh copy every run |
| `scripts/fetch_gsa.py` | Downloads lots from the GSA API |
| `scripts/gsa_build.py` | Builds the data file; removes emails and phone numbers |
| `scripts/value.py`, `scripts/lotparse.py` | The value model: retail prices, item counts, condition |
| `scripts/refresh.py` | Category and state helpers used by the build |
| `.github/workflows/update.yml` | The 5-minute schedule |

Data: GSA Auctions API (api.gsa.gov). Bidding happens on gsaauctions.gov. Estimated values are a model, not appraisals.
