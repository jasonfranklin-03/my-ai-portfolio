# Reflection: My AI Portfolio

## Overview

`my-ai-portfolio` is a four-part learning portfolio. It moves from writing prompts, to running small AI models in code, to automating everyday office tasks, to a finished AI-assisted app. The root `README.md` is only a title and `reflection.md` was empty, so this file is the first written summary of the work.

| Folder | Theme | What's inside |
|---|---|---|
| `1-prompt-templates/` | Prompting | Three Word files (`PROMPT TASK-1`, `-2`, `-3`) |
| `2-ai-coding/` | How language models work | 3 notebooks: `tokenizer`, `sentimentanalysis`, `Textgenerator` |
| `3-productivity/` | Automating routine work | 3 notebooks: `Email_generator`, `Presentation_generation`, `spreadsheet_analysis` |
| `4-ai-mini-project/` | End-to-end app | Streamlit app "Customer Segment Persona Builder" |

---

## 1. Prompt templates
- The folder holds three prompt exercises saved as Word files.
- Tasks 1 and 2 contain screenshots only (two images each, no typed text). I didn't read the screenshot contents.
- Task 3 is a prompt for an image/design tool: *"Create an attractive, colorful poster for my digital accessories business. Show the digital products clearly, and add a few very short, simple points that explain our work."*
- `PROMPT TASK-3.docx` is actually a 2-page PDF with a `.docx` extension.

## 2. AI coding (language-model basics)
Each notebook is a single short experiment.
- **tokenizer** uses `tiktoken` (`cl100k_base`) to compare characters with tokens. English "Hello, how are you today?" is 25 characters and 7 tokens. The Tamil word is 8 characters but 11 tokens, and a three-word Tamil sentence is 26 characters but 33 tokens.
  - The takeaway is that non-English text costs more tokens, and model limits and costs are measured in tokens, not characters.
- **sentimentanalysis** uses a Hugging Face `pipeline`. It defaults to DistilBERT (SST-2) and classifies two reviews as POSITIVE and NEGATIVE, both with score 1.0. It also runs a GPT-2 text-generation call.
- **Textgenerator** runs GPT-2 greedy decoding (`do_sample=False`, seed 42) on the prompt "the capital of india is".
  - The takeaway is that a small model continues text and doesn't reliably answer factual questions.

## 3. Productivity automation
All three notebooks are plain pandas scripts, not LLM calls.
- **Email_generator** reads `student.csv` and builds a personalised result email per student. The remark is rule-based: marks of 80 or more, 60 or more, or below 60 give different comments, plus an attendance warning below 75%.
- **Presentation_generation** reads `slides.csv`, uses `python-pptx` to build one slide per month listing each department's budget, spend and score, and saves `department_performance.pptx`. The output shows 13 slides.
- **spreadsheet_analysis** reads `sales.csv`, aggregates by month and region, and prints totals, averages, the top 3 rows and a pivot table. It also draws a bar chart of sales by month and region.

The input CSVs (`student.csv`, `slides.csv`, `sales.csv`) are not in the repo.

## 4. Mini project: Customer Segment Persona Builder
**Goal:** turn customer transaction summaries into marketing personas, campaign offers and SMS drafts without exposing individual customers.

**Stack:** Streamlit, pandas, the Groq API (model `openai/gpt-oss-20b`, `reasoning_effort="low"`, 4000 max tokens) and python-dotenv. The key comes from `.env` or Streamlit secrets.

**Data:** 260 synthetic rows from `generate_data.py` (seed 42). The columns are `customer_id, city_tier, last_purchase_date, orders_12m, spend_12m, top_category`. `data/small_segment.csv` (17 rows) is an edge-case file.

**Pipeline** (`app.py`, about 477 lines):
1. Validate and clean the CSV. Empty files, missing columns, negative or invalid numbers, duplicate IDs, bad dates and unknown city tiers are each handled with a warning or an error.
2. Score RFM (recency, frequency, monetary) with fixed thresholds, then assign a segment (first match wins). The sample data gives Champions 58, Loyal 82, At Risk 65 and Lost 55.
3. Aggregate per segment. Segments with fewer than 5 customers are withheld. Shares are computed over the sent segments only, so a withheld segment can't be worked out by subtraction.
4. Make one Groq call with aggregates only. The system prompt forbids stereotypes, false urgency and invented facts.
5. Validate the JSON reply in code. It rejects invented or duplicate segments, wrong offer counts, SMS over 160 characters and listed urgency phrases such as "hurry" or "last chance".
6. A human reviews the text. The UI offers a prompt log and a personas download.

**Design idea worth remembering:** pandas does all the maths, and the model only writes text. That keeps the numbers deterministic, and Python acts as the checker on the model's output.

**Prompt iteration (`prompts.md`):** v2 changes one thing. The SMS limit goes from "at most 160" to "aim for 140, never exceed 160", because models count characters poorly. This is an untested hypothesis.

**Testing:** `test-log.md` defines 12 tests: 5 normal, 3 edge, 2 invalid and 2 extra (missing key, bad rows). The Actual and Pass/Fail columns are blank.

---

## Gaps to fix
- **Test log:** not executed. The README says "___ of 12 tests passed".
- **Improvement section:** the before/after results for prompt v2 are empty.
- **Live App Link:** blank.
- **Broken link:** the README points to `prompts/prompts.md`, but the file is `4-ai-mini-project/prompts.md`.
- **Duplicate READMEs:** `README.md` and `README.MD` coexist in `4-ai-mini-project/`. `2-ai-coding/` also has both `README.MD` and `readme.md`, and several of these READMEs are empty. On case-insensitive systems this can cause conflicts.
- **Missing data:** the productivity notebooks need CSVs that aren't included, so they can't be re-run from the repo.
- **Type mismatch:** `PROMPT TASK-3.docx` is really a PDF.
- **Known limitation (from the README):** the urgency check covers only the SMS text and only the listed English phrases.

## What this portfolio shows
- **Range:** prompt writing, token and model internals, scripted automation and a deployable app.
- **Strongest piece:** the mini project, for its privacy-aware design, input validation, output checking and attention to responsible-AI limits.
- **Biggest opportunity:** finish the evidence. Run the tests, record the v1 vs v2 prompt comparison, add the live link and fill the empty READMEs.

