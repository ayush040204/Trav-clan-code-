"""
Weather-Cancellation Analyzer (Set A)
-------------------------------------
Question: are heavy-rain or extreme-heat check-in days associated with higher
cancellation / no-show rates for Goa and Manali bookings in 2024?

Run:  python weather_cancellation.py          (or  %run weather_cancellation.py  in Jupyter)
"""
import os
import time
import requests
import numpy as np
import pandas as pd
from scipy import stats
import matplotlib.pyplot as plt

# ------------------------------------------------------------------ settings
CSV_PATH = "/Users/ayushjoshi/Downloads/hotel_bookings (1).csv"   # <-- your CSV path
OUT_DIR = "outputs"
CACHE_DIR = os.path.join(OUT_DIR, "weather_cache")
API_URL = "https://archive-api.open-meteo.com/v1/era5"
HEAVY_RAIN_MM = 10.0          # design decision: >= 10 mm/day counts as heavy rain
HEAT_PERCENTILE = 0.90        # design decision: extreme heat = top 10% of max-temp days, per city
CITIES = {                    # city -> (latitude, longitude), mapped by hand
    "Goa":    (15.4909, 73.8278),   # Panaji
    "Manali": (32.2432, 77.1892),
}
os.makedirs(CACHE_DIR, exist_ok=True)


# ------------------------------------------------------------------ 1. API call
def fetch_city_weather(city, lat, lon, start="2024-01-01", end="2024-12-31",
                       retries=3, timeout=30):
    """One API call per city for the whole year (not one per booking).
    Never crashes the run: returns None if the API stays unreachable."""
    cache_file = os.path.join(CACHE_DIR, f"{city}_{start}_{end}.json")
    payload = None

    if os.path.exists(cache_file):                      # re-runs don't hit the API again
        payload = pd.read_json(cache_file, typ="series").to_dict()
        print(f"[{city}] loaded weather from cache")
    else:
        params = {"latitude": lat, "longitude": lon, "start_date": start, "end_date": end,
                  "daily": "precipitation_sum,temperature_2m_max",
                  "timezone": "Asia/Kolkata"}           # so 'daily' matches the local calendar date
        for attempt in range(1, retries + 1):
            try:
                resp = requests.get(API_URL, params=params, timeout=timeout)
                resp.raise_for_status()
                data = resp.json()
                if "daily" not in data or "time" not in data["daily"]:
                    raise ValueError("response has no 'daily' block")
                payload = data
                pd.Series(data).to_json(cache_file)
                print(f"[{city}] API call OK ({len(data['daily']['time'])} days)")
                break
            except (requests.exceptions.RequestException, ValueError) as err:
                print(f"[{city}] attempt {attempt}/{retries} failed: {err}")
                time.sleep(2 ** attempt)                # back off, then retry

    if payload is None:
        print(f"[{city}] WARNING: no weather obtained, city will be skipped")
        return None

    daily = payload["daily"]
    n = len(daily["time"])
    weather = pd.DataFrame({
        "city": city,
        "date": pd.to_datetime(daily["time"]),
        "precip_mm": pd.to_numeric(pd.Series(daily.get("precipitation_sum", [None] * n)), errors="coerce"),
        "temp_max_c": pd.to_numeric(pd.Series(daily.get("temperature_2m_max", [None] * n)), errors="coerce"),
    })
    return weather


# ------------------------------------------------------------------ 2. bookings
def load_bookings():
    df = pd.read_csv(CSV_PATH, keep_default_na=False, na_values=[""],     # Footnote 7
                     parse_dates=["booking_date", "checkin_date", "checkout_date"])
    sample = df[df["property_city"].isin(CITIES) & (df["checkin_date"].dt.year == 2024)].copy()
    sample["city"] = sample["property_city"]
    sample["date"] = sample["checkin_date"].dt.normalize()
    sample["cancelled"] = (sample["booking_status"] == "Cancelled").astype(int)
    sample["no_show"] = (sample["booking_status"] == "No-Show").astype(int)
    sample["disrupted"] = sample["cancelled"] | sample["no_show"]
    print(f"Sample: {len(sample)} bookings, {sample.groupby(['city','date']).ngroups} unique city-dates")
    return sample


# ------------------------------------------------------------------ 3. merge
def merge_weather(bookings, weather):
    before = len(bookings)
    merged = bookings.merge(weather, on=["city", "date"], how="left", validate="many_to_one")
    assert len(merged) == before, "merge changed the row count - check join keys"
    matched = merged["precip_mm"].notna().mean()
    print(f"Merge OK: {before} rows kept, weather matched on {matched:.1%} of bookings")
    merged["heavy_rain"] = merged["precip_mm"] >= HEAVY_RAIN_MM
    heat_cut = merged.groupby("city")["temp_max_c"].transform(lambda s: s.quantile(HEAT_PERCENTILE))
    merged["extreme_heat"] = merged["temp_max_c"] >= heat_cut
    return merged


# ------------------------------------------------------------------ 4. analysis
def rate_table(df, flag):
    g = df.groupby(flag).agg(bookings=("booking_id", "count"), cancelled=("cancelled", "sum"),
                             no_show=("no_show", "sum"), disrupted=("disrupted", "sum"))
    for col in ["cancelled", "no_show", "disrupted"]:
        g[f"{col}_rate_%"] = (g[col] / g["bookings"] * 100).round(1)
    return g


def compare(df, flag, outcome="disrupted"):
    """Fisher exact test of outcome vs flag. Returns rates, difference in pp, p-value."""
    d = df.dropna(subset=["precip_mm"])
    a = d[d[flag]][outcome]
    b = d[~d[flag]][outcome]
    if len(a) == 0 or len(b) == 0:
        return None
    table = [[a.sum(), len(a) - a.sum()], [b.sum(), len(b) - b.sum()]]
    p = stats.fisher_exact(table)[1]
    return {"flag_n": int(len(a)), "flag_rate_%": float(round(a.mean() * 100, 1)),
            "other_n": int(len(b)), "other_rate_%": float(round(b.mean() * 100, 1)),
            "diff_pp": float(round((a.mean() - b.mean()) * 100, 1)), "p_value": float(round(p, 4))}


def main():
    bookings = load_bookings()
    frames = [fetch_city_weather(c, *xy) for c, xy in CITIES.items()]
    frames = [f for f in frames if f is not None]
    if not frames:
        print("No weather data could be fetched; stopping cleanly.")
        return
    merged = merge_weather(bookings, pd.concat(frames, ignore_index=True))
    merged.to_csv(os.path.join(OUT_DIR, "bookings_with_weather.csv"), index=False)

    print("\n=== Heavy rain (>= %.0f mm) vs other days ===" % HEAVY_RAIN_MM)
    for city in list(CITIES) + ["Both"]:
        sub = merged if city == "Both" else merged[merged["city"] == city]
        for outcome in ["cancelled", "disrupted"]:
            print(city, outcome, compare(sub, "heavy_rain", outcome))

    print("\n=== Extreme heat (top 10% of max-temp days per city) ===")
    for city in CITIES:
        print(city, "disrupted", compare(merged[merged["city"] == city], "extreme_heat", "disrupted"))

    # Is it the RAIN or just the SEASON? Compare heavy-rain vs dry days INSIDE Goa's Jun-Aug.
    goa = merged[merged["city"] == "Goa"].copy()
    goa["monsoon"] = goa["date"].dt.month.isin([6, 7, 8])
    goa_m = goa[goa["monsoon"]]
    print("\n=== Goa, Jun-Aug only: heavy-rain days vs lighter days ===")
    print(rate_table(goa_m.dropna(subset=["precip_mm"]), "heavy_rain"))
    print(compare(goa_m, "heavy_rain", "cancelled"))
    print("\nGoa cancellation rate, monsoon vs not:",
          round(goa[goa.monsoon].cancelled.mean() * 100, 1), "vs", round(goa[~goa.monsoon].cancelled.mean() * 100, 1))

    # rain buckets for Goa (dose-response)
    goa["rain_band"] = pd.cut(goa["precip_mm"], [-0.01, 0.1, 10, 30, 1000],
                              labels=["dry (<0.1)", "light (0.1-10)", "heavy (10-30)", "very heavy (30+)"])
    bands = goa.groupby("rain_band", observed=True).agg(bookings=("booking_id", "count"),
                                                        cancel_rate=("cancelled", "mean"))
    bands["cancel_rate"] = (bands["cancel_rate"] * 100).round(1)
    print("\n=== Goa: cancellation rate by rainfall band ===")
    print(bands)

    # Figure 4
    fig, ax = plt.subplots(1, 2, figsize=(12, 5))
    rows = []
    for city in CITIES:
        sub = merged[(merged["city"] == city)].dropna(subset=["precip_mm"])
        for label, mask in [("Heavy rain", sub["heavy_rain"]), ("Other days", ~sub["heavy_rain"])]:
            rows.append({"city": city, "day type": label, "rate": sub[mask]["disrupted"].mean() * 100})
    pv = pd.DataFrame(rows).pivot(index="city", columns="day type", values="rate")
    pv.plot(kind="bar", ax=ax[0], rot=0, color=["#c0392b", "#95a5a6"])
    ax[0].set_ylabel("Cancelled or no-show rate (%)")
    ax[0].set_title("Heavy-rain vs other check-in days")
    bands["cancel_rate"].plot(kind="bar", ax=ax[1], rot=15, color="#2980b9")
    ax[1].set_ylabel("Cancellation rate (%)"); ax[1].set_xlabel("Rainfall on check-in date")
    ax[1].set_title("Goa: cancellation rate by rainfall")
    fig.suptitle("Figure 4: Weather on check-in date vs cancellations (Goa and Manali, 2024)")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT_DIR, "fig4_weather_cancellation.png"), dpi=200)
    try:
        get_ipython(); plt.show()
    except NameError:
        plt.close(fig)
    print("\nSaved: outputs/bookings_with_weather.csv and outputs/fig4_weather_cancellation.png")


if __name__ == "__main__":
    main()
