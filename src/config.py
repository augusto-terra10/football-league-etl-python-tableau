
import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from the project's .env file
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

# Retrieve the API key from environment variables
API_KEY = os.getenv("API_KEY")

# Define the API endpoint for football fixtures
BASE_URL = "https://v3.football.api-sports.io/fixtures"
LEAGUES_URL = "https://v3.football.api-sports.io/leagues"


# Validate that the API key has been loaded
if not API_KEY:
    raise ValueError(
        "API key not found. Please check your .env file."
    )

API_KEY = API_KEY.strip()
