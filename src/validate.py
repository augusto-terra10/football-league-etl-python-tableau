def validate_fixtures(df):
    """
    Validate the transformed fixture dataset
    """

    print("\nDATA VALIDATION")
    print("-" * 40)

    # Check 1: Expected number of records.
    actual_rows = len(df)

    print(f"Actual rows: {actual_rows}")
    print("Row count check:", "PASS" if actual_rows > 0 else "FAIL")

    # Check 2: Expected number of columns.
    expected_columns = 29
    actual_columns = len(df.columns)

    print(f"\nExpected columns: {expected_columns}")
    print(f"Actual columns: {actual_columns}")
    print("Column count check:", "PASS" if expected_columns == actual_columns else "FAIL")

    # Check 3: Duplicate fixture IDs
    duplicate_fixtures = df["Fixture ID"].duplicated().sum()

    print(f"\nDuplicate fixtures: {duplicate_fixtures}")
    print("Duplicate check:", "PASS" if duplicate_fixtures == 0 else "FAIL")

    # Check 4: Missing values in columns that must always be filled.
    # Other columns (scores, referee, venue) can be legitimately empty,
    # e.g. for matches not yet played, so they are reported but not enforced.
    required_columns = [
        "Match ID",
        "Date",
        "Fixture ID",
        "teams_home_id",
        "teams_home_name",
        "teams_away_id",
        "teams_away_name",
        "Season",
        "League_ID",
    ]

    missing_values = df[required_columns].isnull().sum().sum()
    optional_missing = df.drop(columns=required_columns).isnull().sum().sum()

    print(f"\nMissing values (required columns): {missing_values}")
    print(f"Missing values (optional columns): {optional_missing}")
    print("Missing value check:", "PASS" if missing_values == 0 else "FAIL")

    # Return the validation summary.
    return {
        "row_count": actual_rows > 0,
        "column_count": actual_columns == expected_columns,
        "duplicate_fixtures": duplicate_fixtures == 0,
        "missing_values": missing_values == 0
    }

def validate_team_results(teams, df):
    """
    Validate the team-level dataset (two rows per match).
    """

    print("\nTEAM RESULTS VALIDATION")
    print("-" * 40)

    # Check 1: Row count is exactly two rows per match.
    expected_rows = len(df) * 2
    actual_rows = len(teams)

    print(f"Expected rows: {expected_rows}")
    print(f"Actual rows: {actual_rows}")
    print("Row count check:", "PASS" if actual_rows == expected_rows else "FAIL")

    # Check 2: Every match has one home and away row.
    row_per_match =  teams.groupby("Fixture ID").size()
    sites_per_match = teams.groupby("Fixture ID")["Team Site"].nunique()
    bad_matches = ((row_per_match != 2) | (sites_per_match != 2)).sum()
    
    print(f"\nMatches without exactly one home and one away row: {bad_matches}")
    print("Home/Away check:", "PASS" if bad_matches == 0 else "FAIL")

    # Check 3: Every row has a team name.
    missing_teams = teams["Team"].isna().sum()

    print(f"\nRows without a team: {missing_teams}")
    print("Team name check:", "PASS" if missing_teams == 0 else "FAIL")

    # Check 4: The same team does not appear twice in a match.
    same_team_twice = teams.duplicated(subset=["Fixture ID", "Team"]).sum()

    print(f"\nMatches with the same team twice: {same_team_twice}")
    print("Same team check:", "PASS" if same_team_twice == 0 else "FAIL")

    return {
        "team_row_count": actual_rows == expected_rows,
        "home_away_rows": bad_matches == 0,
        "team_names": missing_teams == 0,
        "same_team_twice": same_team_twice == 0
    }
