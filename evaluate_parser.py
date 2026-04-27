import os
import json
import time
import glob
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from pydantic import BaseModel
from openai import OpenAI
import fitz  # PyMuPDF
from pageindex import PageIndexClient

# Load environment variables from .env file
load_dotenv()

# ==========================================
# Schema Definition
# ==========================================
class Experience(BaseModel):
    company_name: str
    job_title: str
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    description: list[str]

class Education(BaseModel):
    institution: str
    degree: str
    start_date: Optional[str] = None
    end_date: Optional[str] = None

class Resume(BaseModel):
    first_name: str
    last_name: str
    email: Optional[str] = None
    phone: Optional[str] = None
    skills: list[str]
    experience: list[Experience]
    education: list[Education]

# ==========================================
# Extraction Functions
# ==========================================

def extract_text_pymupdf(pdf_path: str) -> str:
    """Baseline: Extracts raw text from PDF using PyMuPDF."""
    doc = fitz.open(pdf_path)
    text = ""
    for page in doc:
        text += page.get_text() + "\n"
    return text

def extract_text_mistral(pdf_path: str, api_key: str) -> str:
    """Mistral OCR: Extracts markdown using Mistral's latest OCR API."""
    from mistralai import Mistral
    client = Mistral(api_key=api_key)
    
    print("   [Mistral] Uploading file...")
    with open(pdf_path, "rb") as f:
        uploaded_file = client.files.upload(
            file={
                "file_name": os.path.basename(pdf_path),
                "content": f.read(),
            },
            purpose="ocr"
        )
    print(f"   [Mistral] Uploaded. ID: {uploaded_file.id}")
    
    print("   [Mistral] Processing OCR...")
    ocr_response = client.ocr.process(
        model="mistral-ocr-latest",
        document={
            "type": "document_url",
            "document_url": client.files.get_signed_url(file_id=uploaded_file.id).url
        }
    )
    
    # Clean up the uploaded file to avoid clutter
    client.files.delete(file_id=uploaded_file.id)
    
    # Combine markdown from all pages
    markdown_text = "\n\n".join([page.markdown for page in ocr_response.pages])
    return markdown_text

def parse_with_mistral(text_content: str, api_key: str) -> Resume:
    """Takes raw text or markdown and extracts JSON using Mistral's LLM."""
    from mistralai import Mistral
    client = Mistral(api_key=api_key)
    
    # We will use mistral-large-latest for reliable structured output
    response = client.chat.parse(
        model="mistral-large-latest",
        messages=[
            {
                "role": "system", 
                "content": "You are an expert resume parsing assistant. Extract structured information from the provided resume text/markdown. If a field is not present, omit it or leave it empty. Ensure descriptions are split logically into bullet points."
            },
            {
                "role": "user", 
                "content": text_content
            }
        ],
        response_format=Resume,
        temperature=0.1
    )
    return response.choices[0].message.parsed

# ==========================================
# Main Evaluation Workflow
# ==========================================

def main():
    resumes_dir = Path("resumes")
    results_dir = Path("results")
    results_dir.mkdir(exist_ok=True)
    
    pdf_files = list(resumes_dir.glob("*.pdf"))
    if not pdf_files:
        print("No PDF resumes found in the 'resumes' directory. Please add some to evaluate.")
        return

    mistral_key = os.environ.get("MISTRAL_API_KEY")

    if not mistral_key:
        print("Error: MISTRAL_API_KEY is not set in .env")
        return

    for pdf_path in pdf_files:
        print(f"\nEvaluating {pdf_path.name}...")
        base_name = pdf_path.stem
        
        # 1. Baseline Extraction
        print(" -> Running Baseline (PyMuPDF + mistral-large)")
        try:
            baseline_text = extract_text_pymupdf(str(pdf_path))
            baseline_result = parse_with_mistral(baseline_text, mistral_key)
            
            with open(results_dir / f"{base_name}_baseline.json", "w") as f:
                f.write(baseline_result.model_dump_json(indent=2))
            print("   [+] Baseline completed.")
        except Exception as e:
            print(f"   [-] Baseline failed: {e}")

        # 2. Mistral OCR Extraction
        print(" -> Running Mistral OCR Pipeline (Mistral OCR + mistral-large)")
        try:
            mistral_markdown = extract_text_mistral(str(pdf_path), mistral_key)
            mistral_result = parse_with_mistral(mistral_markdown, mistral_key)
            
            with open(results_dir / f"{base_name}_mistral.json", "w") as f:
                f.write(mistral_result.model_dump_json(indent=2))
            
            # Optionally save the raw markdown to see what Mistral saw
            with open(results_dir / f"{base_name}_mistral.md", "w") as f:
                f.write(mistral_markdown)
                
            print("   [+] Mistral pipeline completed.")
        except Exception as e:
            print(f"   [-] Mistral pipeline failed: {e}")

    print("\nEvaluation complete! Check the 'results' folder to compare the JSON outputs.")

if __name__ == "__main__":
    main()
