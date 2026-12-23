# Football League ETL Pipeline

**API → Python → SQL Server → Tableau**

An end-to-end ETL pipeline that pulls football league fixtures from the [API-Football](https://www.api-football.com/) service, transforms and validates them in Python, loads them into SQL Server, and feeds a dynamic Tableau dashboard.

It currently covers Europe's top five leagues (Premier League, La Liga, Serie A, Bundesliga and Ligue 1) for the 2022/23, 2023/24 and 2024/25 seasons.

**Interactive dashboard:** [Football League Overview on Tableau Public](https://public.tableau.com/app/profile/augusto.terra5581/viz/FootballLeagueOverview/LeagueAnalysis)

![Football League Overview dashboard](tableau/screenshots/Football_Dashboard_1.png)
![Football League Overview dashboard](tableau/screenshots/Football_Dashboard_2.png)

---

## Contents

- [Architecture](#architecture)
- [Features](#features)
- [Data included](#data-included)
- [Project structure](#project-structure)
- [Pipeline steps](#pipeline-steps)
- [Data model](#data-model)
- [Data validation](#data-validation)
- [Setup](#setup)
- [Usage](#usage)
- [Tableau dashboard](#tableau-dashboard)
- [Limitations](#limitations)

---

## Architecture

```mermaid
flowchart LR
    A[API-Football<br/>leagues + fixtures] --> B[extract.py]
    B --> C[transform.py<br/>match table + team table]
    C --> D[validate.py<br/>8 checks]
    D -->|all checks pass| E[CSV files<br/>data/processed]
    D -->|all checks pass| F[load.py<br/>SQL Server]
    F --> G[(dbo.team_match_results)]
    G --> H[Tableau dashboard]
```

`main.py` runs every step in order. If any step fails, the pipeline stops, nothing is saved, and the error is written to `logs/etl.log`.

---

## Features

- **Any league, any season**, chosen from the command line (`--league`, `--season`).
- **Leagues only:** cup competitions are detected through the API and rejected before any data is downloaded.
- **Regular season only:** play-offs and tie-breakers are left out, so league tables show only league matches and only the league's own teams.
- **Team-level table** with two rows per match (home and away), built in Python instead of a Tableau pivot.
- **8 validation checks** across both tables; data is only saved when all of them pass.
- **Upsert loading:** new matches are inserted, matches whose data changed (for example a result added after the match was played) are updated, and nothing is ever deleted. Re-running a season adds no duplicates.
- **Logging** of every run to `logs/etl.log`, including full error details.
- **API key kept out of the code** in a `.env` file.

---

## Data included

The database and the Tableau dashboard hold 15 league seasons: 5,330 matches and 10,660 team rows.

| League | Country | ID | 2022/23 | 2023/24 | 2024/25 |
|---|---|---|---|---|---|
| Premier League | England | 39 | 380 matches · 20 teams | 380 · 20 | 380 · 20 |
| La Liga | Spain | 140 | 380 · 20 | 380 · 20 | 380 · 20 |
| Serie A | Italy | 135 | 380 · 20 | 380 · 20 | 380 · 20 |
| Bundesliga | Germany | 78 | 306 · 18 | 306 · 18 | 306 · 18 |
| Ligue 1 | France | 61 | 380 · 20 | 306 · 18 | 306 · 18 |

Ligue 1 went from 20 to 18 teams in 2023/24. Matches that the API includes but that are not part of the regular season are left out:

- **Serie A 2022/23:** the relegation tie-breaker (Spezia v Hellas Verona)
- **Bundesliga:** the relegation play-offs against 2. Bundesliga teams
- **Ligue 1 2023/24 and 2024/25:** the relegation play-offs against Ligue 2 teams

---

## Project structure

```
├── main.py               # Runs the pipeline (steps 1–6)
├── src/
│   ├── config.py         # Loads the API key from .env, API endpoints
│   ├── extract.py        # API calls: competition lookup and fixtures
│   ├── transform.py      # Match table and team-level table
│   ├── validate.py       # Data quality checks for both tables
│   └── load.py           # SQL Server table creation and loading
├── data/
│   └── processed/        # CSV output, two files per league and season
├── tableau/
│   ├── football_league.twbx   # Tableau workbook
│   └── screenshots/           # Dashboard images
├── .env.example          # Template for the API key
├── requirements.txt
└── README.md
```

---

## Pipeline steps

| Step | Module | What happens |
|---|---|---|
| 1. Competition lookup | `extract.py` | Gets the competition name for the league ID and season. Stops if the ID is unknown, the season is unavailable, or the competition is a cup. |
| 2. Extraction | `extract.py` | Downloads every fixture for the league and season. Stops on API errors or if no fixtures are returned. |
| 3. Transformation | `transform.py` | Keeps only regular-season matches, flattens the JSON into one row per match (29 columns), keeps ID, score and matchweek columns as whole numbers, sorts by kick-off, numbers the matches, then reshapes into two rows per match. |
| 4. Validation | `validate.py` | Runs 4 checks on each table. Any failure stops the pipeline before anything is saved. |
| 5. Export | `main.py` | Saves both tables as CSV files in `data/processed`. |
| 6. Load | `load.py` | Creates the SQL Server table if needed, then upserts the rows through a temporary staging table: new matches are inserted, changed matches are updated, unchanged matches are left alone. |

---

## Data model

### Output files

Each run saves two CSV files, named with the league ID, league name and season. For example:

| File | Rows | Grain |
|---|---|---|
| `39_premier_league_2023_2024.csv` | 380 | One row per match |
| `39_premier_league_2023_2024_team_results.csv` | 760 | One row per team per match |
| `78_bundesliga_2023_2024.csv` | 306 | One row per match |
| `78_bundesliga_2023_2024_team_results.csv` | 612 | One row per team per match |

### Database table: `dbo.team_match_results`

Only the team-level table is loaded into SQL Server. It holds every league and season in one place.

- **Primary key:** `Fixture ID` + `Team Site`, so each match has exactly one home row and one away row.
- **Grain:** one row per team per match.

| Column | Description |
|---|---|
| `Fixture ID` | The API's unique match ID, unique across all leagues and seasons |
| `Match ID` | Match number within its league and season (1–380, or 1–306 with 18 teams), in kick-off order |
| `Team` | The team in this row |
| `Team Site` | `Teams Home Name` or `Teams Away Name` |
| `Goals Home`, `Goals Away` | Full-time score |
| `score_halftime_home`, `score_halftime_away` | Half-time score |
| `Match Result` | `Home Winner`, `Away Winner` or `Draw` |
| `Date`, `Time`, `Matchweek` | When the match was played (time in UTC) |
| `League_ID`, `League_Name`, `Season` | Competition and season, used as dashboard filters |
| `league_logo`, `teams_home_logo`, `teams_away_logo` | Image URLs for the dashboard |
| `Referee`, `City`, `Location Name` | Match details |

The remaining columns (`URL`, `API_URL`, `x-apisports-key`, `Output_Path` and others) are kept for reference. `x-apisports-key` is always empty: no API key is ever stored.

> Use `Fixture ID` to count matches. `Match ID` restarts at 1 for every league and season.

### Re-runs and updates

Loading is an upsert based on `Fixture ID` + `Team Site`:

1. The rows are written to a temporary staging table (`#staging`).
2. A single SQL `MERGE` compares them with `dbo.team_match_results`:
   - **new match:** inserted
   - **existing match with any changed value:** updated (for example a score added after the match was played, or a postponed match's new date)
   - **existing match with no changes:** left as it is
3. There is no delete step, so rows are never removed.

Everything runs in one transaction, so a failed load leaves the table unchanged. Each run logs the result, for example:

```
Inserted: 0 | Updated: 12 | Unchanged: 748
```

This makes it safe to re-run a season that is still in progress to pick up new results.

---

## Data validation

**Match table**

| Check | Rule |
|---|---|
| Row count | At least one match |
| Column count | Exactly 29 columns |
| Duplicates | No repeated `Fixture ID` |
| Missing values | No gaps in required columns (IDs, date, teams, season, league). Scores and referee may be empty for matches not yet played. |

**Team table**

| Check | Rule |
|---|---|
| Row count | Exactly two rows per match |
| Home/away | Every match has one home row and one away row |
| Team name | Every row has a team |
| Same team | No team appears twice in the same match |

---

## Setup

### Prerequisites

- Python 3.12
- SQL Server (local or network) and [ODBC Driver 17 for SQL Server](https://learn.microsoft.com/sql/connect/odbc/download-odbc-driver-for-sql-server)
- An [API-Football](https://www.api-football.com/) key. The free plan covers seasons 2022 to 2024.

### Installation

```powershell
# Create and activate a virtual environment
python -m venv .venv
.venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt
```

### Configuration

1. Copy `.env.example` to `.env` and add your API key:
   ```
   API_KEY=your_api_key_here
   ```
   `.env` is listed in `.gitignore` and is never committed.

2. Set the database connection at the top of `src/load.py`:
   ```python
   DB_SERVER = "localhost"
   DB_NAME = "soccer project"
   DB_DRIVER = "ODBC Driver 17 for SQL Server"
   ```
   The connection uses Windows authentication. The database must exist; the table is created automatically on the first run.

3. Optional: test the database connection and create the table:
   ```powershell
   python src\load.py
   ```

---

## Usage

```powershell
python main.py --league <league_id> --season <start_year>
```

Examples:

```powershell
python main.py --league 39 --season 2023     # Premier League 2023/24
python main.py --league 140 --season 2024    # La Liga 2024/25
python main.py --league 135 --season 2022    # Serie A 2022/23
python main.py --league 78 --season 2024     # Bundesliga 2024/25
python main.py --league 61 --season 2023     # Ligue 1 2023/24
```

The league IDs are listed in [Data included](#data-included). Any other league works too, as long as the API lists it as a league and not a cup.

A successful first run of a league and season ends with:

```
Database load completed. Inserted: 760 | Updated: 0 | Unchanged: 0
ETL PROCESS COMPLETED SUCCESSFULLY
```

For an 18-team league, the first run inserts 612 rows. `Fixtures retrieved` in the log is the API's total, including any play-off matches; `Match table: Rows` is the number kept after they are removed.

---

## Tableau dashboard

**[View the interactive dashboard on Tableau Public](https://public.tableau.com/app/profile/augusto.terra5581/viz/FootballLeagueOverview/LeagueAnalysis)**

The workbook is in `tableau/football_league.twbx`. It is built on `dbo.team_match_results` in SQL Server and packaged with an extract of all leagues and seasons, so it opens in Tableau Desktop without the database. After loading new data with the pipeline, refresh the extract (**Data → Extract → Refresh**) to bring in the new leagues and seasons.

### Layout

| Section | Content |
|---|---|
| Header | League logo, league and season title, and the league and season filters |
| KPIs | Matches, Teams, Total Goals, Goals per Match, Clean Sheets, Highest Goals per Match, Home Comeback Wins and Losses |
| Explore the Season | Goals by match week. Selecting a week filters the rest of the dashboard |
| League Performance | League table, match outcomes (home wins, away wins, draws) and the top 10 scorelines. Selecting a team filters the other views |
| Match Analysis | Final result by half-time position, and the distribution of goals per match |

### How it uses the data

Because the data already has two rows per match, no pivot is needed in Tableau. The calculated fields (Goals For, Goals Against, Team Points, Wins, Clean Sheets, streaks and the KPIs) work on `Team Site` and `Team` directly.

- **Filters:** `League_Name` and `Season` make the whole dashboard dynamic across leagues and seasons.
- **Logos:** `league_logo` is set to **Image Role → URL**, so the league logo changes with the league filter.
- **Match counts:** use `COUNTD([Fixture ID])`, which stays correct when several leagues or seasons are selected.

---

## Limitations

- **Leagues only.** Cup competitions are rejected by design.
- **Regular season only.** Play-offs and tie-breakers are not loaded, so promotion and relegation decided after the season is not shown.
- **Kick-off times are in UTC**, not local time.
- **Free API plan:** only seasons 2022 to 2024 are available, with a daily request limit.
- **Local database:** with SQL Server on `localhost`, Tableau Server and Tableau Public cannot query it live. The dashboard is published with an extract, which is refreshed and republished after each load.
