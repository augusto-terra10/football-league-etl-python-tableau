
import requests

# Import API configuration from the config module
from src.config import API_KEY, BASE_URL, LEAGUES_URL


def fetch_league_details(league_id, season):
    """
    Retrieve competition information using the league ID and season.
    """

    # Define API request headers
    headers: dict[str, str] = {
        "x-apisports-key": API_KEY
    }

    # Define competition parameters
    params = {
        "id": league_id,
        "season": season
    }

    # Send API request
    response = requests.get(
        LEAGUES_URL,
        headers=headers,
        params=params,
        timeout=30
    )

    # Raise an exception if the request fails
    response.raise_for_status()

    # Extract API response
    data = response.json()

    # Check for API-level errors
    errors = data.get("errors")

    if errors:
        raise ValueError(f"Football API error: {errors}")

    # Extract competition information
    leagues = data.get("response", [])

    if not leagues:
        raise ValueError(
            f"No competition found for league ID {league_id} "
            f"and season {season}."
        )

    league_info = leagues[0].get("league", {})
    league_name = league_info.get("name")
    league_type = league_info.get("type")

    if not league_name:
        raise ValueError("Competition name was not returned by the API.")

    # Only league competitions are supported (no cups)
    if league_type != "League":
        raise ValueError(
            f"{league_name} is a {league_type}, not a league. "
            "Only league competitions are supported."
        )

    return league_name


def fetch_fixtures(league_id, season):
    """
    Extract football fixtures using the selected league and season.
    """

    print("Fetching football fixtures...")

    # Define API request headers
    headers: dict[str, str] = {
        "x-apisports-key": API_KEY
    }

    # Define competition parameters
    params = {
        "league": league_id,
        "season": season
    }

    # Send API request
    response = requests.get(
        BASE_URL,
        headers=headers,
        params=params,
        timeout=30
    )

    # Raise an exception if the request fails
    response.raise_for_status()

    # Extract API response
    data = response.json()

    # Check for API-level errors
    errors = data.get("errors")

    if errors:
        raise ValueError(f"Football API error: {errors}")

    # Return validated API response
    return data