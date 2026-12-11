"""
Web Traffic Analytics - one-month analysis of web_sessions.csv and page_views.csv.

Usage:
    python analysis.py                       # uses the latest month in the data
    python analysis.py --month 2024-03       # pick a month (YYYY-MM)
    python analysis.py --sessions data/web_sessions.csv --pageviews data/page_views.csv

Outputs (in outputs/): metrics.csv, top_pages.csv, top_sources.csv, journey.csv,
device_comparison.csv, summary.md and PNG charts.

If your column names differ, edit the CANDIDATES lists or the STAGES regexes below.
"""
import argparse
import re
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

# ---- Column-name candidates (first match wins) -------------------------------------
CANDIDATES = {
    "s_session": ["session_id", "sessionid", "session"],
    "s_user": ["user_id", "user_pseudo_id", "userid", "visitor_id", "client_id", "user"],
    "s_date": ["session_start", "session_start_time", "start_time", "session_date", "date", "timestamp", "datetime"],
    "s_source": ["traffic_source", "source", "source_medium", "channel", "default_channel_group", "medium", "referrer"],
    "s_device": ["device_category", "device", "device_type"],
    "s_duration": ["engagement_time_sec", "engagement_time", "session_duration", "duration_sec", "duration", "time_on_site"],
    "s_engaged": ["engaged", "engaged_session", "is_engaged", "session_engaged"],
    "s_bounce": ["bounced", "bounce", "is_bounce", "bounce_flag"],
    "s_pages": ["page_views", "pageviews", "pages_viewed", "pages_per_session"],
    "p_session": ["session_id", "sessionid", "session"],
    "p_page": ["page_path", "page", "page_url", "url", "page_location", "page_title"],
    "p_time": ["timestamp", "event_time", "viewed_at", "view_time", "time", "date"],
}

# ---- Journey stages: (name, regex matched against the lower-cased page path) -------
STAGES = [
    ("Home", r"^(/|/home|/index(\.html)?|home|homepage)?$"),
    ("Product", r"product|item|/p/|shop|catalog"),
    ("Cart", r"cart|basket|bag"),
    ("Checkout", r"checkout|payment|purchase|order"),
]


def norm_cols(df):
    df.columns = [re.sub(r"[^a-z0-9]+", "_", c.strip().lower()).strip("_") for c in df.columns]
    return df


def pick(df, key, required=False):
    for c in CANDIDATES[key]:
        if c in df.columns:
            return c
    if required:
        raise SystemExit(f"Could not find a column for '{key}'. Columns present: {list(df.columns)}\n"
                         f"Add the right name to CANDIDATES['{key}'] in analysis.py.")
    return None


def to_bool(s):
    if s.dtype == bool:
        return s
    return s.astype(str).str.strip().str.lower().isin(["1", "true", "yes", "y", "t"])


def to_seconds(s):
    """Duration may be numeric seconds or an HH:MM:SS string."""
    num = pd.to_numeric(s, errors="coerce")
    if num.notna().mean() > 0.5:
        return num
    return pd.to_timedelta(s, errors="coerce").dt.total_seconds()


def clean_path(p):
    p = str(p).lower().split("?")[0].split("#")[0]
    p = re.sub(r"^https?://[^/]+", "", p)
    return p if p else "/"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sessions", default="data/web_sessions.csv")
    ap.add_argument("--pageviews", default="data/page_views.csv")
    ap.add_argument("--month", default=None, help="YYYY-MM (default: latest month in data)")
    ap.add_argument("--out", default="outputs")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(exist_ok=True)

    ses = norm_cols(pd.read_csv(a.sessions))
    pv = norm_cols(pd.read_csv(a.pageviews)) if Path(a.pageviews).exists() else None

    c_ses = pick(ses, "s_session", True)
    c_user = pick(ses, "s_user")
    c_date = pick(ses, "s_date", True)
    c_src = pick(ses, "s_source")
    c_dev = pick(ses, "s_device")
    c_dur = pick(ses, "s_duration")
    c_eng = pick(ses, "s_engaged")
    c_bnc = pick(ses, "s_bounce")
    c_pgs = pick(ses, "s_pages")

    ses["_dt"] = pd.to_datetime(ses[c_date], errors="coerce", utc=True).dt.tz_localize(None)
    ses = ses.dropna(subset=["_dt"])
    month = pd.Period(a.month) if a.month else ses["_dt"].dt.to_period("M").max()
    ses = ses[ses["_dt"].dt.to_period("M") == month].copy()
    if ses.empty:
        raise SystemExit(f"No sessions found in {month}")
    d0, d1 = ses["_dt"].min().date(), ses["_dt"].max().date()
    rng = f"{d0} to {d1}"
    print(f"Month: {month}  |  date range in data: {rng}  |  sessions: {len(ses):,}")

    # page views for this month (restricted to this month's sessions)
    if pv is not None:
        p_ses, p_page = pick(pv, "p_session", True), pick(pv, "p_page", True)
        p_time = pick(pv, "p_time")
        pv = pv[pv[p_ses].isin(ses[c_ses])].copy()
        pv["_path"] = pv[p_page].map(clean_path)
        if p_time:
            pv["_t"] = pd.to_datetime(pv[p_time], errors="coerce", utc=True)
    n_pv = len(pv) if pv is not None else int(pd.to_numeric(ses[c_pgs]).sum())
    ses["_pv"] = ses[c_ses].map(pv.groupby(p_ses).size()).fillna(0) if pv is not None else pd.to_numeric(ses[c_pgs])

    # engagement
    ses["_dur"] = to_seconds(ses[c_dur]) if c_dur else pd.NA
    if c_eng:
        ses["_eng"] = to_bool(ses[c_eng])
        eng_note = f"from '{c_eng}' column"
    elif c_bnc:
        ses["_eng"] = ~to_bool(ses[c_bnc])
        eng_note = f"1 - bounce rate ('{c_bnc}' column)"
    else:
        ses["_eng"] = (pd.to_numeric(ses["_dur"], errors="coerce") >= 10) | (ses["_pv"] >= 2)
        eng_note = "GA4-style: session >=10s or >=2 page views"

    users = ses[c_user].nunique() if c_user else None
    avg_eng = pd.to_numeric(ses["_dur"], errors="coerce").mean()
    eng_rate = ses["_eng"].mean()

    metrics = pd.DataFrame([
        ["Users", users, rng],
        ["Sessions", len(ses), rng],
        ["Page views", n_pv, rng],
        ["Avg engagement time (sec)", round(avg_eng, 1), rng],
        ["Engagement rate", f"{eng_rate:.1%}", rng],
        ["Bounce rate", f"{1 - eng_rate:.1%}", rng],
    ], columns=["Metric", "Value", "Date range"])
    metrics.to_csv(out / "metrics.csv", index=False)

    # top pages / sources
    lines = []
    if pv is not None:
        tp = pv.groupby("_path").agg(page_views=(p_ses, "size"), sessions=(p_ses, "nunique")) \
               .sort_values("page_views", ascending=False).head(5).reset_index()
        tp["share_of_page_views"] = (tp["page_views"] / n_pv).map("{:.1%}".format)
        tp["date_range"] = rng
        tp.to_csv(out / "top_pages.csv", index=False)
        fig, ax = plt.subplots(figsize=(8, 4))
        ax.barh(tp["_path"][::-1], tp["page_views"][::-1], color="#2f6fed")
        ax.set_title(f"Top 5 pages by page views ({rng})"); ax.set_xlabel("Page views")
        plt.tight_layout(); fig.savefig(out / "top_pages.png", dpi=150); plt.close(fig)
    if c_src:
        ts = ses.groupby(c_src).agg(sessions=(c_ses, "nunique"), engagement_rate=("_eng", "mean")) \
                .sort_values("sessions", ascending=False).head(3).reset_index()
        ts["share_of_sessions"] = (ts["sessions"] / len(ses)).map("{:.1%}".format)
        ts["engagement_rate"] = ts["engagement_rate"].map("{:.1%}".format)
        ts["date_range"] = rng
        ts.to_csv(out / "top_sources.csv", index=False)
        fig, ax = plt.subplots(figsize=(7, 4))
        ax.bar(ts[c_src].astype(str), ts["sessions"], color="#16a34a")
        ax.set_title(f"Top 3 traffic sources by sessions ({rng})"); ax.set_ylabel("Sessions")
        plt.tight_layout(); fig.savefig(out / "top_sources.png", dpi=150); plt.close(fig)

    # journey / funnel (ordered: each stage must occur after the previous one)
    if pv is not None and "_t" in pv.columns:
        reached = [0] * len(STAGES)
        for _, g in pv.sort_values("_t").groupby(p_ses):
            i = 0
            for path in g["_path"]:
                if i < len(STAGES) and re.search(STAGES[i][1], path):
                    reached[i] += 1
                    i += 1
                    # allow the same page to not double count; continue scanning
        fun = pd.DataFrame({"step": [s[0] for s in STAGES], "sessions": reached})
        fun["pct_of_first_step"] = (fun["sessions"] / max(fun["sessions"].iloc[0], 1)).map("{:.1%}".format)
        prev = fun["sessions"].shift(1)
        fun["dropped_from_prev"] = (prev - fun["sessions"]).astype("Int64")
        fun["drop_off_rate_from_prev"] = ((prev - fun["sessions"]) / prev).map(lambda x: "" if pd.isna(x) else f"{x:.1%}")
        fun["date_range"] = rng
        fun.to_csv(out / "journey.csv", index=False)
        fig, ax = plt.subplots(figsize=(8, 4))
        ax.bar(fun["step"], fun["sessions"], color="#f59e0b")
        for x, v in zip(fun["step"], fun["sessions"]):
            ax.text(x, v, f"{v:,}", ha="center", va="bottom", fontsize=9)
        ax.set_title(f"Visitor journey: sessions reaching each step ({rng})"); ax.set_ylabel("Sessions")
        plt.tight_layout(); fig.savefig(out / "journey.png", dpi=150); plt.close(fig)
        print("\nJourney:\n", fun.to_string(index=False))
    else:
        print("No page timestamp column found - journey skipped (add one to CANDIDATES['p_time']).")

    # device comparison
    if c_dev:
        ses["_device"] = ses[c_dev].astype(str).str.lower()
        dv = ses.groupby("_device").agg(
            users=(c_user, "nunique") if c_user else (c_ses, "nunique"),
            sessions=(c_ses, "nunique"),
            page_views=("_pv", "sum"),
            avg_engagement_sec=("_dur", lambda s: pd.to_numeric(s, errors="coerce").mean()),
            engagement_rate=("_eng", "mean"),
        ).reset_index()
        dv["pages_per_session"] = (dv["page_views"] / dv["sessions"]).round(2)
        dv["avg_engagement_sec"] = dv["avg_engagement_sec"].round(1)
        dv["share_of_sessions"] = (dv["sessions"] / dv["sessions"].sum()).map("{:.1%}".format)
        dv["engagement_rate"] = dv["engagement_rate"].map("{:.1%}".format)
        dv["date_range"] = rng
        dv.to_csv(out / "device_comparison.csv", index=False)
        fig, axes = plt.subplots(1, 3, figsize=(11, 3.6))
        for ax, col, t in zip(axes, ["sessions", "avg_engagement_sec", "pages_per_session"],
                              ["Sessions", "Avg engagement (sec)", "Pages / session"]):
            ax.bar(dv["_device"], dv[col], color="#7c3aed"); ax.set_title(t)
        fig.suptitle(f"Mobile vs desktop ({rng})"); plt.tight_layout()
        fig.savefig(out / "device_comparison.png", dpi=150); plt.close(fig)
        print("\nDevices:\n", dv.to_string(index=False))

    with open(out / "summary.md", "w") as f:
        f.write(f"# Summary for {month} (data range {rng})\n\nEngagement rate basis: {eng_note}\n\n")
        for name in ["metrics", "top_pages", "top_sources", "journey", "device_comparison"]:
            p = out / f"{name}.csv"
            if p.exists():
                f.write(f"## {name}\n\n{pd.read_csv(p).to_markdown(index=False) if hasattr(pd.DataFrame, 'to_markdown') and _has_tabulate() else pd.read_csv(p).to_string(index=False)}\n\n")
    print("\nMetrics:\n", metrics.to_string(index=False))
    print(f"\nAll outputs saved in {out}/")


def _has_tabulate():
    try:
        import tabulate  # noqa: F401
        return True
    except ImportError:
        return False


if __name__ == "__main__":
    main()
