import os
import json
import time
import uuid
from typing import Optional
from pathlib import Path
from flask import Flask, render_template, request, jsonify, url_for, send_from_directory
from werkzeug.utils import secure_filename
from dotenv import load_dotenv

from pydantic import BaseModel
from openai import OpenAI
import fitz
from mistralai import Mistral
from google import genai
from google.genai import types
from pageindex import PageIndexClient

load_dotenv()

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'app/static/uploads'
app.config['RESULTS_FOLDER'] = 'app/results'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16 MB limit

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(app.config['RESULTS_FOLDER'], exist_ok=True)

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
def get_page_count(pdf_path: str) -> int:
    doc = fitz.open(pdf_path)
    return len(doc)

def extract_text_pymupdf(pdf_path: str) -> str:
    doc = fitz.open(pdf_path)
    text = ""
    for page in doc:
        text += page.get_text() + "\n"
    return text

def extract_text_mistral(pdf_path: str, api_key: str) -> str:
    client = Mistral(api_key=api_key)
    with open(pdf_path, "rb") as f:
        uploaded_file = client.files.upload(
            file={"file_name": os.path.basename(pdf_path), "content": f.read()},
            purpose="ocr"
        )
    ocr_response = client.ocr.process(
        model="mistral-ocr-latest",
        document={
            "type": "document_url",
            "document_url": client.files.get_signed_url(file_id=uploaded_file.id).url
        }
    )
    client.files.delete(file_id=uploaded_file.id)
    return "\n\n".join([page.markdown for page in ocr_response.pages])

def extract_text_pageindex(pdf_path: str, api_key: str) -> str:
    pi_client = PageIndexClient(api_key=api_key)
    result = pi_client.submit_document(pdf_path)
    doc_id = result.get("doc_id")
    
    if not doc_id:
        raise Exception(f"Failed to submit to PageIndex. Response: {result}")
        
    while True:
        ocr_result = pi_client.get_ocr(doc_id, format="raw")
        status = ocr_result.get("status")
        if status == "completed":
            return ocr_result.get("result", "")
        elif status in ["failed", "error"]:
            raise Exception(f"PageIndex OCR failed: {ocr_result}")
        
        time.sleep(5)

def parse_text_with_gemini(text_content: str, api_key: str):
    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model='gemini-3.1-flash-lite-preview',
        contents=[
            "You are an expert resume parsing assistant. Extract structured information from the provided resume text/markdown. If a field is not present, omit it or leave it empty. Ensure descriptions are split logically into bullet points.",
            text_content
        ],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=Resume,
            temperature=0.1,
        ),
    )
    usage = response.usage_metadata
    return Resume.model_validate_json(response.text), getattr(usage, 'prompt_token_count', 0), getattr(usage, 'candidates_token_count', 0)

def process_with_gemini(pdf_path: str, api_key: str):
    client = genai.Client(api_key=api_key)
    uploaded_file = client.files.upload(file=pdf_path)
    while True:
        file_info = client.files.get(name=uploaded_file.name)
        if file_info.state.name == "ACTIVE":
            break
        elif file_info.state.name == "FAILED":
            raise Exception("Gemini file processing failed")
        time.sleep(2)
        
    response = client.models.generate_content(
        model='gemini-3.1-flash-lite-preview',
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
    client.files.delete(name=uploaded_file.name)
    usage = response.usage_metadata
    return Resume.model_validate_json(response.text), getattr(usage, 'prompt_token_count', 0), getattr(usage, 'candidates_token_count', 0)

def process_with_openai(pdf_path: str, api_key: str):
    client = OpenAI(api_key=api_key)
    text_content = extract_text_pymupdf(pdf_path)
    completion = client.beta.chat.completions.parse(
        model="gpt-4o",
        messages=[
            {"role": "system", "content": "You are an expert resume parsing assistant. Extract structured information from the provided resume text. If a field is not present, omit it or leave it empty. Ensure descriptions are split logically into bullet points."},
            {"role": "user", "content": text_content}
        ],
        response_format=Resume,
        temperature=0.1
    )
    usage = completion.usage
    return completion.choices[0].message.parsed, getattr(usage, 'prompt_tokens', 0), getattr(usage, 'completion_tokens', 0)

# ==========================================
# Routes
# ==========================================
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        return jsonify({'error': 'No file part'}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No selected file'}), 400
        
    if file and file.filename.lower().endswith('.pdf'):
        original_filename = secure_filename(file.filename)
        job_id = str(uuid.uuid4())
        filename = f"{job_id}_{original_filename}"
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        
        return jsonify({
            'message': 'File uploaded successfully',
            'job_id': job_id,
            'filename': filename,
            'original_filename': original_filename
        })
    return jsonify({'error': 'Invalid file type. Only PDF allowed.'}), 400

@app.route('/process/<model_name>/<filename>', methods=['POST'])
def process_file(model_name, filename):
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    if not os.path.exists(filepath):
        return jsonify({'error': 'File not found'}), 404
        
    result_path = os.path.join(app.config['RESULTS_FOLDER'], f"{filename}_{model_name}.json")
    
    # Return cached if exists
    if os.path.exists(result_path):
        with open(result_path, 'r') as f:
            return jsonify(json.load(f))
            
    try:
        pages = get_page_count(filepath)
        input_tokens = 0
        output_tokens = 0
        cost = 0.0
        result = None
        
        if model_name == 'mistral':
            mistral_key = os.environ.get("MISTRAL_API_KEY")
            gemini_key = os.environ.get("GEMINI_API_KEY")
            if not mistral_key: return jsonify({'error': 'MISTRAL_API_KEY not set'}), 500
            if not gemini_key: return jsonify({'error': 'GEMINI_API_KEY not set'}), 500
            
            markdown = extract_text_mistral(filepath, mistral_key)
            result, input_tokens, output_tokens = parse_text_with_gemini(markdown, gemini_key)
            cost = (pages * 0.002) + (input_tokens * 0.25 / 1e6) + (output_tokens * 1.50 / 1e6)
            
        elif model_name == 'gemini':
            key = os.environ.get("GEMINI_API_KEY")
            if not key: return jsonify({'error': 'GEMINI_API_KEY not set'}), 500
            result, input_tokens, output_tokens = process_with_gemini(filepath, key)
            cost = (input_tokens * 0.25 / 1e6) + (output_tokens * 1.50 / 1e6)
            
        elif model_name == 'pageindex':
            pi_key = os.environ.get("PAGEINDEX_API_KEY")
            gemini_key = os.environ.get("GEMINI_API_KEY")
            if not pi_key: return jsonify({'error': 'PAGEINDEX_API_KEY not set'}), 500
            if not gemini_key: return jsonify({'error': 'GEMINI_API_KEY not set'}), 500
            
            markdown = extract_text_pageindex(filepath, pi_key)
            result, input_tokens, output_tokens = parse_text_with_gemini(markdown, gemini_key)
            cost = (pages * 0.01) + (input_tokens * 0.25 / 1e6) + (output_tokens * 1.50 / 1e6)
            
        elif model_name == 'openai':
            key = os.environ.get("OPENAI_API_KEY")
            if not key: return jsonify({'error': 'OPENAI_API_KEY not set'}), 500
            result, input_tokens, output_tokens = process_with_openai(filepath, key)
            cost = (input_tokens * 5.0 / 1e6) + (output_tokens * 15.0 / 1e6)
            
        else:
            return jsonify({'error': 'Invalid model selected'}), 400

        res_dict = {
            "cost_metrics": {
                "pages": pages,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "total_cost_usd": round(cost, 6)
            },
            "parsed_data": result.model_dump()
        }
        with open(result_path, 'w') as f:
            json.dump(res_dict, f, indent=2)
            
        return jsonify(res_dict)
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    app.run(debug=True, port=5000)
