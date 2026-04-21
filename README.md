# Balanc-ai - Balance Sheet & P&L Analyzer

A powerful tool that automatically extracts financial data from PDFs and populates Google Sheets with structured data for both Balance Sheets and Profit & Loss statements. Built with Streamlit, GPT Vision, and Google Sheets API.

# Balance Sheet

https://github.com/user-attachments/assets/d41ca1f0-081e-49ea-98aa-3560fc88bf06


# P & L Statement



https://github.com/user-attachments/assets/f368a1ba-15e9-41c4-9668-49c68d14c958



## 🌟 Features

- **PDF Processing**: Extract financial data from PDF documents
- **Smart Analysis**: Uses GPT-4 Vision to understand sheet structure
- **Automated Population**: Automatically maps and fills data in Google Sheets
- **Dual Statement Support**: Process both Balance Sheets and Profit & Loss statements
- **Multi-Page Support**: Process single or multiple pages from PDFs
- **Visual Progress**: Real-time progress tracking and visual feedback
- **Template System**: Support for multiple sheet templates
- **Processing History**: Track all processed documents
- **Dynamic Folders**: Creates a new Google Drive folder for each session

## 🚀 Quick Start

### Prerequisites

1. Python 3.8 or higher
2. Google Cloud Project with enabled APIs:
   - Google Drive API
   - Google Sheets API
3. OpenAI API key (for GPT-4 Vision)
4. Chrome/Chromium (for sheet rendering)

### Installation

1. Clone the repository:
```bash
git clone https://github.com/manas95826/balanc-ai.git
cd balanc-ia
```

2. Create and activate a virtual environment:
```bash
python -m venv env
source env/bin/activate  # On Windows: env\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

### Configuration

1. Create a `.env` file in the project root with:
```env
OPENAI_API_KEY="your-openai-api-key"
GOOGLE_SHEETS_CREDENTIALS='{"your":"service-account-json"}'
```

2. Set up Google Cloud:
   - Create a project in Google Cloud Console
   - Enable Google Drive and Sheets APIs
   - Create a service account and download credentials
   - Share your template sheet with the service account email

## 📊 Usage

1. Start the application:
```bash
streamlit run main.py
```

2. In the web interface:
   - Select a sheet template (Balance Sheet or P&L)
   - Upload your financial PDF
   - For multi-page PDFs, select relevant pages
   - Click "Process Statement"
   - Monitor progress through the visual indicators
   - Access your populated sheet via the provided link

## 🔧 Components

### 1. Sheet Vision Analyzer (`sheet_to_image.py`)
- Converts Google Sheets to HTML/images
- Uses GPT-4 Vision for structure analysis
- Preserves formatting and styling
- Handles large tables with pagination

### 2. Sheet Filler (`sheet_filler.py`)
- Maps extracted data to specific cells
- Supports both Balance Sheet and P&L statement formats
- Handles number format conversions
- Updates cells while preserving formatting
- Provides detailed logging

### 3. Web Interface (`main.py`)
- User-friendly Streamlit interface
- Template selection for different statement types
- Real-time progress tracking
- Multi-step processing visualization
- Processing history management

## 📝 Template Structure

The system expects sheet templates with:
- Clear field labels in the leftmost column
- Consistent formatting for headers
- Designated areas for data entry
- Year columns properly labeled

### Balance Sheet Template
- Assets and Liabilities sections
- Clear demarcation of current and non-current items
- Total and subtotal rows properly formatted

### P&L Template
- Revenue and expense categories
- Operating and non-operating items
- Profit margins and ratios
- Year-over-year comparison columns

## 🔍 Supported File Types

- PDF files (text-searchable)
- Maximum file size: 200MB
- Recommended: Financial statements, balance sheets, P&L statements

## ⚠️ Important Notes

- PDFs must be text-searchable (not scanned images)
- Template sheets must be shared with the service account
- Large PDFs may take longer to process
- Internet connection required for API access
