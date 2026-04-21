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

Rules:
1. Use the sheet structure to identify correct cells for each value, only consider data cells
2. Convert all text numbers to their numerical values (e.g., "10 crores" = 100000000)
3. Only include cells where you are confident about the mapping
4. Return ONLY the raw JSON object, no markdown formatting, no ```json blocks
5. Make sure to convert any textual amounts (crores, lakhs, millions) to their numerical values"""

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
                    'range': f'Sheet1!{cell}',  # Just the specific cell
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

**Financial Overview (Mar'15 - Mar'19)**

In the fiscal year ending **March 2015**, the company maintained a healthy financial structure with a **Total Share Capital** of ₹200 crore, of which **Equity Share Capital** contributed ₹160 crore. **Reserves** were comfortably placed at ₹1,250 crore, reflecting a steady accumulation over prior years. On the liabilities side, **Deposits** stood at ₹2,800 crore, complemented by **Borrowings** of ₹1,100 crore and **Other Liabilities & Provisions** amounting to ₹900 crore. Asset-wise, the company held **Cash & Balances with RBI** of ₹450 crore and maintained **Balances with Banks and Money at Call** at ₹600 crore. The **Gross Block** of fixed assets was valued at ₹1,700 crore, with **Revaluation Reserves** accounting for ₹150 crore. **Capital Work In Progress** (CWIP) was modest at ₹100 crore. **Other Assets**, including advances and receivables, totaled ₹950 crore, while **Contingent Liabilities** were noted at ₹400 crore. The **Book Value** per share stood at ₹110.

By **March 2016**, the company increased its **Total Share Capital** to ₹220 crore, with **Equity Share Capital** at ₹180 crore. A strong performance led to **Reserves** swelling to ₹1,450 crore. **Deposits** rose to ₹3,100 crore, while **Borrowings** remained stable at ₹1,200 crore. However, **Other Liabilities & Provisions** slightly increased to ₹980 crore. Liquidity was sound, with **Cash & Balances with RBI** at ₹490 crore and **Balance with Banks, Money at Call** rising to ₹650 crore. The **Gross Block** expanded to ₹1,950 crore, supported by **Revaluation Reserves** of ₹170 crore. Investments in infrastructure were visible in a higher **CWIP** of ₹140 crore. **Other Assets** saw an uptick to ₹1,050 crore, and **Contingent Liabilities** grew marginally to ₹420 crore. Consequently, the **Book Value** improved to ₹120.

In **March 2017**, there was a minor increase in **Total Share Capital** to ₹230 crore, of which ₹190 crore was **Equity Share Capital**. The company’s retained earnings propelled **Reserves** further to ₹1,670 crore. **Deposits** increased to ₹3,400 crore, and **Borrowings** to ₹1,350 crore. **Other Liabilities & Provisions** climbed to ₹1,050 crore. A prudent cash management strategy ensured **Cash & Balances with RBI** were maintained at ₹510 crore, with **Bank Balances and Money at Call** at ₹700 crore. The **Gross Block** reached ₹2,150 crore, accompanied by **Revaluation Reserves** of ₹190 crore. **Capital Work In Progress** was ₹180 crore. **Other Assets** touched ₹1,150 crore. **Contingent Liabilities** increased to ₹460 crore, while the **Book Value** advanced to ₹128.

By the end of **March 2018**, the company showcased continued financial growth. The **Total Share Capital** was ₹240 crore and **Equity Share Capital** was ₹200 crore. **Reserves** surged to ₹1,900 crore, driven by a strong bottom line. **Deposits** expanded to ₹3,800 crore and **Borrowings** stood at ₹1,480 crore. A slight rise in **Other Liabilities & Provisions** was observed at ₹1,120 crore. The cash position remained robust with **₹530 crore with RBI** and ₹720 crore in **Bank Balances and Call Money**. **Gross Block** investments stood at ₹2,400 crore, with **Revaluation Reserves** touching ₹200 crore. Ongoing expansion resulted in **CWIP** of ₹210 crore. **Other Assets** reached ₹1,250 crore, while **Contingent Liabilities** were at ₹500 crore. The **Book Value** improved significantly to ₹135.

In **March 2019**, the company recorded its strongest performance of the five-year period. **Total Share Capital** reached ₹250 crore with **Equity Share Capital** at ₹210 crore. **Reserves** climbed to an impressive ₹2,150 crore. **Deposits** stood tall at ₹4,200 crore, while **Borrowings** increased slightly to ₹1,600 crore. **Other Liabilities & Provisions** rose to ₹1,200 crore. **Cash & Balances with RBI** were ₹550 crore and **Bank Balances, Money at Call** totaled ₹740 crore. A significant infrastructure push saw **Gross Block** touch ₹2,700 crore, along with **Revaluation Reserves** of ₹230 crore. **Capital Work In Progress** was at ₹240 crore, reflecting future growth investments. **Other Assets** reached ₹1,350 crore. **Contingent Liabilities** were recorded at ₹530 crore. The **Book Value per share** reached a high of ₹145.

        """
        
        # Extract and map data from text
        print("\nProcessing text and mapping to cells...")
        result = filler.extract_and_map_data(sheet_structure, user_text)
        
        # Print the mappings for verification
        print("\nMapped values:")
        for cell, value in result['cell_mappings'].items():
            print(f"Cell {cell}: {value:,}")
        
        # Update the sheet
        spreadsheet_id = '19Kd_Fw1kgS2Pu8oZryVWPsCpkrMgZQLQpx_zEuGVrZs'
        print("\nUpdating sheet values...")
        update_result = filler.update_sheet_values(spreadsheet_id, result['cell_mappings'])
        
        print("\n✅ Sheet updated successfully!")
        print(f"Updated {len(result['cell_mappings'])} cells")
        
    except Exception as e:
        print(f"\n❌ Error: {str(e)}")
        raise

if __name__ == "__main__":
    main() 