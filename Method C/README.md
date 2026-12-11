# Pseudocode Evaluation System

A Streamlit app for managing pseudocode datasets, collecting two independent human annotations, running test cases, and reviewing test results.

## Run locally

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run app.py
```

The app stores datasets, annotations, test cases, and run history in `data/system_data.json`. Back up this file to preserve your work. A new installation starts with no datasets.

## Dataset format

In **Dataset Management**, enter one Question ID and upload JSON arrays for Original Code, Generated Pseudocode, and Regenerated Code — GPT. Gemini and Claude regenerated-code files are optional. Records are matched by the exact `User ID` string across the files that are uploaded; all records must appear in Original Code, Generated Pseudocode, and GPT. Each record needs a `User ID` and its text field. `Question ID` can be omitted because it is entered in the app, or included if it matches the selected question. Text content may be a string or an array of text lines.

Example `original_code.json`:

```json
[
  {"User ID": "001", "Original Code": "print('hello')"},
  {"User ID": "002", "Original Code": ["x = 1", "print(x)"]}
]
```

The other files use the same `User ID` values with `Pseudocode` (also accepts `Generated Pseudocode`), `Regenerated Code` (also accepts `Pseudocode to Code`), `Regenerated Code — Gemini`, or `Regenerated Code — Claude`. Keep IDs quoted as strings to preserve leading zeros. The app rejects missing or duplicate IDs, unmatched records, invalid JSON, or rows with a different Question ID. Each Question ID is used as the dataset name; additional users can be added as long as their IDs are new.

## Test ZIP format

For each question, upload separate ZIP files for **Non-edge cases** and **Edge cases** in the Test Case page. Each ZIP must contain matching files such as `case1.in` and `case1.out`. Save either ZIP independently, then select which category to run; results and run history are kept separate. After a run, the page shows passed cases, the percentage, and a rating: Poor below 25%, Fair from 25% to below 50%, Good from 50% to below 75%, and Excellent at 75% or above. Infrastructure errors are excluded from scoring. Under **Latest results · All submissions**, choose **All categories**, **Non-edge cases**, or **Edge cases** and download a summary with one row per Question ID and User ID. The summary combines the selected categories and includes counts, percentage, rating, and latest run time. For detailed case results, use the separate all-results download to export individual test case records across all questions and users. A ZIP may also contain a `main.py` template with a `# YOUR CODE GOES HERE` marker; the app inserts each submission's Regenerated Code at that marker and runs it for every case. A `main.py` without that marker is ignored, and Regenerated Code runs directly. ZIP contents are validated before saving.

## Running submitted code

Test execution requires Docker installed and running. In the Test Case page, choose GPT, Gemini, or Claude before running; results and run history are stored and shown separately per code version. Choose the code version separately when downloading summary or detailed results. The app runs the selected Regenerated Code in a no-network Docker container with CPU, memory, process, and time limits. Build the test image once from the project folder while Docker Desktop and internet access are available:

```powershell
docker build -t pseudocode-test-runner:py312-numpy .
```

The image includes NumPy. The test runner does not download or build images automatically. Without Docker access or the local image, runs are recorded as infrastructure errors and excluded from test scores.

## Annotation notes

Annotators rate Correctness, Completeness, and Clarity independently. Test outcomes measure the submitted Regenerated Code and provide empirical evidence; they do not directly establish the quality of its pseudocode. Unrun tests and infrastructure errors are excluded from test scores.
