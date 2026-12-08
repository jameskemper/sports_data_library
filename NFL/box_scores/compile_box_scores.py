"""
Compile all NFL weekly box score files into one master CSV.

Reads NFL/box_scores/<season>/week_<n>.csv for every season folder and writes
NFL/box_scores/box_scores_all.csv. The master file is rebuilt from scratch on
every run, so a game that was "Scheduled" last week and is "Final" now is picked
up automatically.

- Only completed games (status starting with "Final") are kept. Scheduled,
  postponed and canceled games carry 0-0 scores and no stats, so they would
  distort research data.
- Duplicate game_ids are dropped, keeping the most recently scraped copy.
- Weeks 19-22 are the playoffs (Wild Card, Divisional, Conference, Super Bowl).
  A season_type column ("regular" / "postseason") is added for convenience.
"""

import glob
import os
import re

import pandas as pd

BASE_DIR = os.environ.get("NFL_BOX_SCORES_DIR", "NFL/box_scores")
OUTPUT_PATH = os.environ.get("NFL_MASTER_CSV", os.path.join(BASE_DIR, "box_scores_all.csv"))

WEEK_FILE = re.compile(r"(\d{4})[\\/]week_(\d+)\.csv$")


def week_files(base_dir: str) -> list[tuple[int, int, str]]:
    files = []
    for path in glob.glob(os.path.join(base_dir, "*", "week_*.csv")):
        m = WEEK_FILE.search(path)
        if m:
            files.append((int(m.group(1)), int(m.group(2)), path))
    return sorted(files)


def main():
    files = week_files(BASE_DIR)
    if not files:
        raise SystemExit(f"No week files found under {BASE_DIR}")

    frames = []
    for season, week, path in files:
        df = pd.read_csv(path, dtype={"game_id": str})
        if df.empty:
            continue
        df["season"] = season
        df["week"] = week
        frames.append(df)

    # Union of columns, in first-seen order (full stat files come first).
    combined = pd.concat(frames, ignore_index=True, sort=False)
    total = len(combined)

    combined = combined[combined["status"].astype(str).str.startswith("Final")]
    completed = len(combined)

    # Files were read oldest -> newest, so keep the last copy of any repeat game.
    combined = combined.drop_duplicates(subset="game_id", keep="last")

    # Drop columns that only ever appear on unplayed games (always empty).
    combined = combined.dropna(axis=1, how="all")

    combined["season_type"] = combined["week"].map(lambda w: "postseason" if w > 18 else "regular")
    cols = list(combined.columns)
    cols.remove("season_type")
    cols.insert(cols.index("week") + 1, "season_type")
    combined = combined[cols]

    combined = combined.sort_values(["season", "week", "date", "game_id"]).reset_index(drop=True)
    combined.to_csv(OUTPUT_PATH, index=False)

    print(f"Read {len(files)} week files, {total:,} rows")
    print(f"Dropped {total - completed:,} games that are not final yet")
    print(f"Dropped {completed - len(combined):,} duplicate games")
    print(f"Wrote {len(combined):,} games "
          f"({combined['season'].min()}-{combined['season'].max()}) to {OUTPUT_PATH}")
    latest = combined[combined["season"] == combined["season"].max()]
    print(f"Latest week included: {latest['season'].iloc[0]} week {latest['week'].max()}")


if __name__ == "__main__":
    main()
