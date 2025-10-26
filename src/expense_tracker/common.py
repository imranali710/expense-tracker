from expense_tracker.models import Expense, db
import re
import os
import typer
# import datetime
import pandas as pd
from datetime import date, timedelta, datetime
from peewee import *
from peewee import PeeweeException

def add_expenses(expenses_data: list[dict])-> bool:

    if not expenses_data:
        typer.echo("No expenses provided to add. Skipping.")
        # logger.info("No expenses provided to add_many_expenses. Skipping.")
        return False  # Technically successful, no operation needed.
    
    # Verify format of each expense record
    if expenses_data:
        required_fields = {'date', 'amount', 'description', 'payment_mode'}
        for record in expenses_data:
            if not required_fields.issubset(record.keys()):
                typer.echo(f"Error: Expense record missing required fields: {record} ", err=True)
                return False
            # Data type validation
            try:
                record['date'] = record['date'] if isinstance(record['date'], str) else str(record['date'])
                record['amount'] = float(record['amount'])
                record['description'] = str(record['description'])
                # payment_mode should be either cash or online
                record['payment_mode'] = str(record['payment_mode'])
                if record['payment_mode'] not in ('cash', 'online'):
                    typer.echo(f"Error: Invalid payment_mode '{record['payment_mode']}' in record {record}", err=True)
                    return False
                if 'category' in record and record['category'] is not None:
                    record['category'] = str(record['category'])
            except (ValueError, TypeError) as e:
                typer.echo(f"Error: Invalid data type in record {record}: {e}", err=True)
                return False

    try:
        # Use db.atomic() to ensure this is an all-or-nothing operation
        with db.atomic():
            # insert_many() performs a bulk insert query
            # .execute() runs the query
            Expense.insert_many(expenses_data).execute()
        typer.echo(f"Successfully inserted {len(expenses_data)} expense records.")
        # logger.info(f"Successfully inserted {len(expenses_data)} expense records.")
        return True
    except IntegrityError as e:
        # This catches DB-level errors, like our "amount > 0" check failing
        # or a non-existent user/category ID.
        typer.echo(f"Error: {str(e)}", err=True)
        # logger.error(
        #     f"Database integrity error during bulk insert: {e}. "
        #     "The entire batch was rolled back.",
        #     exc_info=True
        # )
        return False
    except PeeweeException as e:
        # Catch other potential DB issues (e.g., connection lost)
        typer.echo(f"Database error: {str(e)}", err=True)
        # logger.error(
        #     f"Database error during bulk insert: {e}. "
        #     "The entire batch was rolled back.",
        #     exc_info=True
        # )
        return False
    





def read_expenses(Start_date: date, End_date: date) -> list[Expense]:
    """Read expenses between two dates from the database."""

    try:
        query = Expense.select().where(
            (Expense.date >= Start_date) & (Expense.date <= End_date)
        ).order_by(Expense.date)

        expenses = list(query)
        return expenses

    except PeeweeException as e:
        typer.echo(f"Database error while reading expenses: {str(e)}", err=True)
        return []
    




def determine_date_range(command: str) -> tuple[date, date]:
    """
    Determine start and end dates based on a single string command.

    All logic, including helpers and constants, is contained within this function.

    Args:
        command: A string command like "current_month", "this_week", 
                 "current_year", "2023", "oct", "october", "10-2023", 
                 "oct-2023", or "20230101-20230131".

    Returns:
        A tuple (start_date, end_date).

    Raises:
        ValueError: If the command format is invalid, ambiguous, or
                    represents an invalid date (e.g., start > end).
    """

    # --- 1. Internal Helpers (Contained within the function) ---

    # A comprehensive map for O(1) lookups.
    # Maps month names, abbreviations, and number strings to month integers.
    MONTH_MAP = {
        "jan": 1, "january": 1, "1": 1,
        "feb": 2, "february": 2, "2": 2,
        "mar": 3, "march": 3, "3": 3,
        "apr": 4, "april": 4, "4": 4,
        "may": 5, "may": 5, "5": 5,
        "jun": 6, "june": 6, "6": 6,
        "jul": 7, "july": 7, "7": 7,
        "aug": 8, "august": 8, "8": 8,
        "sep": 9, "september": 9, "9": 9,
        "oct": 10, "october": 10, "10": 10,
        "nov": 11, "november": 11, "11": 11,
        "dec": 12, "december": 12, "12": 12,
    }

    def _get_last_day_of_month(year: int, month: int) -> date:
        """
        Nested helper to calculate the last day of a given month and year.
        This robust method works for all months, including December.
        """
        # Start with the 1st of the month
        first_day = date(year, month, 1)
        # Go to the 28th, add 4 days (guarantees we are in the next month)
        # Replace with day 1 (gets 1st of next month), then subtract 1 day.
        return (first_day.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)

    # --- 2. Initialization ---
    command_lower = command.strip().lower()
    today = date.today()

    # --- 3. Parsing Logic (Ordered from specific to general) ---

    # Case: "current_month"
    if command_lower == "current_month":
        start_date = today.replace(day=1)
        end_date = _get_last_day_of_month(today.year, today.month)
        return start_date, end_date

    # Case: "this_week" (Corrected logic: Assumes week starts Monday)
    if command_lower == "this_week":
        # today.weekday() returns 0 for Monday, 6 for Sunday
        days_since_monday = today.weekday()
        start_date = today - timedelta(days=days_since_monday)
        end_date = start_date + timedelta(days=6)  # Monday + 6 days = Sunday
        return start_date, end_date

    # Case: "current_year"
    if command_lower == "current_year":
        start_date = today.replace(month=1, day=1)
        end_date = today.replace(month=12, day=31)
        return start_date, end_date

    # Case: Specific Date Range (YYYYMMDD-YYYYMMDD)
    # Use re.fullmatch to ensure the *entire* string matches the pattern.
    if re.fullmatch(r"^\d{8}-\d{8}$", command):
        try:
            parts = command.split("-")
            start_date = datetime.strptime(parts[0], "%Y%m%d").date()
            end_date = datetime.strptime(parts[1], "%Y%m%d").date()
            
            if start_date > end_date:
                raise ValueError("Start date cannot be after end date")
            return start_date, end_date
        except ValueError as e:
            # Re-raise with a more informative message
            raise ValueError(f"Invalid date range format '{command}': {e}") from e

    # Case: Month-Year (e.g., oct-2023 or 10-2023)
    # This must be checked *before* the 4-digit year or month-only checks.
    match = re.fullmatch(r"^(\w+)-(\d{4})$", command_lower)
    if match:
        month_str, year_str = match.groups()
        year = int(year_str)
        
        if month_str not in MONTH_MAP:
            raise ValueError(f"Invalid month '{month_str}' in command '{command}'")
        
        month = MONTH_MAP[month_str]
        start_date = date(year, month, 1)
        end_date = _get_last_day_of_month(year, month)
        return start_date, end_date

    # Case: Specific Year (e.g., 2023)
    if re.fullmatch(r"^\d{4}$", command_lower):
        year = int(command_lower)
        start_date = date(year, 1, 1)
        end_date = date(year, 12, 31)
        return start_date, end_date

    # Case: Month-Only (e.g., oct, october, or 10)
    # This is checked last as it's the least specific.
    if command_lower in MONTH_MAP:
        month = MONTH_MAP[command_lower]
        year = today.year  # Assumes the current year
        start_date = date(year, month, 1)
        end_date = _get_last_day_of_month(year, month)
        return start_date, end_date

    # --- 4. No Match ---
    # If no other pattern matched, the command is invalid.
    raise ValueError(f"Unknown or invalid command format: '{command}'")













# Function to save expenses as csv in a folder

def save_expense_backup(df: pd.DataFrame, folder_path: str):
    """
    Saves a Pandas DataFrame to a CSV file in a specific folder with a timestamp.

    The filename will be in the format: personal_expenses_YYYYMMDD.csv
    Note: This will overwrite any existing file from the same day.

    Args:
        df (pd.DataFrame): The Pandas DataFrame to save.
        folder_path (str): The path to the folder where the file will be saved.
    """
    try:
        # --- 1. Create the target folder if it doesn't exist ---
        # The exist_ok=True flag prevents an error if the folder already exists.
        os.makedirs(folder_path, exist_ok=True)

        # --- 2. Get the current timestamp ---
        now = datetime.now()
        
        # --- 3. Format the timestamp string ---
        # Format: 20251026
        timestamp_str = now.strftime("%Y%m%d")

        # --- 4. Construct the filename and full path ---
        filename = f"personal_expenses_{timestamp_str}.csv"
        full_path = os.path.join(folder_path, filename)

        # --- 5. Save the DataFrame to CSV ---
        # index=False prevents pandas from writing the DataFrame index as a column
        df.to_csv(full_path, index=False)
        
        typer.echo(f"Successfully saved backup to: {full_path}")
        # return full_path

    except Exception as e:
        print(f"An error occurred while saving the file: {e}")
        # return None



# Function to Manage backup folder
def clean_old_backups(folder_path: str, keep_latest_count: int = 7):
    """
    Deletes old 'personal_expenses_YYYYMMDD.csv' files from a folder,
    keeping only the specified number of latest files based on the date
    in the filename.

    Args:
        folder_path (str): The path to the folder to clean.
        keep_latest_count (int): The number of latest CSV files to keep.
    """
    print(f"\nCleaning folder: {folder_path}")
    print(f"Keeping the {keep_latest_count} latest 'personal_expenses_...' CSV files...")

    try:
        # --- 1. Define the regex pattern to find matching files ---
        # This pattern looks for "personal_expenses_" followed by 8 digits (YYYYMMDD)
        # and ending in ".csv". It's case-insensitive.
        pattern = re.compile(r"personal_expenses_(\d{8})\.csv", re.IGNORECASE)

        # --- 2. Get all files in the directory ---
        all_files = os.listdir(folder_path)

        # --- 3. Filter for matching files and extract dates ---
        matching_files = []
        for filename in all_files:
            match = pattern.match(filename)
            if match:
                date_str = match.group(1) # Get the 8-digit date string
                try:
                    # Parse the date string into a datetime object
                    file_date = datetime.strptime(date_str, "%Y%m%d")
                    full_path = os.path.join(folder_path, filename)
                    matching_files.append((full_path, file_date))
                except ValueError:
                    # Handle cases like personal_expenses_20259999.csv
                    print(f"Skipping file with invalid date: {filename}")

        # --- 4. Check if cleanup is needed ---
        if len(matching_files) <= keep_latest_count:
            typer.echo(f"Found {len(matching_files)} matching files. No old files to delete.")
            return

        # --- 5. Sort files by the extracted date, newest first ---
        matching_files.sort(key=lambda x: x[1], reverse=True)

        # --- 6. Identify files to delete ---
        files_to_delete = matching_files[keep_latest_count:]

        # --- 7. Delete the old files ---
        for file_path, file_date in files_to_delete:
            try:
                os.remove(file_path)
                typer.echo(f"Deleted old backup: {file_path} (Date: {file_date.strftime('%Y-%m-%d')})")
            except Exception as e:
                typer.echo(f"Error deleting file {file_path}: {e}")
        
        typer.echo(f"Cleanup complete. {len(files_to_delete)} file(s) deleted.")

    except Exception as e:
        typer.echo(f"An error occurred during cleanup: {e}")

