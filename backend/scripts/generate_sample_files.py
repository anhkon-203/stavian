"""
Script to generate sample Excel and PDF files using the ExportService.
These files are generated in `backend/data/samples/` and can be used to test upload/parsing features.
"""
import os
import sys

# Add the parent directory of backend to path to allow absolute imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import SessionLocal
from app.services.export_service import ExportService

def main():
    db = SessionLocal()
    try:
        export_svc = ExportService(db)
        
        # Ensure target samples directory exists
        samples_dir = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 
            "data", 
            "samples"
        )
        os.makedirs(samples_dir, exist_ok=True)
        
        # 1. Generate sample Excel
        excel_path = os.path.join(samples_dir, "sample_data.xlsx")
        print(f"Generating Excel sample at: {excel_path}...")
        excel_data = export_svc.generate_excel(commodity="all", days=90)
        with open(excel_path, "wb") as f:
            f.write(excel_data)
        print("Excel sample generated successfully.")

        # 2. Generate sample PDF
        pdf_path = os.path.join(samples_dir, "sample_report.pdf")
        print(f"Generating PDF sample at: {pdf_path}...")
        pdf_data = export_svc.generate_pdf(commodity="all", days=90)
        with open(pdf_path, "wb") as f:
            f.write(pdf_data)
        print("PDF sample generated successfully.")
        
    except Exception as e:
        print(f"Error generating sample files: {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()

if __name__ == "__main__":
    main()
