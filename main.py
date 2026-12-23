# Import Path to manage output directories and file paths
import argparse
import logging
from pathlib import Path

# Import API configuration
from src.config import API_KEY

# Import ETL functions
from src.extract import fetch_fixtures, fetch_league_details
from src.transform import transform_fixtures, build_team_results
from src.validate import validate_fixtures, validate_team_results
from src.load import load_team_match_results


# Configure Logging
LOG_PATH = Path("logs/etl.log")
LOG_PATH.parent.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler(LOG_PATH, encoding="utf-8"),
        logging.StreamHandler()
    ],
    force=True
)

logger = logging.getLogger(__name__)


def parse_arguments():
    """
    Parse competition and season parameters from the command line.
    """

    parser = argparse.ArgumentParser(description="Football Fixtures ETL Pipeline")

    parser.add_argument("--league", type=int, required=True, help="Football API league ID")
    parser.add_argument("--season", type=int, required=True, help="Season Starting Year, e.g. 2023")
    
    return parser.parse_args()

def main():

    args = parse_arguments()

    league_id = args.league
    season = args.season
   
    try:
        # Display ETL process information
        logger.info("=" * 50)
        logger.info("FOOTBALL DATA ETL STARTED")
        logger.info("=" * 50)

        # Check API configuration
        if not API_KEY:
            raise ValueError("API key not found. Please check your .env file.")

        logger.info("League ID: %s", league_id)
        logger.info("Season: %s/%s", season, season + 1)

        # STEP 1: Retrieve competition information
        logger.info("STEP 1: COMPETITION LOOKUP")

        league_name = fetch_league_details(league_id, season)

        logger.info("Competition identified: %s", league_name)

        
        # STEP 2: Extract data from the API
        logger.info("STEP 2: DATA EXTRACTION")

        data = fetch_fixtures(league_id, season)

        fixtures_count = len(data.get("response", []))
        logger.info("Fixtures retrieved: %s", fixtures_count)

        if fixtures_count == 0:
            raise ValueError("No fixtures were retrieved from the API.")

        # STEP 3: Transform the extracted data
        logger.info("STEP 3: DATA TRANSFORMATION")

        # 3a. One row per match
        df, output_path = transform_fixtures(data, league_id, league_name, season)

        logger.info("Match table: Rows: %s | Columns: %s", len(df), len(df.columns))

        # 3b. Two rows per match (home team and away team)
        teams, team_output_path = build_team_results(df, league_name, output_path)

        logger.info("Team table: Rows: %s | Columns: %s", len(teams), len(teams.columns))

        # STEP 4: Validate transformed data
        logger.info("STEP 4: DATA VALIDATION")

        match_checks = validate_fixtures(df)
        team_checks = validate_team_results(teams, df)

        if not all(match_checks.values()):
            raise ValueError("Match data validation failed. Export and database load cancelled")
        
        if not all(team_checks.values()):
            raise ValueError("The team data validation failed. Export and database load cancelled.")

        logger.info("Overall validation: PASSED")

        
        # STEP 5: Export validated data
        logger.info("STEP 5: DATA EXPORT")

        output_path = Path(output_path)
        team_output_path = Path(team_output_path)

        # Create the output directory if it does not exist
        output_path.parent.mkdir(parents=True, exist_ok=True)

        df.to_csv(output_path, index=False, encoding="utf-8-sig")
        logger.info("Match CSV exported: %s", output_path)

        teams.to_csv(team_output_path, index=False, encoding="utf-8-sig")
        logger.info("Team CSV exported: %s", team_output_path)

        # STEP 6: Load the team table into SQL Server
        logger.info("STEP 6: DATABASE LOAD")

        load_summary = load_team_match_results(teams)

        logger.info(
            "Database load completed. Inserted: %s | Updated: %s | Unchanged: %s",
            load_summary["inserted"], load_summary["updated"], load_summary["unchanged"]
        )
        
        # Complete ETL process
        logger.info("ETL PROCESS COMPLETED SUCCESSFULLY")

    except Exception:
        # Record the error and its traceback
        logger.exception("ETL PROCESS FAILED")
        raise

if __name__ == "__main__": 
    main()
    