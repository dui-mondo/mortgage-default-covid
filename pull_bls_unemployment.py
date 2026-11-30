"""
Pull monthly state unemployment rates (seasonally adjusted) from the
U.S. Bureau of Labor Statistics (BLS) Public Data API v1 (LAUS program)
and write data/bls_state_unemployment.csv.

Usage:
    python pull_bls_unemployment.py
    python pull_bls_unemployment.py 2018 2022 data/bls_state_unemployment.csv

Series ID format: LASST{FIPS}0000000000003
    LA  = Local Area Unemployment Statistics
    S   = Seasonally adjusted
    ST  = Statewide (2-digit FIPS + 11 zeros)
    03  = Unemployment rate (%)
"""
import csv
import json
import sys
import urllib.request
from pathlib import Path

API_URL = "https://api.bls.gov/publicAPI/v1/timeseries/data/"

# All 50 states + DC + PR (2-digit FIPS -> (USPS abbreviation, full name))
STATES = {
    "01": ("AL", "Alabama"), "02": ("AK", "Alaska"), "04": ("AZ", "Arizona"),
    "05": ("AR", "Arkansas"), "06": ("CA", "California"), "08": ("CO", "Colorado"),
    "09": ("CT", "Connecticut"), "10": ("DE", "Delaware"), "11": ("DC", "District of Columbia"),
    "12": ("FL", "Florida"), "13": ("GA", "Georgia"), "15": ("HI", "Hawaii"),
    "16": ("ID", "Idaho"), "17": ("IL", "Illinois"), "18": ("IN", "Indiana"),
    "19": ("IA", "Iowa"), "20": ("KS", "Kansas"), "21": ("KY", "Kentucky"),
    "22": ("LA", "Louisiana"), "23": ("ME", "Maine"), "24": ("MD", "Maryland"),
    "25": ("MA", "Massachusetts"), "26": ("MI", "Michigan"), "27": ("MN", "Minnesota"),
    "28": ("MS", "Mississippi"), "29": ("MO", "Missouri"), "30": ("MT", "Montana"),
    "31": ("NE", "Nebraska"), "32": ("NV", "Nevada"), "33": ("NH", "New Hampshire"),
    "34": ("NJ", "New Jersey"), "35": ("NM", "New Mexico"), "36": ("NY", "New York"),
    "37": ("NC", "North Carolina"), "38": ("ND", "North Dakota"), "39": ("OH", "Ohio"),
    "40": ("OK", "Oklahoma"), "41": ("OR", "Oregon"), "42": ("PA", "Pennsylvania"),
    "44": ("RI", "Rhode Island"), "45": ("SC", "South Carolina"), "46": ("SD", "South Dakota"),
    "47": ("TN", "Tennessee"), "48": ("TX", "Texas"), "49": ("UT", "Utah"),
    "50": ("VT", "Vermont"), "51": ("VA", "Virginia"), "53": ("WA", "Washington"),
    "54": ("WV", "West Virginia"), "55": ("WI", "Wisconsin"), "56": ("WY", "Wyoming"),
    "72": ("PR", "Puerto Rico"),
}


def fetch_batch(series_ids: list[str], start_year: str, end_year: str) -> list[dict]:
    payload = json.dumps({
        "seriesid": series_ids,
        "startyear": start_year,
        "endyear": end_year,
    }).encode("utf-8")
    req = urllib.request.Request(
        API_URL,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    if body.get("status") != "REQUEST_SUCCEEDED":
        raise RuntimeError(f"BLS API error: {body.get('status')} - {body.get('message')}")
    return body["Results"]["series"]


def main():
    start_year = sys.argv[1] if len(sys.argv) > 1 else "2018"
    end_year = sys.argv[2] if len(sys.argv) > 2 else "2022"
    out_path = Path(sys.argv[3]) if len(sys.argv) > 3 else Path("data/bls_state_unemployment.csv")

    all_series = [f"LASST{fips}0000000000003" for fips in sorted(STATES)]
    rows = []

    # BLS API v1 allows up to 25 series per request
    for i in range(0, len(all_series), 25):
        batch = all_series[i : i + 25]
        for series in fetch_batch(batch, start_year, end_year):
            sid = series["seriesID"]
            fips = sid[5:7]
            abbr, name = STATES[fips]
            for obs in series["data"]:
                period_code = obs["period"]
                if not (period_code.startswith("M") and "01" <= period_code[1:] <= "12"):
                    continue
                year = int(obs["year"])
                month = int(period_code[1:])
                raw_val = obs["value"].strip()
                try:
                    val = f"{float(raw_val):.1f}"
                except ValueError:
                    val = ""  # BLS '-' (e.g. PR Mar-Apr 2020 survey suspension)
                rows.append({
                    "state": abbr,
                    "state_name": name,
                    "fips": fips,
                    "series_id": sid,
                    "period": f"{year:04d}-{month:02d}-01",
                    "year": year,
                    "month": month,
                    "unemp_rate": val,
                })

    rows.sort(key=lambda r: (r["state"], r["period"]))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fields = ["state", "state_name", "fips", "series_id", "period", "year", "month", "unemp_rate"]
    with out_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    missing = sum(1 for r in rows if r["unemp_rate"] == "")
    print(f"Wrote {len(rows):,} rows ({len(STATES)} states/territories, {missing} missing) -> {out_path}")


if __name__ == "__main__":
    main()
