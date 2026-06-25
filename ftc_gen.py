#!/usr/bin/env python3
"""
Fetch team names + season OPRs from FTCScout, predict match winners.
Uses schema introspection to find the correct type names automatically.
Outputs: teams_opr.csv, match_predictions.csv
"""

import csv
import sys
import numpy as np
import requests

GQL    = "https://api.ftcscout.org/graphql"
REST   = "https://api.ftcscout.org/rest/v1"
SEASON = 2025

SCHEDULE = [
    ("Saturday", "12:50 PM",  1, 23400,   365, 12599, 19448),
    ("Saturday", "12:56 PM",  2, 23928, 23435, 18442, 23641),
    ("Saturday",  "1:02 PM",  3, 20265, 19564, 22489, 25650),
    ("Saturday",  "1:08 PM",  4, 11525, 18270, 24064,  9791),
    ("Saturday",  "1:14 PM",  5, 23268,  8393,  5477, 22437),
    ("Saturday",  "1:20 PM",  6, 24180,  7149, 23521, 19652),
    ("Saturday",  "1:26 PM",  7, 10809,  9879,   772, 25444),
    ("Saturday",  "1:32 PM",  8, 23213, 23305,  8721, 30579),
    ("Saturday",  "1:38 PM",  9, 19066, 14270, 19862, 26112),
    ("Saturday",  "1:44 PM", 10, 32896, 19376, 21087,  3565),
    ("Saturday",  "1:50 PM", 11, 11260,  7244, 30030, 12808),
    ("Saturday",  "1:56 PM", 12, 23641, 12599,  9879, 25650),
    ("Saturday",  "2:02 PM", 13, 20265,  5477, 23435, 23213),
    ("Saturday",  "2:08 PM", 14, 19448, 18442,  8721, 11525),
    ("Saturday",  "2:14 PM", 15,   365, 23268, 24064, 10809),
    ("Saturday",  "2:20 PM", 16, 12808, 30579,  9791, 24180),
    ("Saturday",  "2:26 PM", 17, 26112, 23928, 30030, 22489),
    ("Saturday",  "2:32 PM", 18, 25444, 19066, 11260,  7149),
    ("Saturday",  "2:38 PM", 19, 21087,   772, 19564, 19652),
    ("Saturday",  "2:44 PM", 20, 23521, 22437, 14270, 32896),
    ("Saturday",  "2:50 PM", 21, 18270,  7244,  3565,  8393),
    ("Saturday",  "2:56 PM", 22, 23305, 23400, 19862, 19376),
    ("Saturday",  "3:02 PM", 23, 22489,   365, 25444, 18442),
    ("Saturday",  "3:08 PM", 24, 30030, 19066, 21087,  8721),
    ("Saturday",  "3:14 PM", 25, 23213, 32896, 11260,   772),
    ("Saturday",  "3:20 PM", 26,  5477, 14270,  9791, 23641),
    ("Saturday",  "3:26 PM", 27, 23268, 18270, 23305, 23928),
    ("Saturday",  "3:32 PM", 28, 25650,  3565, 22437, 10809),
    ("Saturday",  "3:38 PM", 29, 12599, 19652, 12808, 19862),
    ("Saturday",  "3:44 PM", 30, 24064, 19448, 24180,  7244),
    ("Saturday",  "3:50 PM", 31, 30579, 19376, 23521, 20265),
    ("Saturday",  "3:56 PM", 32, 26112, 19564,  8393, 11525),
    ("Saturday",  "4:02 PM", 33,  7149,  9879, 23400, 23435),
    ("Saturday",  "4:08 PM", 34, 32896, 19862, 18270, 22489),
    ("Saturday",  "4:14 PM", 35, 25444, 12808, 14270, 19448),
    ("Saturday",  "4:20 PM", 36, 19652, 24064, 20265, 22437),
    ("Saturday",  "4:26 PM", 37, 18442, 25650, 21087, 24180),
    ("Saturday",  "4:32 PM", 38, 23641, 10809, 23521, 11260),
    ("Saturday",  "4:38 PM", 39,  9791,  8721, 23928,  9879),
    ("Saturday",  "4:44 PM", 40,  7149, 12599,  7244, 23268),
    ("Saturday",  "4:50 PM", 41,  3565, 26112, 23305,  5477),
    ("Saturday",  "4:56 PM", 42, 19376, 23435,   772,  8393),
    ("Saturday",  "5:02 PM", 43, 23400, 11525, 30579, 19066),
    ("Saturday",  "5:08 PM", 44,   365, 30030, 19564, 23213),
    ("Saturday",  "5:14 PM", 45, 19862, 23521, 23268, 25444),
    ("Saturday",  "5:20 PM", 46, 25650,  9791, 19652, 11260),
    ("Saturday",  "5:26 PM", 47, 26112, 21087, 23435, 12808),
    ("Saturday",  "5:32 PM", 48,  8393, 12599,  8721, 32896),
    (  "Sunday",  "8:00 AM", 49, 30579, 30030,  5477, 24064),
    (  "Sunday",  "8:06 AM", 50, 24180, 23213, 14270, 23928),
    (  "Sunday",  "8:12 AM", 51, 23641, 19448, 23305, 22437),
    (  "Sunday",  "8:18 AM", 52, 18270,   772, 18442, 20265),
    (  "Sunday",  "8:24 AM", 53,  9879, 19564, 19376, 19066),
    (  "Sunday",  "8:30 AM", 54, 10809, 23400, 22489,  7244),
    (  "Sunday",  "8:36 AM", 55,   365,  3565, 11525,  7149),
    (  "Sunday",  "8:42 AM", 56, 19448, 30579, 23435, 25650),
    (  "Sunday",  "8:48 AM", 57, 23268, 18442, 23213,  9791),
    (  "Sunday",  "8:54 AM", 58, 14270, 21087,  8393, 23305),
    (  "Sunday",  "9:00 AM", 59, 12808,  8721,   772, 23521),
    (  "Sunday",  "9:06 AM", 60,  7244, 20265, 32896,   365),
    (  "Sunday",  "9:12 AM", 61, 19862,  7149, 22437, 30030),
    (  "Sunday",  "9:18 AM", 62, 11525, 22489,  9879, 11260),
    (  "Sunday",  "9:24 AM", 63, 19376, 26112, 12599, 24180),
    (  "Sunday",  "9:30 AM", 64, 23928, 25444, 19652, 23400),
    (  "Sunday",  "9:36 AM", 65,  3565, 24064, 19066, 23641),
    (  "Sunday",  "9:42 AM", 66, 19564,  5477, 10809, 18270),
    (  "Sunday",  "9:48 AM", 67,  8393, 23521,  9879, 30030),
    (  "Sunday",  "9:54 AM", 68, 22437, 24180,   772,   365),
    (  "Sunday", "10:00 AM", 69,  7244, 23928, 30579, 19862),
    (  "Sunday", "10:06 AM", 70, 23400,  8721, 20265,  3565),
    (  "Sunday", "10:12 AM", 71, 22489,  5477, 19448, 21087),
    (  "Sunday", "10:18 AM", 72, 12808, 23305, 19564, 18442),
    (  "Sunday", "10:24 AM", 73, 11260, 14270, 19376, 23268),
    (  "Sunday", "10:30 AM", 74, 23435, 11525, 25444, 12599),
    (  "Sunday", "10:36 AM", 75,  9791, 32896, 19066, 10809),
    (  "Sunday", "10:42 AM", 76, 25650, 23213,  7149, 24064),
    (  "Sunday", "10:48 AM", 77, 19652, 23641, 26112, 18270),
    (  "Sunday", "10:54 AM", 78, 24180, 19862,  3565,  9879),
    (  "Sunday", "11:00 AM", 79, 22437, 25444,  7244, 21087),
    (  "Sunday", "11:06 AM", 80,  5477, 23521, 18442, 23400),
    (  "Sunday", "11:12 AM", 81, 24064, 14270,  8721, 19564),
    (  "Sunday", "11:18 AM", 82, 11525, 19652, 23213, 19376),
    (  "Sunday", "11:24 AM", 83, 18270, 11260, 12599, 30579),
    (  "Sunday", "11:30 AM", 84, 10809, 12808, 23928,  8393),
    (  "Sunday", "11:36 AM", 85, 25650, 23268, 32896, 26112),
    (  "Sunday", "11:42 AM", 86, 30030,  9791, 19448, 20265),
    (  "Sunday", "11:48 AM", 87, 19066, 23305,   365, 23435),
    (  "Sunday", "11:54 AM", 88, 23641,   772,  7149, 22489),
]

ALL_TEAMS = sorted({t for _, _, _, r1, r2, b1, b2 in SCHEDULE for t in (r1, r2, b1, b2)})


def gql(query, variables=None):
    r = requests.post(GQL, json={"query": query, "variables": variables or {}}, timeout=20)
    r.raise_for_status()
    return r.json()


def discover_stats_types():
    """
    Introspect the schema to find which concrete types carry OPR data
    (e.g. TeamMatchStats2025) and what OPR sub-fields they expose.
    Returns a list of (type_name, opr_field_names) tuples.
    """
    q = """
    {
      __schema {
        types {
          name
          kind
          fields {
            name
            type { name kind ofType { name kind } }
          }
        }
      }
    }
    """
    data = gql(q)
    types = {t["name"]: t for t in data["data"]["__schema"]["types"] if t.get("fields")}

    # Find types that have an "opr" field
    opr_holders = []
    for name, t in types.items():
        for f in t["fields"]:
            if f["name"] == "opr":
                # Find the opr type's fields to get the actual score sub-fields
                opr_type_name = (f["type"].get("name") or
                                 (f["type"].get("ofType") or {}).get("name"))
                opr_fields = []
                if opr_type_name and opr_type_name in types:
                    opr_fields = [ff["name"] for ff in types[opr_type_name]["fields"]]
                opr_holders.append((name, opr_fields))
                break

    return opr_holders


def build_team_query(stats_types):
    """Build a teamByNumber query using the discovered concrete stats types."""
    fragments = "\n          ".join(
        f"... on {name} {{ opr {{ totalPointsNp totalPoints }} }}"
        for name, _ in stats_types
    )
    return f"""
    query T($num: Int!, $season: Int!) {{
      teamByNumber(number: $num) {{
        name
        events(season: $season) {{
          stats {{
            {fragments}
          }}
        }}
      }}
    }}
    """


def fetch_team(num, query):
    try:
        data = gql(query, {"num": num, "season": SEASON})
        t = (data.get("data") or {}).get("teamByNumber")
        if not t:
            return str(num), None
        name = t.get("name") or str(num)
        oprs = []
        for ev in t.get("events") or []:
            stats = ev.get("stats") or {}
            opr   = stats.get("opr") or {}
            v = opr.get("totalPointsNp") if opr.get("totalPointsNp") is not None else opr.get("totalPoints")
            if v is not None:
                oprs.append(float(v))
        avg = sum(oprs) / len(oprs) if oprs else None
        return name, avg
    except Exception as e:
        print(f"  WARNING team {num}: {e}", file=sys.stderr)
        return str(num), None


def main():
    # ── 1. Discover schema ────────────────────────────────────────────────────
    print("Discovering FTCScout schema…")
    try:
        stats_types = discover_stats_types()
        if stats_types:
            print(f"  Found stats types: {[n for n, _ in stats_types]}")
        else:
            print("  No OPR types found via introspection — will try direct query.")
            stats_types = []
    except Exception as e:
        print(f"  Introspection failed: {e}")
        stats_types = []

    team_query = build_team_query(stats_types) if stats_types else """
    query T($num: Int!, $season: Int!) {
      teamByNumber(number: $num) {
        name
        events(season: $season) {
          stats { opr { totalPointsNp totalPoints } }
        }
      }
    }
    """

    # ── 2. Fetch team names + OPRs ────────────────────────────────────────────
    print(f"\nFetching data for {len(ALL_TEAMS)} teams…")
    team_data = {}
    for i, num in enumerate(ALL_TEAMS, 1):
        name, opr = fetch_team(num, team_query)
        team_data[num] = {"name": name, "opr": opr}
        opr_str = f"{opr:.2f}" if opr is not None else "N/A"
        print(f"  [{i:2}/{len(ALL_TEAMS)}] {num:>6}  {name:<45}  OPR: {opr_str}")

    # ── 3. teams_opr.csv ─────────────────────────────────────────────────────
    ranked = sorted(
        team_data.items(),
        key=lambda kv: kv[1]["opr"] if kv[1]["opr"] is not None else -1,
        reverse=True,
    )
    with open("teams_opr.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Rank", "Team Number", "Team Name", "Season OPR (avg totalPointsNp)"])
        for rank, (num, d) in enumerate(ranked, 1):
            w.writerow([rank, num, d["name"],
                        f"{d['opr']:.2f}" if d["opr"] is not None else "N/A"])
    print("\nWrote teams_opr.csv")

    # ── 4. match_predictions.csv ──────────────────────────────────────────────
    with open("match_predictions.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow([
            "Match #", "Day", "Time",
            "Red 1", "Red 2", "Blue 1", "Blue 2",
            "Red Pred Score", "Blue Pred Score",
            "Predicted Winner", "Margin",
        ])
        for day, time, mnum, r1, r2, b1, b2 in SCHEDULE:
            r_opr = sum(team_data[t]["opr"] or 0 for t in (r1, r2))
            b_opr = sum(team_data[t]["opr"] or 0 for t in (b1, b2))
            margin = abs(r_opr - b_opr)
            winner = "Red" if r_opr >= b_opr else "Blue"
            w.writerow([mnum, day, time, r1, r2, b1, b2,
                        f"{r_opr:.2f}", f"{b_opr:.2f}", winner, f"{margin:.2f}"])
    print("Wrote match_predictions.csv")
    print("\nDone.")


if __name__ == "__main__":
    main()
