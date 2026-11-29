# LMS Assist (CSC2115), M25B38/006

The report and slides still show **[PENDING]** where real model results go. Do these steps.

## 1. Install (Python 3.10+)
    pip install -r requirements.txt

## 2. Set a key (never write it in a file)
Get a free key from Google AI Studio (aistudio.google.com).

    Windows PowerShell:  $env:LLM_API_KEY="your-key"
    Mac / Linux:         export LLM_API_KEY="your-key"

Other providers: also set LLM_BASE_URL and LLM_MODEL. If you change model, update the prices in
results_view.py and the model and price text in build_report.py.

## 3. Run everything
    python run_all.py

It takes a while because of a pause between calls. If it stops (quota), run it again: finished calls are cached.

## 4. Your part (required)
1. Check the expected labels and expected behaviour in `evalset.py`, and the Luganda in the prompts.
2. Score every response by hand (1-5) in `results/hand_scores_v1.csv` and `hand_scores_v2.csv`.
3. Write your observations in `my_observations.md`.
4. Rebuild: `python build_report.py` then `python build_slides.py` then
   `python -c "import run_all; run_all.export_xlsx()"`.
5. Check the report has no [PENDING] and the main text is 15 pages or less (memo 2 pages or less).
6. Zip the folder again without any key.

If you change a prompt after scoring, delete `results/hand_scores_*.csv`, run again and score again.

## Demo for the oral defence
    python agent.py M12
    python agent.py "your own message"

## Files
| File | Purpose |
|---|---|
| agent.py | triage, complaint chain, agent loop, safety check |
| tools.py | retriever and the four tools |
| llm.py | API wrapper, cache, token usage |
| run_all.py | all experiments (Tasks 2-6, 8) |
| prompts/, prompts.md | prompt library (D3) |
| results/ | evaluation outputs (D4) |

All member data is fictional.
