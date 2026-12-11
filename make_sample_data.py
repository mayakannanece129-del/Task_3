"""Generates SYNTHETIC data in sample_data/ ONLY to test that analysis.py runs.
Never use these numbers in your submission - use the real task files."""
import random, pandas as pd
from datetime import datetime, timedelta
random.seed(1)
rows, pvs = [], []
for i in range(3000):
    dev = random.choices(["desktop", "mobile"], [0.55, 0.45])[0]
    t = datetime(2024, 3, 1) + timedelta(minutes=random.randint(0, 31 * 1440 - 1))
    src = random.choices(["google / organic", "direct / none", "facebook / social", "email / newsletter"], [5, 3, 2, 1])[0]
    path = ["/"]
    if random.random() < 0.7: path.append("/product/" + random.choice("abcde"))
    if len(path) > 1 and random.random() < (0.3 if dev == "mobile" else 0.4): path.append("/cart")
    if path[-1] == "/cart" and random.random() < (0.4 if dev == "mobile" else 0.6): path.append("/checkout")
    rows.append(dict(session_id=f"s{i}", user_id=f"u{random.randint(0, 2000)}", session_start=t, traffic_source=src,
                     device_category=dev, engagement_time_sec=random.randint(2, 240), engaged=len(path) > 1))
    for k, p in enumerate(path):
        pvs.append(dict(session_id=f"s{i}", page_path=p, timestamp=t + timedelta(seconds=30 * k)))
pd.DataFrame(rows).to_csv("sample_data/web_sessions.csv", index=False)
pd.DataFrame(pvs).to_csv("sample_data/page_views.csv", index=False)
print("sample_data/ written (synthetic)")
