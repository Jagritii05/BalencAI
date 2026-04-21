import os
import json
import base64
import streamlit as st
import PyPDF2
from dotenv import load_dotenv
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
from pnl_statement.sheet_to_image import SheetVisionAnalyzer
from pnl_statement.sheet_filler import SheetFiller
from datetime import datetime
from PIL import Image
import io

# Must be the first Streamlit command
st.set_page_config(page_title="P&L Statement Analyzer", page_icon="📊", layout="wide")

# Custom CSS for better UI
st.markdown("""
<style>
    .stProgress > div > div > div > div {
        background-color: #1f77b4;
    }
    .main-header {
        font-size: 2.5rem;
        font-weight: 600;
        color: #1f77b4;
        margin-bottom: 1rem;
        text-align: center;
    }
    .sub-header {
        font-size: 1.5rem;
        font-weight: 500;
        color: #2c3e50;
        margin: 1rem 0;
    }
    .status-box {
        padding: 1rem;
        border-radius: 0.5rem;
        background-color: rgba(255, 255, 255, 0.1);
        border: 1px solid rgba(255, 255, 255, 0.2);
        margin: 1rem 0;
    }
    .success-box {
        background-color: rgba(25, 135, 84, 0.2);
        border-color: rgba(25, 135, 84, 0.3);
        color: #198754;
    }
    .info-box {
        background-color: rgba(13, 110, 253, 0.1);
        border-color: rgba(13, 110, 253, 0.2);
        color: #ffffff;
        padding: 1.5rem;
        border-radius: 0.5rem;
        margin: 1.5rem 0;
        backdrop-filter: blur(10px);
    }
    .preview-box {
        padding: 1rem;
        border-radius: 0.5rem;
        background-color: rgba(255, 255, 255, 0.1);
        border: 1px solid rgba(255, 255, 255, 0.2);
        margin: 1rem 0;
        box-shadow: 0 2px 4px rgba(0,0,0,0.1);
    }
    .year-chip {
        background-color: rgba(52, 152, 219, 0.3);
        color: #ffffff;
        padding: 0.4rem 0.8rem;
        border-radius: 1rem;
        margin: 0.2rem;
        font-size: 0.9rem;
        display: inline-block;
        border: 1px solid rgba(52, 152, 219, 0.5);
        backdrop-filter: blur(5px);
    }
    .instruction-box {
        background-color: rgba(52, 73, 94, 0.2);
        border: 1px solid rgba(52, 73, 94, 0.3);
        color: #ffffff;
        padding: 1.5rem;
        border-radius: 0.5rem;
        margin: 1.5rem 0;
        backdrop-filter: blur(10px);
    }
    .instruction-box h3 {
        color: #3498db;
        margin-bottom: 1rem;
    }
    .instruction-box ul, .instruction-box ol {
        margin-left: 1.5rem;
        margin-bottom: 1rem;
    }
    .instruction-box li {
        margin-bottom: 0.5rem;
    }
    .upload-box {
        background-color: rgba(52, 152, 219, 0.1);
        border: 1px solid rgba(52, 152, 219, 0.2);
        padding: 1.5rem;
        border-radius: 0.5rem;
        margin: 1.5rem 0;
        text-align: center;
    }
</style>
""", unsafe_allow_html=True)

# Load environment variables
load_dotenv()

def initialize_drive_folder():
    """Initialize or create the Google Drive folder for storing sheets."""
    try:
        credentials_json = os.getenv('GOOGLE_SHEETS_CREDENTIALS')
        if not credentials_json:
            raise ValueError("Missing GOOGLE_SHEETS_CREDENTIALS in .env file")
        
        credentials_dict = json.loads(credentials_json.strip())
        creds = Credentials.from_service_account_info(
            credentials_dict,
            scopes=['https://www.googleapis.com/auth/drive']
        )
        drive_service = build('drive', 'v3', credentials=creds)
        
        # Check if folder exists
        folder_id = os.getenv('GOOGLE_DRIVE_FOLDER_ID')
        if folder_id:
            try:
                # Verify folder exists and is accessible
                drive_service.files().get(fileId=folder_id).execute()
                return folder_id
            except Exception:
                # Folder not found or not accessible
                folder_id = None
        
        # Create new folder if needed
        if not folder_id:
            folder_metadata = {
                'name': 'Balance Sheet Analysis',
                'mimeType': 'application/vnd.google-apps.folder'
            }
            folder = drive_service.files().create(
                body=folder_metadata,
                fields='id'
            ).execute()
            folder_id = folder.get('id')
            
            # Make folder accessible to anyone with the link
            drive_service.permissions().create(
                fileId=folder_id,
                body={'type': 'anyone', 'role': 'reader'},
                fields='id'
            ).execute()
            
            st.info(f"""Created new Google Drive folder for storing sheets. 
            Please add this to your .env file:
            GOOGLE_DRIVE_FOLDER_ID="{folder_id}"
            """)
            
        return folder_id
    except Exception as e:
        st.error(f"Failed to initialize Drive folder: {str(e)}")
        return None

# Verify required environment variables
if not os.getenv('GOOGLE_SHEETS_CREDENTIALS'):
    st.error("Missing GOOGLE_SHEETS_CREDENTIALS in .env file")
    st.stop()

# Initialize Drive folder
DRIVE_FOLDER_ID = initialize_drive_folder()

# Template sheet IDs
TEMPLATE_SHEETS = {
    'default': os.getenv('DEFAULT_TEMPLATE_SHEET_ID', '1wJxyNya3WPTek2wzfxflMkz8fnovIrC_PM7GNw7LPrA'),
    'simple': os.getenv('SIMPLE_TEMPLATE_SHEET_ID', 'SIMPLE_TEMPLATE_ID')
}

def create_sheet_copy(template_id: str) -> str:
    """Create a copy of the template sheet."""
    try:
        # Initialize Google Sheets API
        credentials_json = os.getenv('GOOGLE_SHEETS_CREDENTIALS')
        if not credentials_json:
            raise ValueError("Missing GOOGLE_SHEETS_CREDENTIALS in .env")
        
        credentials_dict = json.loads(credentials_json.strip())
        creds = Credentials.from_service_account_info(
            credentials_dict,
            scopes=['https://www.googleapis.com/auth/drive']
        )
        drive_service = build('drive', 'v3', credentials=creds)
        
        # Create a copy of the template
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        copy_metadata = {
            'name': f'Balance Sheet Analysis - {timestamp}',
            'parents': [DRIVE_FOLDER_ID] if DRIVE_FOLDER_ID else []
        }
        
        result = drive_service.files().copy(
            fileId=template_id,
            body=copy_metadata
        ).execute()
        
        # Make the new sheet accessible to anyone with the link
        drive_service.permissions().create(
            fileId=result['id'],
            body={'type': 'anyone', 'role': 'writer'},
            fields='id'
        ).execute()
        
        return result['id']
    except Exception as e:
        raise Exception(f"Failed to create sheet copy: {e}")

def extract_text_from_pdf(pdf_file):
    """Extract text from uploaded PDF file with page selection."""
    try:
        pdf_reader = PyPDF2.PdfReader(pdf_file)
        total_pages = len(pdf_reader.pages)
        
        # Initialize text variable
        text = ""
        
        # Let user select pages if multiple pages exist
        if total_pages > 1:
            st.write(f"PDF has {total_pages} pages. Select pages to process:")
            selected_pages = st.multiselect(
                "Choose pages to analyze",
                range(1, total_pages + 1),
                default=[1],
                key="page_selector"
            )
            
            # Validate page selection
            if not selected_pages:
                st.warning("Please select at least one page to process.")
                return None
        else:
            selected_pages = [1]
        
        # Extract text from selected pages
        for page_num in selected_pages:
            try:
                page = pdf_reader.pages[page_num - 1]
                page_text = page.extract_text()
                if page_text:
                    text += f"\n--- Page {page_num} ---\n{page_text}"
                else:
                    st.warning(f"No text could be extracted from page {page_num}")
            except Exception as e:
                st.warning(f"Error extracting text from page {page_num}: {str(e)}")
                continue
        
        # Check if any text was extracted
        if not text.strip():
            st.error("No text could be extracted from the selected pages. Please ensure the PDF contains searchable text.")
            return None
            
        return text
    except Exception as e:
        raise Exception(f"Failed to extract text from PDF: {str(e)}")

def display_sheet_image(image_base64: str, caption: str = None):
    """Display a base64 encoded image with optional caption."""
    try:
        image_data = base64.b64decode(image_base64)
        image = Image.open(io.BytesIO(image_data))
        
        # Create a column layout
        col1, col2, col3 = st.columns([1, 3, 1])
        with col2:
            st.image(image, caption=caption, use_container_width=True)
    except Exception as e:
        st.warning(f"Could not display sheet image: {str(e)}")

def display_structure_preview(structure: dict):
    """Display the analyzed sheet structure in a user-friendly format."""
    st.markdown("### 📊 Sheet Structure Analysis")
    
    # Create tabs for different views
    tab1, tab2 = st.tabs(["📑 Field Overview", "🔍 Detailed Structure"])
    
    with tab1:
        # Display basic statistics
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Total Fields", len(structure.get('fillable_fields', [])))
        with col2:
            st.metric("Years Covered", len(structure.get('years', [])))
        with col3:
            st.metric("Bank", structure.get('bank_name', 'N/A'))
        
        # Display years as chips
        st.markdown("#### 📅 Years Analyzed")
        years_html = " ".join([
            f'<span class="year-chip">{year}</span>'
            for year in structure.get('years', [])
        ])
        st.markdown(f"<div style='margin: 1rem 0;'>{years_html}</div>", unsafe_allow_html=True)
    
    with tab2:
        # Display detailed structure
        for field in structure.get('fillable_fields', []):
            with st.expander(f"📍 {field['field_name']}"):
                st.markdown(f"""
                - **Field Location:** `{field['field_name_cell']}`
                - **Data Cells:**
                """)
                for year, cell in field['data_cells'].items():
                    st.markdown(f"  - {year}: `{cell}`")

def preview_mapped_data(structure, extracted_text):
    """Preview data mappings."""
    st.write("🔍 Starting data mapping process...")
    
    filler = SheetFiller()
    st.write("📊 Structure received:", structure)
    st.write("📝 Extracted text length:", len(extracted_text))
    
    try:
        st.write("⚙️ Attempting to extract and map data...")
        result = filler.extract_and_map_data(structure, extracted_text)
        st.write("✅ Data mapping completed")
        st.write("📊 Number of mapped cells:", len(result['cell_mappings']))
        
        # Log first few mappings as sample
        st.write("🔍 Sample of mapped data (first 5 entries):")
        sample_mappings = dict(list(result['cell_mappings'].items())[:5])
        st.json(sample_mappings)
        
        # Create tabs for different views
        tab1, tab2 = st.tabs(["📊 Table View", "📝 Details View"])
        
        with tab1:
            # Convert to a more readable format
            preview_data = []
            for cell, value in result['cell_mappings'].items():
                formatted_value = f"{value:,}" if isinstance(value, (int, float)) else value
                preview_data.append({
                    "Cell": cell,
                    "Value": formatted_value,
                    "Description": structure.get(cell, {}).get('description', 'N/A')
                })
            
            # Show as a dataframe
            import pandas as pd
            df = pd.DataFrame(preview_data)
            st.dataframe(df, use_container_width=True)
        
        with tab2:
            # Group by years
            years = structure.get('years', [])
            st.write("📅 Processing data for years:", years)
            
            for year in years:
                with st.expander(f"📅 {year}"):
                    year_data = {
                        cell: value for cell, value in result['cell_mappings'].items()
                        if any(field['data_cells'].get(year) == cell 
                              for field in structure.get('fillable_fields', []))
                    }
                    st.write(f"Found {len(year_data)} values for {year}")
                    for cell, value in year_data.items():
                        formatted_value = f"{value:,}" if isinstance(value, (int, float)) else value
                        st.markdown(f"- **{cell}**: {formatted_value}")
        
        return result
        
    except Exception as e:
        st.error(f"❌ Error in data mapping process: {str(e)}")
        st.write("🔍 Debug information:")
        st.write("Structure keys:", list(structure.keys()) if structure else None)
        st.write("Structure fillable fields:", len(structure.get('fillable_fields', [])) if structure else None)
        raise e

def process_sheet_with_status():
    """Process the sheet with two main steps and sub-steps."""
    try:
        # Validate extracted text
        if not st.session_state.get('extracted_text'):
            st.error("No text has been extracted from the PDF. Please try uploading the file again.")
            return
            
        # Main progress tracking
        main_progress = st.progress(0)
        main_status = st.empty()
        
        # Step containers
        step1_container = st.container()
        step2_container = st.container()
        
        with step1_container:
            st.markdown("### Step 1: Sheet Analysis")
            step1_progress = st.progress(0)
            step1_status = st.empty()
            substep1_status = st.empty()
            
            def update_step1_progress(progress: int, message: str, substep: str = None):
                """Update Step 1 progress and status."""
                step1_progress.progress(progress)
                step1_status.text(message)
                if substep:
                    substep1_status.text(f"Sub-step: {substep}")
                main_progress.progress(progress // 2)
            
            # Step 1a: Create sheet copy (20%)
            update_step1_progress(20, "Analyzing Sheet Structure...", "Creating new sheet")
            new_sheet_id = create_sheet_copy(st.session_state.template_sheet_id)
            sheet_link = f"https://docs.google.com/spreadsheets/d/{new_sheet_id}"
            st.write("📄 Created new sheet:", sheet_link)
            
            # Initialize analyzers
            analyzer = SheetVisionAnalyzer()
            filler = SheetFiller()

            # Step 1b: Export to HTML (40%)
            update_step1_progress(40, "Analyzing Sheet Structure...", "Exporting to HTML")
            html_content = analyzer.export_sheet_to_html(new_sheet_id)
            st.write("📝 HTML content length:", len(html_content))

            # Step 1c: Convert to image (60%)
            update_step1_progress(60, "Analyzing Sheet Structure...", "Converting to image")
            image_base64_list = analyzer.convert_html_to_image(html_content)
            st.write("🖼️ Generated images:", len(image_base64_list))
            
            # Display the sheet image
            display_sheet_image(image_base64_list[0], "Sheet Template")

            # Step 1d: Analyze structure (80%)
            update_step1_progress(80, "Analyzing Sheet Structure...", "Analyzing with Vision AI")
            structure = analyzer.analyze_image_with_vision(image_base64_list[0])
            st.write("🔍 Structure analysis complete")
            st.write("📊 Number of fillable fields:", len(structure.get('fillable_fields', [])))
            
            # Save and display structure
            with open('sheet_structure.json', 'w') as f:
                json.dump(structure, f, indent=2)
            st.write("💾 Structure saved to sheet_structure.json")
            
            # Complete Step 1 (100%)
            update_step1_progress(100, "Sheet Analysis Complete! ✓")
            substep1_status.empty()
            
            # Show structure preview
            display_structure_preview(structure)
            
            # Show Step 1 summary
            st.success(f"""
            ✓ Sheet Analysis Complete
            - Template copied: [View Sheet]({sheet_link})
            - Structure analyzed: {len(structure.get('fillable_fields', []))} fields identified
            """)
        
        # Start Step 2
        with step2_container:
            st.markdown("### Step 2: Data Processing")
            step2_progress = st.progress(0)
            step2_status = st.empty()
            substep2_status = st.empty()
            
            def update_step2_progress(progress: int, message: str, substep: str = None):
                """Update Step 2 progress and status."""
                step2_progress.progress(progress)
                step2_status.text(message)
                if substep:
                    substep2_status.text(f"Sub-step: {substep}")
                main_progress.progress(50 + (progress // 2))
            
            # Step 2a: Map data (40%)
            update_step2_progress(40, "Processing Financial Data...", "Mapping values")
            st.write("🔄 Starting data mapping...")
            result = preview_mapped_data(structure, st.session_state.extracted_text)
            
            # Step 2b: Update sheet (80%)
            update_step2_progress(80, "Processing Financial Data...", "Updating sheet")
            st.write("📝 Attempting to update sheet values...")
            try:
                filler.update_sheet_values(new_sheet_id, result['cell_mappings'])
                st.write("✅ Sheet values updated successfully")
            except Exception as e:
                st.error(f"❌ Error updating sheet values: {str(e)}")
                raise e
            
            # Complete Step 2 (100%)
            update_step2_progress(100, "Data Processing Complete! ✓")
            substep2_status.empty()
            
            # Save to processing history
            if 'processing_history' not in st.session_state:
                st.session_state.processing_history = []
            
            st.session_state.processing_history.append({
                'timestamp': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                'sheet_id': new_sheet_id,
                'cells_updated': len(result['cell_mappings'])
            })

            # Show Step 2 summary
            st.success(f"""
            ✓ Data Processing Complete
            - Values mapped: {len(result['cell_mappings'])} cells
            - Sheet updated successfully
            """)

        # Final success message with complete summary
        main_progress.progress(100)
        main_status.success(f"""
        🎉 Processing Complete! 
        
        **Summary:**
        - Sheet ID: `{new_sheet_id}`
        - Fields Identified: {len(structure.get('fillable_fields', []))}
        - Cells Updated: {len(result['cell_mappings'])}
        - Status: Complete
        
        **Actions:**
        - [Open Google Sheet]({sheet_link})
        - [Download as Excel]({sheet_link}/export?format=xlsx)
        - [Download as PDF]({sheet_link}/export?format=pdf)
        """)

    except Exception as e:
        st.error(f"Error during processing: {str(e)}")
        raise

def show_processing_history():
    """Display historical processing log."""
    if 'processing_history' in st.session_state and st.session_state.processing_history:
        st.write("### Processing History")
        for entry in st.session_state.processing_history:
            st.write(f"""
            **{entry['timestamp']}**  
            Sheet ID: [{entry['sheet_id']}](https://docs.google.com/spreadsheets/d/{entry['sheet_id']})  
            Cells Updated: {entry['cells_updated']}
            """)

def main():
    st.markdown('<h1 class="main-header">Balanc-ai</h1>', unsafe_allow_html=True)
    
    st.markdown("""
    <div class="info-box">
    📈 Upload a PDF containing financial data, and we'll automatically extract and populate a balance sheet.
    </div>
    """, unsafe_allow_html=True)

    # Template selection with custom styling
    st.markdown('<div style="margin-bottom: 1.5rem;">', unsafe_allow_html=True)
    templates = TEMPLATE_SHEETS.copy()
    selected_template = st.selectbox(
        "Select Sheet Template",
        options=list(templates.keys()),
        format_func=lambda x: x.title()
    )
    st.markdown('</div>', unsafe_allow_html=True)
    st.session_state.template_sheet_id = templates[selected_template]
    
    # File uploader
    uploaded_file = st.file_uploader(
        "Upload your financial PDF",
        type=['pdf'],
        help="Upload a PDF file containing your financial statements"
    )
    
    if uploaded_file:
        try:
            # Extract text from PDF
            with st.spinner("Extracting text from PDF..."):
                extracted_text = extract_text_from_pdf(uploaded_file)
                st.session_state.extracted_text = extracted_text
                
                # Show extracted text in expandable section
                with st.expander("📄 View Extracted Text"):
                    st.text_area("Extracted Content", extracted_text, height=200)
            
            # Process button
            if st.button("🚀 Process Balance Sheet", use_container_width=True):
                process_sheet_with_status()
                
        except Exception as e:
            st.error(f"Error processing file: {str(e)}")
    
    # Show processing history
    with st.expander("📋 View Processing History"):
        show_processing_history()
    
    # Add helpful information
    st.markdown("""
    <div class="instruction-box">
    <h3>📝 Instructions</h3>
    <ol>
        <li>Select a sheet template for your data</li>
        <li>Upload a PDF containing your financial data</li>
        <li>For multi-page PDFs, select which pages to analyze</li>
        <li>Review the extracted text to ensure it's correct</li>
        <li>Click "Process Balance Sheet" to begin analysis</li>
    </ol>
    
    <h3>📌 Notes</h3>
    <ul>
        <li>The system works best with clearly formatted financial data</li>
        <li>Make sure your PDF is text-searchable (not scanned images)</li>
        <li>You can view your processing history below</li>
        <li>Multiple sheet templates are available for different formats</li>
    </ul>
    </div>
    """, unsafe_allow_html=True)

if __name__ == "__main__":
    main() 