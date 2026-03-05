"""
HR Onboarding Automation - Precision Manufacturing
Generates onboarding documents for new hires and tracks progress in Airtable.

Usage:
    python onboarding_automation.py                    # Process all pending new hires
    python onboarding_automation.py --add              # Add a new hire interactively
    python onboarding_automation.py --status           # Show onboarding dashboard
    python onboarding_automation.py --generate RECORD  # Generate docs for a specific record
"""

import os
import sys
import json
import logging
import argparse
from datetime import datetime, timedelta
from pathlib import Path

import requests
from dotenv import load_dotenv

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

load_dotenv()

AIRTABLE_TOKEN = os.getenv('AIRTABLE_TOKEN')
AIRTABLE_BASE_ID = os.getenv('AIRTABLE_BASE_ID')
TABLE_NAME = 'Onboarding'

SCRIPT_DIR = Path(__file__).parent
TEMPLATE_DIR = SCRIPT_DIR / 'templates'
OUTPUT_DIR = SCRIPT_DIR / 'output'
LOG_DIR = SCRIPT_DIR / 'logs'

LOG_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(LOG_DIR / 'onboarding.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

HEADERS = {
    'Authorization': f'Bearer {AIRTABLE_TOKEN}',
    'Content-Type': 'application/json'
}
BASE_URL = f'https://api.airtable.com/v0/{AIRTABLE_BASE_ID}/{TABLE_NAME}'


# ---------------------------------------------------------------------------
# Airtable Operations
# ---------------------------------------------------------------------------

def get_all_records():
    """Fetch all onboarding records from Airtable."""
    records = []
    params = {}
    while True:
        resp = requests.get(BASE_URL, headers=HEADERS, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        records.extend(data.get('records', []))
        offset = data.get('offset')
        if not offset:
            break
        params['offset'] = offset
    return records


def get_pending_records():
    """Fetch records that need document generation (status = Offer Pending)."""
    params = {
        'filterByFormula': "{Status} = 'Offer Pending'"
    }
    resp = requests.get(BASE_URL, headers=HEADERS, params=params, timeout=10)
    resp.raise_for_status()
    return resp.json().get('records', [])


def create_record(fields):
    """Create a new onboarding record in Airtable."""
    payload = {'fields': fields}
    resp = requests.post(BASE_URL, headers=HEADERS, json=payload, timeout=10)
    resp.raise_for_status()
    return resp.json()


def update_record(record_id, fields):
    """Update an existing onboarding record."""
    url = f'{BASE_URL}/{record_id}'
    payload = {'fields': fields}
    resp = requests.patch(url, headers=HEADERS, json=payload, timeout=10)
    resp.raise_for_status()
    return resp.json()


# ---------------------------------------------------------------------------
# Document Generation
# ---------------------------------------------------------------------------

def load_template(template_name):
    """Load a template file and return its contents."""
    path = TEMPLATE_DIR / template_name
    if not path.exists():
        logger.error(f"Template not found: {path}")
        return None
    return path.read_text()


def format_salary(amount):
    """Format salary as $XX,XXX."""
    if amount is None:
        return '$0'
    return f'${amount:,.0f}'


def format_date(date_str):
    """Format ISO date to readable format."""
    if not date_str:
        return 'TBD'
    try:
        dt = datetime.strptime(date_str, '%Y-%m-%d')
        return dt.strftime('%B %d, %Y')
    except ValueError:
        return date_str


def get_laptop_type(department):
    """Determine laptop type based on department."""
    mac_departments = {'Engineering', 'Marketing', 'HR'}
    return 'MacBook Pro' if department in mac_departments else 'Dell Latitude'


def generate_email_address(name):
    """Generate email from employee name: first.last@precisionmfg.com."""
    parts = name.strip().lower().split()
    if len(parts) >= 2:
        return f'{parts[0]}.{parts[-1]}@precisionmfg.com'
    return f'{parts[0]}@precisionmfg.com'


def build_template_vars(record):
    """Build the variable dictionary for template rendering."""
    fields = record.get('fields', {})
    name = fields.get('Employee Name', 'Unknown')
    start_date = fields.get('Start Date', '')
    department = fields.get('Department', '')

    # Calculate deadline (5 business days from today)
    deadline = datetime.now() + timedelta(days=7)

    return {
        'employee_name': name,
        'position': fields.get('Position', 'TBD'),
        'department': department,
        'manager': fields.get('Manager', 'TBD'),
        'start_date': format_date(start_date),
        'salary': format_salary(fields.get('Salary')),
        'date': datetime.now().strftime('%B %d, %Y'),
        'deadline_date': deadline.strftime('%B %d, %Y'),
        'email_address': fields.get('Email') or generate_email_address(name),
        'laptop_type': get_laptop_type(department),
    }


def generate_documents(record):
    """Generate all onboarding documents for a new hire."""
    fields = record.get('fields', {})
    name = fields.get('Employee Name', 'Unknown')
    record_id = record['id']

    logger.info(f"Generating documents for: {name}")

    # Create output folder for this employee
    safe_name = name.lower().replace(' ', '-')
    employee_dir = OUTPUT_DIR / safe_name
    employee_dir.mkdir(exist_ok=True)

    # Build template variables
    template_vars = build_template_vars(record)

    # Generate each document
    templates = {
        'offer_letter.txt': 'Offer Letter',
        'it_request.txt': 'IT Setup Request',
        'facilities_request.txt': 'Facilities Request',
        'manager_prep.txt': 'Manager Prep Checklist',
        'welcome_email.txt': 'Welcome Email',
    }

    generated = []
    for template_file, doc_name in templates.items():
        template = load_template(template_file)
        if template is None:
            logger.warning(f"  Skipping {doc_name}: template not found")
            continue

        try:
            content = template.format(**template_vars)
            output_file = employee_dir / template_file
            output_file.write_text(content)
            generated.append(doc_name)
            logger.info(f"  Generated: {doc_name} -> {output_file.name}")
        except KeyError as e:
            logger.error(f"  Failed {doc_name}: missing variable {e}")

    # Update Airtable record
    update_fields = {
        'Status': 'Offer Sent',
        'Offer Letter Generated': True,
        'IT Request Sent': True,
        'Facilities Request Sent': True,
        'Manager Notified': True,
        'First Day Agenda Sent': True,
        'Notes': f'Documents generated {datetime.now().strftime("%Y-%m-%d %H:%M")}: {", ".join(generated)}'
    }
    update_record(record_id, update_fields)
    logger.info(f"  Airtable updated: Status -> Offer Sent")

    return employee_dir, generated


# ---------------------------------------------------------------------------
# Interactive New Hire Entry
# ---------------------------------------------------------------------------

def add_new_hire():
    """Interactive prompt to add a new hire to Airtable."""
    print("\n--- Add New Hire ---\n")

    name = input("Employee Name: ").strip()
    if not name:
        print("Name is required.")
        return

    position = input("Position/Job Title: ").strip()
    department = input("Department (Engineering/Sales/Finance/Operations/Marketing/HR/Customer Service): ").strip()
    manager = input("Manager Name: ").strip()
    start_date = input("Start Date (YYYY-MM-DD): ").strip()
    salary = input("Annual Salary (numbers only, e.g. 75000): ").strip()
    email = input(f"Email (or Enter for auto-generated): ").strip()

    if not email:
        email = generate_email_address(name)
        print(f"  Auto-generated email: {email}")

    try:
        salary_num = int(salary) if salary else 0
    except ValueError:
        print(f"Invalid salary '{salary}', setting to 0")
        salary_num = 0

    fields = {
        'Employee Name': name,
        'Position': position,
        'Department': department,
        'Manager': manager,
        'Start Date': start_date,
        'Salary': salary_num,
        'Email': email,
        'Status': 'Offer Pending',
    }

    print(f"\nCreating record for {name}...")
    record = create_record(fields)
    record_id = record.get('id', 'unknown')
    print(f"Created: {name} (Record ID: {record_id})")
    print(f"Status: Offer Pending")
    print(f"\nRun 'python onboarding_automation.py' to generate their documents.")
    return record


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

def show_dashboard():
    """Display onboarding status dashboard."""
    records = get_all_records()

    if not records:
        print("\nNo onboarding records found.")
        return

    print("\n" + "=" * 80)
    print("  HR ONBOARDING DASHBOARD - Precision Manufacturing")
    print("=" * 80)

    # Group by status
    by_status = {}
    for r in records:
        status = r['fields'].get('Status', 'Unknown')
        by_status.setdefault(status, []).append(r)

    status_order = ['Offer Pending', 'Offer Sent', 'Offer Signed', 'IT Setup', 'Onboarding', 'Complete']

    for status in status_order:
        group = by_status.get(status, [])
        if not group:
            continue

        print(f"\n  [{status.upper()}] ({len(group)})")
        print("  " + "-" * 76)

        for r in group:
            f = r['fields']
            name = f.get('Employee Name', '?')
            position = f.get('Position', '?')
            start = f.get('Start Date', '?')
            dept = f.get('Department', '?')
            manager = f.get('Manager', '?')

            # Checklist
            checks = []
            if f.get('Offer Letter Generated'):
                checks.append('Offer')
            if f.get('IT Request Sent'):
                checks.append('IT')
            if f.get('Facilities Request Sent'):
                checks.append('Facilities')
            if f.get('Manager Notified'):
                checks.append('Manager')
            if f.get('First Day Agenda Sent'):
                checks.append('Agenda')

            check_str = ', '.join(checks) if checks else 'None'
            print(f"  {name:<25} {position:<20} {dept:<15} Start: {start}")
            print(f"  {'':25} Manager: {manager:<15} Done: [{check_str}]")
            print()

    # Summary
    total = len(records)
    pending = len(by_status.get('Offer Pending', []))
    active = total - pending - len(by_status.get('Complete', []))
    complete = len(by_status.get('Complete', []))

    print("  " + "=" * 76)
    print(f"  TOTAL: {total} | PENDING: {pending} | ACTIVE: {active} | COMPLETE: {complete}")
    print("  " + "=" * 76 + "\n")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description='HR Onboarding Automation')
    parser.add_argument('--add', action='store_true', help='Add a new hire interactively')
    parser.add_argument('--status', action='store_true', help='Show onboarding dashboard')
    parser.add_argument('--generate', metavar='RECORD_ID', help='Generate docs for a specific record')
    args = parser.parse_args()

    if not AIRTABLE_TOKEN or not AIRTABLE_BASE_ID:
        logger.error("Missing AIRTABLE_TOKEN or AIRTABLE_BASE_ID in .env")
        sys.exit(1)

    if args.add:
        add_new_hire()
        return

    if args.status:
        show_dashboard()
        return

    if args.generate:
        # Fetch specific record
        url = f'{BASE_URL}/{args.generate}'
        resp = requests.get(url, headers=HEADERS, timeout=10)
        resp.raise_for_status()
        record = resp.json()
        employee_dir, generated = generate_documents(record)
        print(f"\nGenerated {len(generated)} documents in: {employee_dir}")
        return

    # Default: process all pending records
    logger.info("Checking for pending onboarding records...")
    pending = get_pending_records()

    if not pending:
        logger.info("No pending records found. All caught up!")
        print("\nNo pending onboarding records. Use --add to add a new hire.")
        return

    logger.info(f"Found {len(pending)} pending record(s)")
    for record in pending:
        name = record['fields'].get('Employee Name', 'Unknown')
        print(f"\nProcessing: {name}")
        employee_dir, generated = generate_documents(record)
        print(f"  Generated {len(generated)} documents in: {employee_dir}")

    print(f"\nDone! Processed {len(pending)} new hire(s).")
    print("Use --status to see the dashboard.")


if __name__ == '__main__':
    main()
