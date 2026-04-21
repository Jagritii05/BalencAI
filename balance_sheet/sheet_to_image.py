import os
import json
import base64
from io import BytesIO
from typing import Dict
from dotenv import load_dotenv
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from openai import OpenAI
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from PIL import Image

"""
Setup Instructions:
1. Enable Google Drive API and Google Sheets API on Google Cloud Console
2. Share the sheet with your Service Account email
3. Add the following environment variables:
   - OPENAI_API_KEY
   - GOOGLE_SHEETS_CREDENTIALS (entire JSON string of service account)
"""

# Load .env variables
load_dotenv()

class SheetVisionAnalyzer:
    def __init__(self):
        self.SCOPES = [
            'https://www.googleapis.com/auth/spreadsheets.readonly',
            'https://www.googleapis.com/auth/drive.readonly'
        ]
        
        api_key = os.getenv('OPENAI_API_KEY')
        if not api_key:
            raise ValueError("Missing OPENAI_API_KEY in .env")
        self.openai_client = OpenAI(api_key=api_key)
        
        self.authenticate_google_services()
        
    def authenticate_google_services(self):
        """Authenticate with Google Drive and Sheets API."""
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
            self.drive_service = build('drive', 'v3', credentials=creds)
        except Exception as e:
            raise Exception(f"Failed to authenticate Google services: {e}")

    def check_api_access(self):
        """Check if Drive and Sheets API are accessible."""
        try:
            self.drive_service.about().get(fields="user").execute()
            print("✓ Drive API access confirmed")
            
            dummy_spreadsheet_id = '19Kd_Fw1kgS2Pu8oZryVWPsCpkrMgZQLQpx_zEuGVrZs'
            self.sheet_service.spreadsheets().get(spreadsheetId=dummy_spreadsheet_id).execute()
            print("✓ Sheets API access confirmed")
        except HttpError as e:
            raise Exception(f"API access check failed: {e}")

    def export_sheet_to_html(self, spreadsheet_id: str) -> str:
        """Export the Google Sheet as HTML with preserved formatting."""
        try:
            # Get sheet data including formatting
            result = self.sheet_service.spreadsheets().get(
                spreadsheetId=spreadsheet_id,
                ranges=[],  # Get all sheets
                includeGridData=True
            ).execute()
            
            sheet = result['sheets'][0]  # Get first sheet
            grid_data = sheet['data'][0]
            
            # Get sheet values with formatting
            data = self.sheet_service.spreadsheets().values().get(
                spreadsheetId=spreadsheet_id,
                range='A1:Z1000',
                valueRenderOption='FORMATTED_VALUE'
            ).execute()
            
            values = data.get('values', [])
            if not values:
                raise Exception("No data found in sheet")

            # Generate HTML with preserved formatting
            html = """
            <!DOCTYPE html>
            <html>
            <head>
                <style>
                    body { font-family: Arial, sans-serif; }
                    table { 
                        border-collapse: collapse;
                        width: auto;
                        margin: 20px;
                        table-layout: fixed;
                    }
                    td { 
                        border: 1px solid #ccc;
                        padding: 8px;
                        min-width: 80px;
                        height: 25px;
                        overflow: hidden;
                        text-overflow: ellipsis;
                    }
                    .header {
                        background-color: #f8f9fa;
                        font-weight: bold;
                        text-align: center;
                    }
                </style>
            </head>
            <body>
                <table>
                    <!-- Column headers row (A, B, C...) -->
                    <tr>
                        <td class="header"></td>
            """
            
            # Add column headers
            max_cols = max(len(row) for row in values)
            for i in range(max_cols):
                col_letter = chr(65 + i)
                html += f'<td class="header">{col_letter}</td>'
            html += "</tr>"
            
            # Add data rows with row numbers and preserve merges
            row_data = grid_data.get('rowData', [])
            for row_idx, row_values in enumerate(values, 1):
                html += f'<tr><td class="header">{row_idx}</td>'
                
                # Add cells with their values and formatting
                for col_idx, cell_value in enumerate(row_values):
                    # Get cell data if available
                    cell_data = {}
                    if row_idx - 1 < len(row_data):
                        row_cells = row_data[row_idx - 1].get('values', [])
                        if col_idx < len(row_cells):
                            cell_data = row_cells[col_idx]
                    
                    # Get cell formatting
                    cell_format = cell_data.get('effectiveFormat', {})
                    text_format = cell_data.get('effectiveFormat', {}).get('textFormat', {})
                    
                    # Build style string
                    styles = []
                    
                    # Background color
                    background_color = cell_format.get('backgroundColor', {})
                    if background_color:
                        bg_color = f"rgb({int(background_color.get('red', 1)*255)}, {int(background_color.get('green', 1)*255)}, {int(background_color.get('blue', 1)*255)})"
                        styles.append(f"background-color: {bg_color}")
                    
                    # Text formatting
                    if text_format.get('bold'):
                        styles.append('font-weight: bold')
                    if text_format.get('italic'):
                        styles.append('font-style: italic')
                    if text_format.get('underline'):
                        styles.append('text-decoration: underline')
                    if text_format.get('strikethrough'):
                        styles.append('text-decoration: line-through')
                        
                    # Font family
                    font_family = text_format.get('fontFamily')
                    if font_family:
                        styles.append(f"font-family: {font_family}, Arial, sans-serif")
                        
                    # Font size
                    font_size = text_format.get('fontSize')
                    if font_size:
                        styles.append(f"font-size: {font_size}pt")
                        
                    # Text color
                    foreground_color = text_format.get('foregroundColor', {})
                    if foreground_color:
                        text_color = f"rgb({int(foreground_color.get('red', 0)*255)}, {int(foreground_color.get('green', 0)*255)}, {int(foreground_color.get('blue', 0)*255)})"
                        styles.append(f"color: {text_color}")
                    
                    # Horizontal alignment
                    h_align = cell_format.get('horizontalAlignment', '').lower()
                    if h_align:
                        styles.append(f"text-align: {h_align}")
                    
                    # Vertical alignment
                    v_align = cell_format.get('verticalAlignment', '').lower()
                    if v_align:
                        styles.append(f"vertical-align: {v_align}")
                    
                    # Padding and wrapping
                    padding = cell_format.get('padding', {})
                    if padding:
                        styles.append(f"padding: {padding.get('top', 8)}px {padding.get('right', 8)}px {padding.get('bottom', 8)}px {padding.get('left', 8)}px")
                    
                    # Text wrapping
                    wrap_strategy = cell_format.get('wrapStrategy', '')
                    if wrap_strategy == 'WRAP':
                        styles.append('white-space: normal')
                    else:
                        styles.append('white-space: nowrap')
                    
                    # Combine all styles
                    style_string = '; '.join(styles)
                    
                    # Check for merged cells
                    merge_info = cell_data.get('mergeInfo', {})
                    if merge_info:
                        colspan = merge_info.get('columnSpan', 1)
                        rowspan = merge_info.get('rowSpan', 1)
                        html += f'<td colspan="{colspan}" rowspan="{rowspan}" style="{style_string}">{cell_value}</td>'
                    else:
                        html += f'<td style="{style_string}">{cell_value}</td>'
                
                # Fill remaining cells in row
                for _ in range(max_cols - len(row_values)):
                    html += '<td></td>'
                html += '</tr>'
            
            html += """
                </table>
            </body>
            </html>
            """
            
            return html
        except HttpError as e:
            raise Exception(f"Failed to export sheet as HTML: {e}")

    def convert_html_to_image(self, html_content: str) -> list:
        """Convert HTML content to Base64 encoded images. Returns a list of base64 strings."""
        try:
            # Save HTML to a temporary file
            temp_html = 'temp_sheet.html'
            with open(temp_html, 'w', encoding='utf-8') as f:
                f.write(html_content)

            # Setup Chrome options
            chrome_options = Options()
            chrome_options.add_argument('--headless')
            chrome_options.add_argument('--no-sandbox')
            chrome_options.add_argument('--disable-dev-shm-usage')
            chrome_options.add_argument('--window-size=1920,2160')  # Increased height
            chrome_options.add_argument('--force-device-scale-factor=2')
            chrome_options.add_argument('--hide-scrollbars')

            # Initialize webdriver
            driver = webdriver.Chrome(options=chrome_options)
            
            try:
                # Load HTML file
                driver.get(f'file://{os.path.abspath(temp_html)}')
                driver.implicitly_wait(2)
                
                # Get the table element and its dimensions
                table = driver.find_element('tag name', 'table')
                viewport_height = driver.execute_script('return window.innerHeight')
                total_height = driver.execute_script('return document.body.scrollHeight')
                
                # If table fits in viewport, take single screenshot
                if total_height <= viewport_height:
                    png_data = table.screenshot_as_png
                    return [base64.b64encode(png_data).decode('utf-8')]
                
                # Otherwise, capture table in sections
                images = []
                current_height = 0
                
                while current_height < total_height:
                    # Scroll to position
                    driver.execute_script(f'window.scrollTo(0, {current_height})')
                    driver.implicitly_wait(1)
                    
                    # Take screenshot
                    png_data = driver.get_screenshot_as_png()
                    images.append(base64.b64encode(png_data).decode('utf-8'))
                    
                    # Update scroll position
                    current_height += viewport_height - 100  # Slight overlap to ensure no content is missed
                
                return images
                
            finally:
                driver.quit()
                if os.path.exists(temp_html):
                    os.remove(temp_html)
                
        except Exception as e:
            raise Exception(f"Failed to convert HTML to image: {e}")

    def analyze_image_with_vision(self, image_base64: str) -> Dict:
        """Send image to GPT-4 Vision model to analyze the sheet structure."""
        try:
            response = self.openai_client.chat.completions.create(
                model="gpt-4o",
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "text",
                                "text": """Analyze this financial balance sheet and identify all fields that need data entry. For each field:
1. Identify the field name from the leftmost column
2. # Skip any row where the text is bold (these are section headers)
3. For each year column, provide the cell reference where data should be entered
4. Return ONLY the JSON, no additional text

Expected JSON format:
{
    "bank_name": "string",
    "fillable_fields": [
        {
            "field_name": "string",
            "field_name_cell": "string",
            "data_cells": {
                "Mar '19": "string",
                "Mar '18": "string",
                "Mar '17": "string",
                "Mar '16": "string",
                "Mar '15": "string"
            }
        }
    ],
    "years": ["Mar '19", "Mar '18", "Mar '17", "Mar '16", "Mar '15"]
}

For example, if "Total Share Capital" appears in cell A8, and needs data in columns B through F:
{
    "bank_name": "Corporation Bank",
    "fillable_fields": [
        {
            "field_name": "Total Share Capital",
            "field_name_cell": "A8",
            "data_cells": {
                "Mar '19": "B8",
                "Mar '18": "C8",
                "Mar '17": "D8",
                "Mar '16": "E8",
                "Mar '15": "F8"
            }
        }
    ],
    "years": ["Mar '19", "Mar '18", "Mar '17", "Mar '16", "Mar '15"]
}"""
                            },
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/png;base64,{image_base64}"
                                }
                            }
                        ]
                    }
                ],
                max_tokens=4000
            )
            
            # Get content safely
            result = response.choices[0].message.content
            if not result:
                raise Exception("No content received from GPT-4 Vision model.")
            
            # Clean up the response and extract JSON
            result = result.strip()
            
            # Try to find JSON content
            try:
                # First, try to parse the entire response as JSON
                return json.loads(result)
            except json.JSONDecodeError:
                # If that fails, try to extract JSON from the response
                import re
                json_match = re.search(r'\{.*\}', result, re.DOTALL)
                if json_match:
                    try:
                        return json.loads(json_match.group())
                    except json.JSONDecodeError:
                        print("\nRaw output from Vision API:")
                        print(result)
                        raise Exception("Could not parse JSON from the response.")
                else:
                    print("\nRaw output from Vision API:")
                    print(result)
                    raise Exception("No valid JSON found in the response.")
            
        except Exception as e:
            raise Exception(f"Error analyzing image: {e}")

def main():
    try:
        analyzer = SheetVisionAnalyzer()

        # Step 1: Check API Access
        print("\nChecking Google API access...")
        analyzer.check_api_access()
        
        # Step 2: Export Sheet to HTML
        spreadsheet_id = '19Kd_Fw1kgS2Pu8oZryVWPsCpkrMgZQLQpx_zEuGVrZs'
        print("\nExporting Google Sheet to HTML...")
        html_content = analyzer.export_sheet_to_html(spreadsheet_id)

        # Step 3: Convert HTML to Image(s)
        print("\nConverting HTML to image(s)...")
        image_base64_list = analyzer.convert_html_to_image(html_content)

        # Save HTML output
        html_output_file = 'sheet_output.html'
        with open(html_output_file, 'w', encoding='utf-8') as f:
            f.write(html_content)
        print(f"\n✅ HTML content saved to {html_output_file}")

        # Save PNG output(s)
        for idx, image_base64 in enumerate(image_base64_list, 1):
            image_output_file = f'sheet_output_{idx}.png' if len(image_base64_list) > 1 else 'sheet_output.png'
            image_data = base64.b64decode(image_base64)
            with open(image_output_file, 'wb') as f:
                f.write(image_data)
            print(f"\n✅ Image saved to {image_output_file}")

        # Step 4: Analyze Image with Vision
        print("\nAnalyzing sheet structure using GPT-4 Vision...")
        # Use the first image for analysis or combine analysis from multiple images if needed
        structure = analyzer.analyze_image_with_vision(image_base64_list[0])

        # Step 5: Save Output
        output_file = 'sheet_structure.json'
        with open(output_file, 'w') as f:
            json.dump(structure, f, indent=2)
        print(f"\n✅ Sheet structure saved to {output_file}")

    except Exception as e:
        print(f"\n❌ Error: {str(e)}")
        raise

if __name__ == "__main__":
    main()
