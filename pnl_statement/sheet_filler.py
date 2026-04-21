import os
import json
from typing import Dict, List
from dotenv import load_dotenv
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
from openai import OpenAI
import re

# Load environment variables
load_dotenv()

class SheetFiller:
    def __init__(self):
        self.SCOPES = ['https://www.googleapis.com/auth/spreadsheets']
        
        # Initialize OpenAI client
        api_key = os.getenv('OPENAI_API_KEY')
        if not api_key:
            raise ValueError("Missing OPENAI_API_KEY in .env")
        self.openai_client = OpenAI(api_key=api_key)
        
        # Initialize Google Sheets client
        self.authenticate_google_services()
    
    def authenticate_google_services(self):
        """Authenticate with Google Sheets API."""
        credentials_json = os.getenv('GOOGLE_SHEETS_CREDENTIALS')
        if not credentials_json:
            raise ValueError("Missing GOOGLE_SHEETS_CREDENTIALS in .env")
        
        try:
            credentials_dict = json.loads(credentials_json.strip())
            creds = Credentials.from_service_account_info(
                credentials_dict,
                scopes=self.SCOPES
            )
            self.sheet_service = build('sheets', 'v4', credentials=creds)
        except Exception as e:
            raise Exception(f"Failed to authenticate Google services: {e}")

    def extract_and_map_data(self, sheet_structure: Dict, user_text: str) -> Dict:
        """Extract data from user text and map it to cells using GPT."""
        try:
            prompt = f"""Given the sheet structure and text input, identify which values should go in which cells.
Return the JSON object with cell addresses and their corresponding values.

Sheet Structure (shows which fields are in which cells):
{json.dumps(sheet_structure, indent=2)}

Text Input:
{user_text}

Return this exact format, no markdown, no code blocks:
{{
    "cell_mappings": {{
        "B8": 1000000000,
        "C11": 500000000
    }}
}}

Note:
Rules:
1. Use the sheet structure to identify correct cells for each value, only consider data cells
2. Convert all text numbers to their numerical values (e.g., "10 crores" = 100000000)
3. Only include cells where you are confident about the mapping
4. Return ONLY the raw JSON object, no markdown formatting, no ```json blocks
5. Make sure to convert any textual amounts (crores, lakhs, millions) to their numerical values

Only return the JSON with no other text or comments not even delimiters"""

            response = self.openai_client.chat.completions.create(
                model="gpt-4o",
                messages=[
                    {"role": "user", "content": prompt}
                ],
                temperature=0,
                max_tokens=2000
            )

            # Get and parse the response
            result = response.choices[0].message.content.strip()
            print(result)
            
            # Clean up the response
            # Remove markdown code blocks if present
            result = re.sub(r'^```\w*\n', '', result)
            result = re.sub(r'\n```$', '', result)
            # Remove any comments
            result = re.sub(r'\s*//.*$', '', result, flags=re.MULTILINE)
            # Remove any trailing commas before closing braces
            result = re.sub(r',(\s*[}\]])', r'\1', result)
            
            try:
                parsed_result = json.loads(result)
                # Validate the structure
                if not isinstance(parsed_result, dict) or 'cell_mappings' not in parsed_result:
                    print("\nInvalid response structure. Raw output:")
                    print(result)
                    raise ValueError("Response missing 'cell_mappings' key")
                return parsed_result
            except json.JSONDecodeError as e:
                print("\nFailed to parse JSON. Raw output:")
                print(result)
                print(f"\nJSON Error: {str(e)}")
                raise Exception("Failed to parse GPT response as JSON")

        except Exception as e:
            raise Exception(f"Failed to extract and map data: {e}")

    def update_sheet_values(self, spreadsheet_id: str, cell_mappings: Dict[str, float]):
        """Update the Google Sheet with the mapped values."""
        try:
            # Prepare batch update data
            data = []
            for cell, value in cell_mappings.items():
                data.append({
                    'range': f"'Profit and Loss (Annual BLANK)'!{cell}",  # Use correct sheet name with single quotes
                    'values': [[value]]  # Single cell value
                })
            
            # Execute batch update
            body = {
                'valueInputOption': 'USER_ENTERED',
                'data': data
            }
            
            result = self.sheet_service.spreadsheets().values().batchUpdate(
                spreadsheetId=spreadsheet_id,
                body=body
            ).execute()
            
            return result

        except Exception as e:
            raise Exception(f"Failed to update sheet values: {e}")

def main():
    try:
        # Initialize the sheet filler
        filler = SheetFiller()
        
        # Load sheet structure from the vision analysis
        with open('sheet_structure.json', 'r') as f:
            sheet_structure = json.load(f)
        
        # Example user text input
        user_text = """

NeuraTech Solutions witnessed steady revenue growth over the five-year span. In 2014, Revenue Stream 1 stood at $2.1 million, while Revenue Stream 2 added another $850,000. By 2015, these figures rose to $2.5 million and $1 million respectively. The upward trend continued through 2016 with $2.9 million and $1.3 million. A surge in enterprise contracts in 2017 pushed Revenue Stream 1 to $3.8 million and Revenue Stream 2 to $1.9 million. In 2018, the company closed the year with its strongest top line yet—$4.2 million from Revenue Stream 1 and $2.1 million from Revenue Stream 2. Returns, refunds, and discounts fluctuated slightly, from $95,000 in 2014 to $110,000 in 2015, dropping to $90,000 in 2016, then climbing to $130,000 in 2017, and finally reaching $120,000 in 2018.

Cost of Goods Sold (COGS) remained under tight control throughout. In 2014, COGS was $1.2 million, increasing modestly to $1.4 million in 2015, $1.6 million in 2016, $1.9 million in 2017, and $2.2 million by 2018. NeuraTech consistently invested in visibility, spending $180,000 on Advertising & Promotion in 2014, which grew to $210,000 in 2015, then $250,000 in 2016, $300,000 in 2017, and $330,000 in 2018. Depreciation & Amortization was relatively consistent—$75,000 in 2014, $78,000 in 2015, $80,000 in 2016, $83,000 in 2017, and $85,000 in 2018. Insurance expenses also followed a linear pattern, growing from $30,000 in 2014 to $40,000 in 2018.

Operational overheads rose proportionately with scale. Maintenance expenses ranged from $25,000 in 2014 to $45,000 in 2018. Office Supplies grew gradually, from $15,000 in 2014 to $28,000 in 2018. Rent costs remained relatively stable—$160,000 in 2014, up to $190,000 by 2018. Salaries, Benefits & Wages were a major component: $800,000 in 2014, $950,000 in 2015, $1.1 million in 2016, $1.25 million in 2017, and $1.4 million in 2018. Telecommunication expenses ranged from $18,000 to $25,000 across the years. Travel costs fluctuated—$22,000 in 2014, peaking at $40,000 in 2016, and leveling at $38,000 in 2018. Utilities rose slightly from $42,000 in 2014 to $56,000 in 2018. Other Expense 1 and Other Expense 2 in 2018 were $60,000 and $48,000 respectively, compared to $40,000 and $30,000 in 2014. Total Expenses summed up to $2.7 million in 2014, $3.2 million in 2015, $3.65 million in 2016, $4.3 million in 2017, and $4.9 million in 2018.

On the financing side, Interest Expense declined from $55,000 in 2014 to $40,000 in 2018 due to lower outstanding liabilities. Income Taxes grew with profitability—$150,000 in 2014, $180,000 in 2015, $210,000 in 2016, $280,000 in 2017, and $310,000 in 2018. Despite growing expenses, NeuraTech maintained healthy margins and invested prudently in both people and infrastructure, enabling it to scale without compromising financial discipline.

        """
        
        # Extract and map data from text
        print("\nProcessing text and mapping to cells...")
        result = filler.extract_and_map_data(sheet_structure, user_text)
        
        # Print the mappings for verification
        print("\nMapped values:")
        for cell, value in result['cell_mappings'].items():
            if isinstance(value, (int, float)):
                print(f"Cell {cell}: {value:,}")
            else:
                print(f"Cell {cell}: {value}")
        
        # Update the sheet
        spreadsheet_id = '1wJxyNya3WPTek2wzfxflMkz8fnovIrC_PM7GNw7LPrA'
        print("\nUpdating sheet values...")
        update_result = filler.update_sheet_values(spreadsheet_id, result['cell_mappings'])
        
        print("\n✅ Sheet updated successfully!")
        print(f"Updated {len(result['cell_mappings'])} cells")
        
        # Print the Google Sheets URL
        sheet_url = f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}"
        print(f"\nSheet URL: {sheet_url}")
        
    except Exception as e:
        print(f"\n❌ Error: {str(e)}")
        raise

if __name__ == "__main__":
    main() 