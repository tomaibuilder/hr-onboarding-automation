# HR Onboarding Automation - Precision Manufacturing

**Document generation and onboarding tracker for the HR department**

Rachel Kim's HR team was spending 3 hours per new hire doing the same thing: copying names into Word templates, sending identical emails, tracking progress in a spreadsheet. At 8-10 hires per month, that's 24-30 hours of pure admin work.

This automation cuts that to 20 minutes per hire.

## What It Does

1. **New hire data entry** - Add employee details via command line or directly in Airtable
2. **Document generation** - Auto-generates 5 personalized documents per hire:
   - Offer letter
   - IT setup request email
   - Facilities request email
   - Manager onboarding prep checklist
   - Welcome email with first-day agenda
3. **Status tracking** - Airtable-based dashboard showing all active onboardings
4. **Smart defaults** - Auto-generates email addresses, selects laptop type by department

## Usage

```bash
# Process all pending new hires (generates documents + updates Airtable)
python onboarding_automation.py

# Add a new hire interactively
python onboarding_automation.py --add

# View the onboarding dashboard
python onboarding_automation.py --status

# Generate docs for a specific Airtable record
python onboarding_automation.py --generate recXXXXXXXXXX
```

## Setup

```bash
git clone https://github.com/tomaibuilder/hr-onboarding-automation.git
cd hr-onboarding-automation
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # Add your Airtable credentials
```

Create an "Onboarding" table in Airtable with fields: Employee Name, Position, Department, Manager, Start Date, Salary, Email, Status, and checkbox fields for each onboarding step.

## How It Works

- Templates live in `templates/` with `{variable}` placeholders
- The script reads "Offer Pending" records from Airtable
- For each hire, it fills all templates with their data
- Generated documents are saved to `output/{employee-name}/`
- Airtable record is updated: Status -> "Offer Sent", all checkboxes marked
- Running again skips already-processed hires (no duplicates)

## Project Structure

```
hr-onboarding/
├── onboarding_automation.py    # Main script (all 3 modes)
├── templates/                  # Document templates
│   ├── offer_letter.txt
│   ├── it_request.txt
│   ├── facilities_request.txt
│   ├── manager_prep.txt
│   └── welcome_email.txt
├── output/                     # Generated documents (gitignored)
├── requirements.txt
└── .env.example
```

---

_Built as part of the [Claude Code for AI Operators](https://github.com/tomaibuilder/Claude-Code-AI-Operator-Course) course_
