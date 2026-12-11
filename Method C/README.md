# Pseudocode Evaluation System

A compact Streamlit app for managing pseudocode datasets, two independent human annotations, test ZIPs, run results, and completeness comparisons.

## Run

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run app.py
```

The app creates `data/system_data.json` on first save. Back up the `data` folder to preserve datasets, annotations, uploaded tests, and run history.

## LLM evaluation with OpenAI

In **LLM Scores**, enter an OpenAI API key and model ID (defaults to `gpt-5.6-luna`). The app sends chat-completions requests directly to OpenAI; the API key is kept in the browser session and is not saved in `system_data.json`. For the shared generation/evaluation client, set `OPENAI_API_KEY`; OpenAI is selected ahead of Gemini or OpenRouter when multiple keys are present. `OPENAI_MODEL` can override the default model.


## Dataset format

In **Dataset Management**, enter a new Question ID and upload Original Code, Generated Pseudocode, and at least one regenerated-code JSON file; upload any combination of GPT, Gemini, and Claude. To add code to existing submissions, open the existing-dataset section and choose its Dataset and Question ID, then upload one or more version JSON files without re-uploading Original Code or Pseudocode. The code fields are `Regenerated Code`, `Regenerated Code - Gemini`, and `Regenerated Code - Claude`. Records are matched by the exact `User ID` string, and all uploaded files for a new dataset must contain matching IDs. For an existing dataset, uploaded User IDs must already exist for that question. Each record needs a `User ID` and its text field; `Question ID` can be omitted because it is entered on the page, or included if it matches the selected question. Text content may be a string or an array of text lines; arrays are joined with newline characters.

Example `original_code.json`:

```json
[
  {"User ID": "001", "Original Code": "print('hello')"},
  {"User ID": "002", "Original Code": ["x = 1", "print(x)"]}
]
```

The Pseudocode field accepts `Generated Pseudocode`; regenerated code accepts `Pseudocode to Code` or `code`. Keep IDs quoted as strings to preserve leading zeros. The app rejects missing/duplicate IDs, unmatched records, invalid JSON, or rows with a different Question ID. The Question ID is also used as the internal dataset name. You can add more users to that question during the initial dataset upload; duplicate Question ID / User ID pairs are rejected.

## Test ZIP format

Upload one Test Cases ZIP per question. It must contain matching files such as `case1.in` and `case1.out`. Select GPT, Gemini, or Claude before running. A ZIP may also contain a `main.py` template with a `# YOUR CODE GOES HERE` marker; the app inserts the selected regenerated code at that marker and runs the resulting program for every case. A `main.py` without that marker is treated as a scaffold and ignored; the app runs the selected code directly. Results and run history are separated by version, with downloads for an individual version or all versions.

## Running submitted code

Test execution requires Docker installed and running. The app executes the Regenerated Code, optionally inserted into the ZIP's `main.py` template, in a no-network Docker container with CPU, memory, process, and time limits. The Python image `python:3.12-alpine` must be available locally. Install it with `docker pull python:3.12-alpine` while Docker Desktop and internet access are available. The test runner will not pull images automatically. Without Docker access or the local image, runs are recorded as infrastructure errors and excluded from student test scores.

## Method notes

LLM Scores makes three independent calls for Completeness, Correctness, and Clarity for each Question ID / User ID submission. Each call instructs the model to review GPT, Gemini, and Claude regenerated-code versions separately and compare their interpretations as supporting evidence. The app creates one set of scores per submission, not separate scores per code version; every rating still evaluates the pseudocode. It loads the matching per-question criteria for each dimension from `data/criteria.json`; criteria edited on the LLM Scores page are saved per question in `data/system_data.json` and used on later evaluations. Clarity accepts Clear or Unclear and scores understandability only. Test outcomes are empirical results for Regenerated Code; they do not directly establish the quality of the pseudocode. Unrun tests and infrastructure errors are excluded. Correctness, Completeness, and Clarity are evaluated independently.
