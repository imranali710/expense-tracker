import typer
import sys
import csv
from datetime import datetime, date
from typing import Optional
import pandas as pd
import os


from expense_tracker.models import initialize_db, Expense, db
from expense_tracker.parser import parse_expenses, read_from_csv
# from commands.expense_display import (
#     display_expenses,
#     get_expenses_by_date_range,
#     get_month_expenses,
#     parse_month_name
# ) 
from expense_tracker.common import add_expenses, read_expenses, determine_date_range, save_expense_backup, clean_old_backups

app = typer.Typer(help="This is CLI tool to tracker expenses easily from terminal. ")
# view_app = typer.Typer(invoke_without_command=True)
# app.add_typer(view_app, name="view")

backup_folder = r"D:\cloud_backup\expense_backup\personal_expense_csv"

def connect_db():
    if db.is_closed():
        db.connect()

def close_db():
    if not db.is_closed():
        db.close()

def get_all_expenses():
    try:
        connect_db()
        all_expenses = Expense.select().order_by(Expense.date)
        all_expenses = pd.DataFrame([e.__data__ for e in all_expenses])
        # print("All expenses from database:")
        # print(all_expenses)
        return all_expenses
    except Exception as e:
        typer.echo(f"Error: {str(e)}", err=True)
    finally:
        close_db()

@app.callback(invoke_without_command=True)
def main(ctx: typer.Context):
    """Initialize the database before any command."""
    initialize_db()

@app.command()
def insert(
    # NEW: Add typer.Context as the first argument
    ctx: typer.Context, 
    file_path: Optional[str] = typer.Argument(None, help="Path to the expense data file (optional)")
):

    
    """
    Insert expenses from a file or from pasted terminal input.
    
    If FILE_PATH is provided, it reads from that file.
    If no FILE_PATH is provided, you can paste expenses directly
    into the terminal (end with Ctrl+D on Linux/macOS or Ctrl+Z+Enter on Windows).
    """
    
    saved_successfully = False
    try:
        connect_db()
        
        if file_path:
            # Read and parse the file
            with open(file_path, 'r') as f:
                content = f.read()
        else:
            # Get input from terminal
            typer.echo("Paste your expenses:")
            content = sys.stdin.read()
        
        expenses = parse_expenses(content)

        # Show parsed expenses and ask for confirmation and add Serial Number before expenses
        typer.echo("\nConverted expenses:")
        temp_expenses = pd.DataFrame(expenses)
        totals_by_payment = temp_expenses.groupby('payment_mode')['amount'].sum()
        total = temp_expenses['amount'].sum()
        online_total = totals_by_payment.get('online', 0)
        cash_total = totals_by_payment.get('cash', 0)
        typer.echo(temp_expenses.to_string(index=True))

        
        typer.echo(f"Total amount: {total}")
        typer.echo(f"Online amount: {online_total}")
        typer.echo(f"Cash amount: {cash_total}")
        
        if not typer.confirm("\nDo you want to save these expenses?"):
            typer.echo("Operation cancelled.")
            return

        # Save to database
        status = add_expenses(expenses)
        if status:
            saved_successfully = True
            

    except KeyboardInterrupt:
        # Catch the Ctrl+C
        typer.echo("\nOperation cancelled by user.", err=True)
        # The 'finally' block will still run, ensuring DB is closed.

    except Exception as e:
        typer.echo(f"Error: {str(e)}", err=True)
    finally:
        close_db()


    if saved_successfully:
        try:
            all_expenses = get_all_expenses()
            if all_expenses is not None:
                # Save backup as CSV
                save_expense_backup(all_expenses, backup_folder)
                clean_old_backups(backup_folder)
        except Exception as e:
            typer.echo(f"Error during backup: {str(e)}", err=True)
        ctx.invoke(view, view_type="current_month")

# Command for insert expenses from csv file ensuring to import previous expenses

@app.command()
def insert_csv(file_path: Optional[str] = typer.Argument(None, help="Path to the CSV file containing expenses")):

    """
    Insert expenses directly from a pre-formatted CSV file.
    
    This command is for importing data that is already in the correct
    CSV format (e.g., from a backup or another system).
    """
    saved_successfully = False

    if not file_path:
        file_path = typer.prompt("Please provide the path to the CSV file containing expenses.")

    try:
        connect_db()
        # Verify file exists
        if not os.path.exists(file_path):
            typer.echo(f"Error: File '{file_path}' does not exist.", err=True)
            return

        expenses = read_from_csv(file_path)
        # typer.echo(expenses)
        if not expenses:
            typer.echo("No expenses found in the CSV file.", err=True)
            return
        status = add_expenses(expenses)
        if status:
            saved_successfully = True
        

        # Optionally read from database after inserting and show in terminal



    except KeyboardInterrupt:
        # Catch the Ctrl+C
        typer.echo("\nOperation cancelled by user.", err=True)
        # The 'finally' block will still run, ensuring DB is closed.
    except Exception as e:
        typer.echo(f"Error: {str(e)}", err=True)
    finally:
        close_db()

    if saved_successfully:
        try:
            all_expenses = get_all_expenses()
            if all_expenses is not None:
                # Save backup as CSV
                save_expense_backup(all_expenses, backup_folder)
                clean_old_backups(backup_folder)
        except Exception as e:
            typer.echo(f"Error during backup: {str(e)}", err=True)
        



@app.command()
def view(view_type: Optional[str] = typer.Argument("current_month", help="View type: 'current_month', all', 'current_year', 'Month abbrebiation or name', date range in YYYYMMDD-YYYYMMDD format")):

    """
    View expenses from the database with a summary.
    
    You can specify what period to view:
    - 'current_month' (default)
    - 'all'
    - 'current_year'
    - A month name like 'january' or 'jan'
    - A custom date range like '20230101-20230131'
    """
    try:
        connect_db()
        view_type = view_type.strip().lower()
        if view_type == "all":
            expenses = Expense.select().order_by(Expense.date)
        else:
            try:
                start_date, end_date = determine_date_range(view_type)
            except ValueError as e:
                typer.echo(f"Error: {str(e)}", err=True)
                return

            typer.echo(f"\nReading expenses from {start_date} to {end_date}")
            
            expenses = read_expenses(start_date, end_date)
            # print("Expenses is being successfully read from database")
            print("This is being printed")

        if not expenses:
            typer.echo("No expenses found for the specified criteria.")
            return
        
        # For debugging
        # -------------------------------------------------#
        # typer.echo(type(expenses))
        # print(expenses)
        # for expense in expenses:
        #     print(expense)
        # -------------------------------------------------#
        # total = 0
        # online_total = 0
        # cash_total = 0

        typer.echo("\nExpenses:")
        expenses = pd.DataFrame([e.__data__ for e in expenses])
        expenses = expenses.drop(columns=['created_at'])
        totals_by_payment = expenses.groupby('payment_mode')['amount'].sum()
        total = expenses['amount'].sum()
        online_total = totals_by_payment.get('online', 0)
        cash_total = totals_by_payment.get('cash', 0)

        

        typer.echo(expenses.to_string(index=False))
        # for expense in expenses:
        #     typer.echo(f"{expense.date} - {expense.amount:>8.2f} - {expense.description:<30} - {expense.payment_mode}")
        #     total += expense.amount
        #     if expense.payment_mode == 'online':
        #         online_total += expense.amount
        #     else:
        #         cash_total += expense.amount

        typer.echo(f"\nSummary:")
        typer.echo(f"Total expenses: {total}")
        typer.echo(f"Online expenses: {online_total}")
        typer.echo(f"Cash expenses: {cash_total}")

    except Exception as e:
        typer.echo(f"Error: {str(e)}", err=True)
    finally:
        close_db()





@app.command()
def export(export_type: Optional[str] = typer.Argument("all", help="Export type: 'current_month', all', 'current_year', 'Month abbrebiation or name', date range in YYYYMMDD-YYYYMMDD format"), output_file: str = typer.Option(r"D:\Prog\Common_Documents\exports", help="Output CSV file path")):

    """
    Export expenses to a new CSV file.
    
    The export period can be specified just like in the 'view' command.
    The CSV file will be saved in the specified --output-dir with a
    timestamped name (e.g., 'expenses_export_20231025_183000.csv').
    """
    try:
        connect_db()
        export_type = export_type.strip().lower()
        if export_type == "all":
            expenses = Expense.select()#.order_by(Expense.date)
        else:
            try:
                start_date, end_date = determine_date_range(export_type)
            except ValueError as e:
                typer.echo(f"Error: {str(e)}", err=True)
                return

            typer.echo(f"\nExporting expenses from {start_date} to {end_date}")
            
            expenses = read_expenses(start_date, end_date)

        if not expenses:
            typer.echo("No expenses found for the specified criteria.")
            return

        # Export to CSV
        expenses = pd.DataFrame([e.__data__ for e in expenses])
        if os.path.isdir(output_file):
            file_path = os.path.join(output_file, f"expenses_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv")
            expenses.to_csv(file_path, index=False)
            typer.echo(f"Exported expenses to {file_path}")
        else:
            typer.echo(f"Error: Output path '{output_file}' is not a valid directory.", err=True)

    except Exception as e:
        typer.echo(f"Error: {str(e)}", err=True)
    finally:
        close_db()




if __name__ == "__main__":
    initialize_db()
    app()