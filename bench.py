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
from mistralai import Mistral
from google import genai
from google.genai import types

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
    client = Mistral(api_key=api_key)
    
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

def process_with_gemini(pdf_path: str, api_key: str) -> Resume:
    """Gemini 3.1: Extracts JSON directly from PDF using Gemini."""
    client = genai.Client(api_key=api_key)
    
    print("   [Gemini] Uploading file...")
    uploaded_file = client.files.upload(file=pdf_path)
    print(f"   [Gemini] Uploaded. URI: {uploaded_file.name}")
    
    # Wait for processing
    while True:
        file_info = client.files.get(name=uploaded_file.name)
        if file_info.state.name == "ACTIVE":
            break
        elif file_info.state.name == "FAILED":
            raise Exception("Gemini file processing failed")
        print("   [Gemini] Waiting for file processing...")
        time.sleep(2)
        
    print("   [Gemini] Processing PDF...")
    response = client.models.generate_content(
        model='gemini-2.5-flash',
        contents=[
            "You are an expert resume parsing assistant. Extract structured information from the provided resume. If a field is not present, omit it or leave it empty. Ensure descriptions are split logically into bullet points.",
            uploaded_file
        ],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=Resume,
            temperature=0.1,
        ),
    )
    
    # Clean up
    client.files.delete(name=uploaded_file.name)
    
    # Gemini returns a JSON string, we need to parse it into our Pydantic model
    return Resume.model_validate_json(response.text)

def process_with_openai(pdf_path: str, api_key: str) -> Resume:
    """OpenAI GPT-4o: Extracts JSON directly from PDF (via raw text or vision if converted to images).
    Since OpenAI Vision API requires images, and PDF text extraction scrambles layouts, 
    we will simulate the typical GPT-4o PDF pipeline here using PyMuPDF text -> GPT-4o.
    """
    client = OpenAI(api_key=api_key)
    text_content = extract_text_pymupdf(pdf_path)
    
    completion = client.beta.chat.completions.parse(
        model="gpt-4o",
        messages=[
            {
                "role": "system", 
                "content": "You are an expert resume parsing assistant. Extract structured information from the provided resume text. If a field is not present, omit it or leave it empty. Ensure descriptions are split logically into bullet points."
            },
            {
                "role": "user", 
                "content": text_content
            }
        ],
        response_format=Resume,
        temperature=0.1
    )
    return completion.choices[0].message.parsed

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

    openai_key = os.environ.get("OPENAI_API_KEY")
    mistral_key = os.environ.get("MISTRAL_API_KEY")
    gemini_key = os.environ.get("GEMINI_API_KEY")

    if not openai_key:
        print("Warning: OPENAI_API_KEY is not set in .env. GPT-4o track will fail.")
        
    if not mistral_key:
        print("Warning: MISTRAL_API_KEY is not set in .env. Mistral OCR track will fail.")
        
    if not gemini_key:
        print("Warning: GEMINI_API_KEY is not set in .env. Gemini track will fail.")

    for pdf_path in pdf_files:
        print(f"\nEvaluating {pdf_path.name}...")
        base_name = pdf_path.stem
        
        # 1. Mistral OCR Pipeline
        if mistral_key:
            print(" -> Running Mistral OCR Pipeline (Mistral OCR + mistral-large)")
            try:
                mistral_markdown = extract_text_mistral(str(pdf_path), mistral_key)
                mistral_result = parse_with_mistral(mistral_markdown, mistral_key)
                
                with open(results_dir / f"{base_name}_mistral.json", "w") as f:
                    f.write(mistral_result.model_dump_json(indent=2))
                with open(results_dir / f"{base_name}_mistral.md", "w") as f:
                    f.write(mistral_markdown)
                print("   [+] Mistral pipeline completed.")
            except Exception as e:
                print(f"   [-] Mistral pipeline failed: {e}")
                
        # 2. Gemini Pipeline
        if gemini_key:
            print(" -> Running Gemini Pipeline (gemini-3.1-flash-lite-preview)")
            try:
                gemini_result = process_with_gemini(str(pdf_path), gemini_key)
                
                with open(results_dir / f"{base_name}_gemini.json", "w") as f:
                    f.write(gemini_result.model_dump_json(indent=2))
                print("   [+] Gemini pipeline completed.")
            except Exception as e:
                print(f"   [-] Gemini pipeline failed: {e}")

        # 3. OpenAI GPT-4o Pipeline
        if openai_key:
            print(" -> Running OpenAI Pipeline (PyMuPDF + gpt-4o)")
            try:
                openai_result = process_with_openai(str(pdf_path), openai_key)
                
                with open(results_dir / f"{base_name}_openai.json", "w") as f:
                    f.write(openai_result.model_dump_json(indent=2))
                print("   [+] OpenAI pipeline completed.")
            except Exception as e:
                print(f"   [-] OpenAI pipeline failed: {e}")

    print("\nEvaluation complete! Check the 'results' folder to compare the JSON outputs.")

if __name__ == "__main__":
    main()
