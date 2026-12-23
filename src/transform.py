import pandas as pd

from src.config import BASE_URL

def transform_fixtures(data, league_id, league_name, season):
    """
    Transform the nested Football API response into a structured DataFrame matching the original Alteryx workflow.
    Only regular-season matches are kept (play-offs and tie-breakers are skipped).
    """

    # Generate a dynamic output filename based on the selected competition and season
    output_path = f"data/processed/{league_id}_{league_name.replace(' ', '_').lower()}_{season}_{season + 1}.csv"


    # Extract the fixture records from the API response
    fixtures = data.get("response", [])

    # Store transformed fixture records in a list
    records = []

    # Process each fixture record to extract relevant fields
    for item in fixtures:

        fixture = item.get("fixture", {})
        league = item.get("league", {})
        teams = item.get("teams", {})
        goals = item.get("goals", {})
        score = item.get("score", {})

        # NEW: keep only regular-season matches (e.g. "Regular Season - 38")
        # Play-offs and tie-breakers are skipped so the league table stays accurate
        round_name = league.get("round") or ""
        if not round_name.startswith("Regular Season"):
            continue

        home_team = teams.get("home", {}) # Extract home team information   
        away_team = teams.get("away", {}) # Extract away team information


        half_time_score = score.get("halftime") or {} # Extract halftime score
                
        # Extract match details and scores       
        home_goals = goals.get("home") # Extract home team goals            
        away_goals = goals.get("away") # Extract away team goals

        if home_goals is None or away_goals is None:
            match_result = None  # Set match result to None if either score is missing
        elif home_goals > away_goals:
            match_result = "Home Winner"  # Home team wins
        elif home_goals < away_goals:   
            match_result = "Away Winner"  # Away team wins
        else:
            match_result = "Draw"  # Match ends in a draw

        # Extract date and time information from the fixture record
        fixture_date = pd.to_datetime(fixture.get("date"), utc=True)  # Convert fixture date to UTC datetime


        # Extract Matchweek number (e.g. "Regular Season - 38" -> 38)
        last_part = round_name.split("-")[-1].strip()
        matchweek = int(last_part) if last_part.isdigit() else None


        # Build one record per fixture with all relevant fields
        record = {
            "Date": fixture_date.strftime("%Y-%m-%d")
                if pd.notna(fixture_date) else None,   # Format date as YYYY-MM-DD

            "Fixture ID": fixture.get("id"),  # Unique fixture identifier
            "Referee": fixture.get("referee"),  # Referee name

            "City": fixture.get("venue", {}).get("city"),  # Venue city
            "City ID": fixture.get("venue", {}).get("id"),  # Venue ID
            "Location Name": fixture.get("venue", {}).get("name"),  # Venue name

            "Goals Away": away_goals,
            "Goals Home": home_goals,

            "league_flag": league.get("flag"),
            "league_logo": league.get("logo"),
            "league_season": league.get("season"),

            "score_halftime_away": half_time_score.get("away"),
            "score_halftime_home": half_time_score.get("home"),

            "teams_home_id": home_team.get("id"),
            "teams_home_logo": home_team.get("logo"),
            "teams_home_name": home_team.get("name"),

            "teams_away_id": away_team.get("id"),
            "teams_away_logo": away_team.get("logo"),
            "teams_away_name": away_team.get("name"),

            "Time": fixture_date.strftime("%H:%M:%S")
                if pd.notna(fixture_date) else None,

            "Match Result": match_result,
            "Matchweek": matchweek,

            "URL": (f"{BASE_URL}?league={league_id}&season={season}"),

            "x-apisports-key": "",
            
            "Season": season,
            "League_ID": league_id,

            "API_URL": (f"{BASE_URL}?league={league_id}&season={season}"),

            # Portable output path, independent of the user's computer
            "Output_Path": output_path

        }

        records.append(record)

    # Create the Dataframe
    df = pd.DataFrame(records)

    # NEW: keep whole-number columns as integers, even when some values are empty
    # (without this, pandas turns 1 into 1.0 and SQL Server rejects it for INT columns)
    int_columns = [
        "Fixture ID",
        "City ID",
        "Goals Away",
        "Goals Home",
        "league_season",
        "score_halftime_away",
        "score_halftime_home",
        "teams_away_id",
        "teams_home_id",
        "Matchweek",
        "Season",
        "League_ID"
    ]
    df[int_columns] = df[int_columns].astype("Int64")

    # Sort fixtures by kick-off so Match ID follows the season's order
    # (Fixture ID breaks ties when two matches start at the same time)
    df = df.sort_values(["Date", "Time", "Fixture ID"]).reset_index(drop=True)

    # Generate a Match ID per league and season, starting at 1
    df.insert(0, "Match ID", range(1, len(df) + 1))

    # Preserve the original Alteryx column order
    columns = [
        "Match ID",
        "Date",
        "Fixture ID",
        "Referee",
        "City",
        "City ID",
        "Location Name",
        "Goals Away",
        "Goals Home",
        "league_flag",
        "league_logo",
        "league_season",
        "score_halftime_away",
        "score_halftime_home",
        "teams_away_id",
        "teams_away_logo",
        "teams_away_name",
        "teams_home_id",
        "teams_home_logo",
        "teams_home_name",
        "Time",
        "Match Result",
        "Matchweek",
        "URL",
        "x-apisports-key",
        "Season",
        "League_ID",
        "API_URL",
        "Output_Path"
    ]

    df = df[columns]

    return df, output_path


def build_team_results(df: pd.DataFrame, league_name: str, output_path: str) -> tuple[pd.DataFrame, str]:
    """
    Turn the match-level DataFrame (one row per match) into a team-level
    DataFrame (two rows per match: one for the home team, one for the away team).
    Replaces the pivot that was done in Tableau in the Alteryx project.
    """

    # Output file sits next to the match-level CSV, with a suffix.
    # e.g. data/processed/39_premier_league_2023_2024_team_results.csv
    team_output_path = output_path.replace(".csv", "_team_results.csv")

    # Home team rows: keep every column, home team name becomes "Team"
    home = df.drop(columns=["teams_away_name"]).rename(columns={"teams_home_name": "Team"})
    home["Team Site"] = "Teams Home Name"

    # Away team rows: keep every column, away team name becomes "Team"
    away = df.drop(columns=["teams_home_name"]).rename(columns={"teams_away_name": "Team"})
    away["Team Site"] = "Teams Away Name"

  
    # Stack home and away rows, then order by match (home row first)
    teams = pd.concat([home, away], ignore_index=True)
    teams = teams.sort_values(
        ["Match ID", "Team Site"], ascending=[True, False]).reset_index(drop=True)

    # League name, so the dashboard can filter by league
    teams["League_Name"] = league_name

    return teams, team_output_path


