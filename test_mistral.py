import os
from mistralai import Mistral
from dotenv import load_dotenv

load_dotenv()

client = Mistral(api_key=os.environ.get("MISTRAL_API_KEY"))
print("Uploading file...")
with open("resumes/mock_resume.pdf", "rb") as f:
    uploaded = client.files.upload(
        file={
            "file_name": "mock_resume.pdf",
            "content": f.read(),
        },
        purpose="ocr"
    )

print("File uploaded. ID:", uploaded.id)

print("Processing OCR...")
ocr_response = client.ocr.process(
    model="mistral-ocr-latest",
    document={
        "type": "document_url",
        "document_url": client.files.get_signed_url(file_id=uploaded.id).url
    }
)
print("OCR Complete.")
print(ocr_response.pages[0].markdown)
