from datetime import datetime
from typing import List, Dict, Any
import csv
import typer

def parse_expenses(text: str) -> List[Dict[str, Any]]:
    expenses = []
    current_date = None
    
    for line in text.strip().split('\n'):
        line = line.strip()
        if not line:
            continue
            
        # Try to parse as date
        try:
            current_date = datetime.strptime(line, '%Y-%m-%d').date()
            continue
        except ValueError:
            pass
            
        if current_date and ',' in line:
            # Parse expense line
            parts = [p.strip() for p in line.split(',')]
            
            if len(parts) >= 2:
                amount = float(parts[0])
                description = parts[1]
                payment_mode = 'cash' if len(parts) > 2 and parts[-1].lower() == 'c' else 'online'
                
                expense = {
                    'date': current_date,
                    'amount': amount,
                    'description': description,
                    'payment_mode': payment_mode,
                    'category': None  # Category is empty by default
                }
                expenses.append(expense)
                
    return expenses
# Extract expenses from csv in list of dicts format
def read_from_csv(file_path: str) -> List[Dict[str, Any]]:
    """Read expenses from a CSV file and return as a list of dictionaries."""
    
    expenses = []
    try:
        with open(file_path, mode='r', newline='', encoding='utf-8') as csvfile:
            reader = csv.DictReader(csvfile)
            # Convert headers to lowercase
            reader.fieldnames = [field.lower() for field in reader.fieldnames]
            for row in reader:
                expenses.append(row)

    except FileNotFoundError:
        typer.echo(f"Error: File '{file_path}' not found.", err=True)
    except Exception as e:
        typer.echo(f"Error reading CSV file: {str(e)}", err=True)

    return expenses