import logging

# import pandas as pd
from sqlalchemy import create_engine, text
from urllib.parse import quote_plus

logger = logging.getLogger(__name__)

# SQL Server configuration
DB_SERVER = "localhost"
DB_NAME = "soccer project"
DB_DRIVER = "ODBC Driver 17 for SQL Server"

# Target table
TABLE_SCHEMA = "dbo"
TABLE_NAME = "team_match_results"


# Database connection
connection_string = (
    f"DRIVER={{{DB_DRIVER}}};"
    f"SERVER={DB_SERVER};"
    f"DATABASE={DB_NAME};"
    "Trusted_Connection=yes;"
)

connection_url = quote_plus(connection_string)

engine = create_engine(
    f"mssql+pyodbc:///?odbc_connect={connection_url}",
    fast_executemany=True
)

# SQL to create the table (only if it does not exist yet).
# Same columns as the match CSV, except the two team-name columns,
# which become "Team" and "Team Site". "League_Name" is added for filtering.
# The primary key is Fixture ID + Team Site: one home row and one away row per match.

CREATE_TABLE_SQL = f"""
IF OBJECT_ID('{TABLE_SCHEMA}.{TABLE_NAME}', 'U') IS NULL
BEGIN
    CREATE TABLE {TABLE_SCHEMA}.{TABLE_NAME} (
        [Match ID]            INT            NULL,
        [Date]                DATE           NULL,
        [Fixture ID]          INT            NOT NULL,
        [Referee]             NVARCHAR(100)  NULL,
        [City]                NVARCHAR(100)  NULL,
        [City ID]             INT            NULL,
        [Location Name]       NVARCHAR(200)  NULL,
        [Goals Away]          INT            NULL,
        [Goals Home]          INT            NULL,
        [league_flag]         NVARCHAR(500)  NULL,
        [league_logo]         NVARCHAR(500)  NULL,
        [league_season]       INT            NULL,
        [score_halftime_away] INT            NULL,
        [score_halftime_home] INT            NULL,
        [teams_away_id]       INT            NULL,
        [teams_away_logo]     NVARCHAR(500)  NULL,
        [teams_home_id]       INT            NULL,
        [teams_home_logo]     NVARCHAR(500)  NULL,
        [Team]                NVARCHAR(100)  NOT NULL,
        [Time]                TIME(0)        NULL,
        [Match Result]        NVARCHAR(20)   NULL,
        [Matchweek]           INT            NULL,
        [URL]                 NVARCHAR(500)  NULL,
        [x-apisports-key]     NVARCHAR(100)  NULL,
        [Season]              INT            NULL,
        [League_ID]           INT            NULL,
        [API_URL]             NVARCHAR(500)  NULL,
        [Output_Path]         NVARCHAR(500)  NULL,
        [Team Site]           NVARCHAR(20)   NOT NULL,
        [League_Name]         NVARCHAR(100)  NULL,
        PRIMARY KEY ([Fixture ID], [Team Site])
    );
END
"""

# Test database connection
def test_connection():

    try:
        with engine.connect() as connection:
            result = connection.execute(text("SELECT DB_NAME()"))

            logger.info("Successfully connected to SQL Server!")
            logger.info("Database: %s", result.scalar())

    except Exception:
        logger.exception("Database connection failed")
        raise


def create_table():
    """
    Create the team match results table if it does not exist yet.
    Existing tables and data are never changed.
    """

    # engine.begin() opens a transaction and commits it automatically
    with engine.begin() as connection:
        connection.execute(text(CREATE_TABLE_SQL))

    logger.info("Table %s.%s is ready.", TABLE_SCHEMA, TABLE_NAME)

# Columns that identify a row: one home row and one away row per match
KEY_COLUMNS = ["Fixture ID", "Team Site"]

def load_team_match_results(teams):
    """
    Upsert team-level rows (two per match) into the database:
    - matches not in the table yet are inserted
    - matches already in the table are updated if anything changed
      (e.g. a result added after the match was played, or a new date)
    - matches with no changes are left as they are
    Nothing is ever deleted.
    Returns a dictionary with the number of inserted, updated and unchanged rows.
    """

    # Make sure the table exists before loading
    create_table()

    columns = list(teams.columns)

    # Convert to plain Python values; empty cells become NULL in SQL Server
    rows = teams.astype(object).where(teams.notna(), None)
    params = [
        {f"p{i}": value for i, value in enumerate(row)}
        for row in rows.itertuples(index=False)
    ]

    # Column lists used to build the SQL statements
    column_list = ", ".join(f"[{c}]" for c in columns)
    value_list = ", ".join(f":p{i}" for i in range(len(columns)))
    source_list = ", ".join(f"s.[{c}]" for c in columns)
    target_list = ", ".join(f"t.[{c}]" for c in columns)
    update_list = ", ".join(
        f"t.[{c}] = s.[{c}]" for c in columns if c not in KEY_COLUMNS
    )

    # MERGE compares the new rows (s) with the table (t) on Fixture ID + Team Site:
    # - match found and any value different -> UPDATE
    # - match not found                     -> INSERT
    # There is no DELETE branch, so existing rows are never removed.
    merge_sql = f"""
    MERGE {TABLE_SCHEMA}.{TABLE_NAME} WITH (HOLDLOCK) AS t
    USING #staging AS s
        ON t.[Fixture ID] = s.[Fixture ID]
       AND t.[Team Site] = s.[Team Site]
    WHEN MATCHED AND EXISTS (SELECT {source_list} EXCEPT SELECT {target_list}) THEN
        UPDATE SET {update_list}
    WHEN NOT MATCHED BY TARGET THEN
        INSERT ({column_list}) VALUES ({source_list})
    OUTPUT $action;
    """

    # One transaction: if anything fails, nothing is changed
    with engine.begin() as connection:

        # 1. Temporary staging table with the same columns as the real table
        connection.execute(text("DROP TABLE IF EXISTS #staging"))
        connection.execute(text(
            f"SELECT TOP 0 {column_list} INTO #staging FROM {TABLE_SCHEMA}.{TABLE_NAME}"
        ))

        # 2. Load the new rows into the staging table
        connection.execute(
            text(f"INSERT INTO #staging ({column_list}) VALUES ({value_list})"),
            params
        )

        # 3. Merge staging into the real table and collect what happened to each row
        actions = [row[0] for row in connection.execute(text(merge_sql))]

        # 4. Remove the staging table
        connection.execute(text("DROP TABLE IF EXISTS #staging"))

    inserted = actions.count("INSERT")
    updated = actions.count("UPDATE")
    unchanged = len(teams) - inserted - updated

    logger.info("Team rows received: %s", len(teams))
    logger.info("Inserted: %s | Updated: %s | Unchanged: %s", inserted, updated, unchanged)

    return {"inserted": inserted, "updated": updated, "unchanged": unchanged}


if __name__ == "__main__":
    # Show log messages in the terminal when running this file on its own
    logging.basicConfig(level=logging.INFO, format="%(levelname)s - %(message)s")

    test_connection()
    create_table()
