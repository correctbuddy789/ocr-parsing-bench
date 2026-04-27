# Resume Parsing Evaluator: Baseline vs. PageIndex OCR

This project sets up an A/B evaluation to compare parsing a resume directly with PyMuPDF -> GPT-4o-mini against using PageIndex OCR -> GPT-4o-mini. 

By running this evaluator, you can measure how much PageIndex's layout-preserving capabilities improve the structured extraction of visually complex, multi-column resumes.

## Setup

1. Copy `.env.example` to `.env` and fill in your API keys:
   ```bash
   cp .env.example .env
   # Edit .env and add your OPENAI_API_KEY and PAGEINDEX_API_KEY
   ```

2. Make sure you have python installed. The dependencies have been defined in `requirements.txt`.
   If you aren't using the provided virtual environment, install them with:
   ```bash
   pip install -r requirements.txt
   ```

3. Place your test PDF resumes in the `resumes/` directory. (A `mock_resume.pdf` with a two-column layout has been generated for you as a sample).

## Running the Evaluation

Simply run the evaluator script:

```bash
python evaluate_parser.py
```
*(Or use `venv/bin/python evaluate_parser.py` if using the virtual environment)*

## Outputs

The script will process each PDF in the `resumes/` folder and output the results into the `results/` folder:
- `*_baseline.json`: The extraction using standard PDF text reading.
- `*_pageindex.json`: The extraction using PageIndex OCR markdown.
- `*_pageindex.md`: The raw markdown returned by PageIndex OCR, helpful for understanding what the model actually "saw".

You can then inspect the JSON structures to see how well bullet points, dates, and column splits were handled by each method.
