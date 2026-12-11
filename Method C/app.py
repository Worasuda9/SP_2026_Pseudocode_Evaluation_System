from __future__ import annotations

import asyncio, html, importlib, io, json, re, zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

import runner
runner = importlib.reload(runner)
run_python = runner.run_python
from evaluator import evaluate_submission

DATA_DIR = Path(__file__).parent / "data"
STORE = DATA_DIR / "system_data.json"
LLM_EVALUATIONS_CSV = DATA_DIR / "llm_evaluation_details.csv"
LLM_RESULTS_DIR = DATA_DIR / "results"
VERSIONS = {"GPT": "Regenerated Code", "Gemini": "Regenerated Code - Gemini", "Claude": "Regenerated Code - Claude"}
FIELDS = ["Question ID", "User ID", "Original Code", "Pseudocode", *VERSIONS.values()]
LEVELS = ["Poor", "Fair", "Good", "Excellent"]
CLARITY = ["Unclear", "Clear"]


def get_problem_statement(question_id: str) -> str:
    """Load a bundled question matching a short or qualified question ID."""
    normalized_id = re.sub(r"[^a-z0-9]+", "_", str(question_id).lower()).strip("_")
    question_dir = Path(__file__).parent / "Question"
    try:
        for question_path in question_dir.glob("*.md"):
            normalized_stem = re.sub(r"[^a-z0-9]+", "_", question_path.stem.lower()).strip("_")
            if normalized_id == normalized_stem or normalized_id.endswith(f"_{normalized_stem}"):
                return question_path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return ""
    return ""


def get_teacher_criteria(question_id: str, dimension: str = "Correctness") -> str:
    """Find per-question criteria for a dimension and qualified question ID."""
    criteria_path = DATA_DIR / "criteria.json"
    try:
        criteria = json.loads(criteria_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return ""
    normalized_id = re.sub(r"[^a-z0-9]+", "_", str(question_id).lower()).strip("_")
    items = criteria.items() if isinstance(criteria, dict) else ()
    for key, value in items:
        normalized_key = re.sub(r"[^a-z0-9]+", "_", str(key).lower()).strip("_")
        if normalized_id == normalized_key or normalized_id.endswith(f"_{normalized_key}"):
            if isinstance(value, dict):
                text = value.get(dimension, "")
                return text if isinstance(text, str) else ""
    return ""


def _llm_dimension(result: dict, name: str) -> dict:
    """Read a dimension from either keyed evaluations or the dimensions-list format."""
    detail = result.get(name, {})
    if isinstance(detail, dict) and detail:
        return detail
    rows = result.get("dimensions", [])
    if isinstance(rows, list):
        return next((row for row in rows if isinstance(row, dict) and row.get("name") == name), {})
    return {}


def load_data():
    if STORE.exists():
        try:
            data = json.loads(STORE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return {"datasets": data.get("datasets", {}), "active": data.get("active", ""),
                        "tests": data.get("tests", {}), "annotations": data.get("annotations", {}),
                        "runs": data.get("runs", []),
                        "deleted_run_records": data.get("deleted_run_records", []),
                        "correctness_criteria": data.get("correctness_criteria", {}),
                        "rubric_criteria": data.get("rubric_criteria", {}),
                        "problem_statements": data.get("problem_statements", {}),
                        "llm_evaluations": data.get("llm_evaluations", {})}
        except (OSError, json.JSONDecodeError):
            st.error("Could not read saved data. Check data/system_data.json.")
    return {"datasets": {}, "active": "", "tests": {}, "annotations": {}, "runs": [],
            "deleted_run_records": [], "correctness_criteria": {}, "rubric_criteria": {},
            "problem_statements": {}, "llm_evaluations": {}}


def save():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tmp = STORE.with_suffix(".tmp")
    tmp.write_text(json.dumps(st.session_state.db, ensure_ascii=False), encoding="utf-8")
    tmp.replace(STORE)
    _write_llm_evaluations_csv(st.session_state.db)
    st.session_state["_db_revision"] = _store_revision()


def _llm_evaluations_csv_bytes(db):
    """Build the detailed CSV for download or disk storage."""
    rows = []
    for key, result in db.get("llm_evaluations", {}).items():
        if not isinstance(result, dict):
            continue
        dimensions = result.get("dimensions", [])
        if isinstance(dimensions, list):
            dimension_map = {item.get("name"): item for item in dimensions if isinstance(item, dict)}
        else:
            dimension_map = {}
        dataset = result.get("dataset_id", str(key).split("::", 1)[0])
        cases_used = result.get("test_cases_used", "")
        if not isinstance(cases_used, dict):
            cases_used = result.get("test_cases_used_by_version", cases_used)
        for name in ("Completeness", "Correctness", "Clarity"):
            detail = result.get(name, dimension_map.get(name, {}))
            if not isinstance(detail, dict):
                detail = {}
            rows.append({
                "Dataset": dataset,
                "Question ID": result.get("question_id", ""),
                "User ID": result.get("user_id", ""),
                "Dimension": name,
                "Rating": detail.get("rating", detail.get("score", "")),
                "Reason": detail.get("reason", detail.get("correct", "")) or "",
                "Correct": detail.get("correct", "") or "",
                "Issue": detail.get("issue", "") or "",
                "Hint": detail.get("hint", "") or "",
                "Trace": result.get("trace", ""),
                "Model": result.get("model", ""),
                "Evaluated at": result.get("evaluated_at", ""),
                "Test cases used": json.dumps(cases_used, ensure_ascii=False)
                if isinstance(cases_used, (dict, list)) else cases_used,
            })
    columns = [
        "Dataset", "Question ID", "User ID", "Dimension", "Rating", "Reason",
        "Correct", "Issue", "Hint", "Trace", "Model", "Evaluated at",
        "Test cases used",
    ]
    return pd.DataFrame(rows, columns=columns).to_csv(index=False).encode("utf-8-sig")


def _write_llm_evaluations_csv(db):
    """Atomically update the detailed CSV; return an error string on failure."""
    tmp = LLM_EVALUATIONS_CSV.with_suffix(".tmp")
    content = _llm_evaluations_csv_bytes(db)
    try:
        tmp.write_bytes(content)
    except OSError as exc:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        return f"Could not write temporary file {tmp}: {exc}"
    try:
        tmp.replace(LLM_EVALUATIONS_CSV)
        return ""
    except PermissionError as replace_error:
        # Windows may deny replacement while a viewer has the CSV open, even
        # when direct writes are allowed. Fall back to updating its contents.
        try:
            with LLM_EVALUATIONS_CSV.open("r+b") as csv_file:
                csv_file.seek(0)
                csv_file.write(content)
                csv_file.truncate()
            tmp.unlink(missing_ok=True)
            return ""
        except OSError as write_error:
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass
            return (
                f"Could not replace {LLM_EVALUATIONS_CSV}: {replace_error}; "
                f"direct overwrite also failed: {write_error}"
            )
    except OSError as exc:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        return f"Could not replace {LLM_EVALUATIONS_CSV}: {exc}"


def _save_llm_evaluation_record(record):
    """Append the full evaluation record, including traces, to evaluations.jsonl."""
    LLM_RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    result_file = LLM_RESULTS_DIR / "evaluations.jsonl"
    with result_file.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    return result_file


def _llm_result_history(question_id=None):
    """Read append-only evaluation history, ignoring malformed JSONL lines."""
    records = []
    if not LLM_RESULTS_DIR.is_dir():
        return records
    result_paths = [LLM_RESULTS_DIR / "evaluations.jsonl"]
    # Include the transitional per-question format written by earlier builds.
    result_paths.extend(sorted(LLM_RESULTS_DIR.glob("llm_submission_*.jsonl")))
    for path in result_paths:
        if not path.is_file():
            continue
        try:
            with path.open(encoding="utf-8") as fh:
                for line in fh:
                    try:
                        record = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if isinstance(record, dict) and (
                        question_id is None
                        or str(record.get("problem_id", record.get("question_id"))) == str(question_id)
                    ):
                        records.append(record)
        except OSError:
            continue
    return records


def _store_revision():
    try:
        stat = STORE.stat()
        return stat.st_mtime_ns, stat.st_size
    except OSError:
        return None


def active_rows():
    rows = st.session_state.db["datasets"].get(st.session_state.db["active"], {}).get("rows", [])
    return sorted(rows, key=lambda row: (str(row.get("Question ID", "")), str(row.get("User ID", ""))))


def pair_key(q, u, dataset_id=None):
    dataset_id = dataset_id or st.session_state.db["active"]
    return f"{dataset_id}::{q}::{u}"


def pair_options():
    return [(str(r["Question ID"]), str(r["User ID"])) for r in active_rows()]


def all_submissions():
    db = st.session_state.db
    items = []
    for dataset_id, dataset in db["datasets"].items():
        for row in dataset.get("rows", []):
            items.append((str(row["Question ID"]), str(row["User ID"]), dataset_id, row))
    return sorted(items, key=lambda item: (item[0], item[1], item[2]))


def _as_text(value):
    if isinstance(value, list) and all(isinstance(line, str) for line in value):
        return "\n".join(value)
    if isinstance(value, str):
        return value
    return ""


def _code_field(version):
    return VERSIONS.get(version, VERSIONS["GPT"])


def _version_code(row, version):
    # Existing datasets used Regenerated Code before version selection was added.
    return row.get(_code_field(version), "") or (row.get("Regenerated Code", "") if version == "GPT" else "")


def add_version_code(dataset, question_id, records, field):
    rows = dataset.get("rows", [])
    indexed = {str(row.get("User ID")): row for row in rows if str(row.get("Question ID")) == question_id}
    unknown = sorted(set(records) - set(indexed))
    if unknown:
        raise ValueError("No existing submission for User ID(s): " + ", ".join(unknown))
    for uid, code in records.items():
        indexed[uid][field] = code


def _read_code_json(upload, label, content_aliases, question_id):
    try:
        data = json.loads(upload.getvalue().decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"{label}: could not read valid UTF-8 JSON ({exc}).") from exc
    if isinstance(data, dict):
        data = data.get("records", data.get("submissions", []))
    if not isinstance(data, list):
        raise ValueError(f"{label}: JSON must be an array of records.")
    records, errors, seen = {}, [], set()
    for index, row in enumerate(data, 1):
        if not isinstance(row, dict):
            errors.append(f"{label} row {index}: expected a JSON object."); continue
        normalized = {str(key).strip().lower().replace("_", " "): value for key, value in row.items()}
        raw_uid = normalized.get("user id", normalized.get("userid"))
        if raw_uid is None or isinstance(raw_uid, bool) or not str(raw_uid).strip():
            errors.append(f"{label} row {index}: missing User ID."); continue
        if isinstance(raw_uid, (int, float)):
            errors.append(f"{label} row {index}: User ID must be a quoted string (for example, \"001\")."); continue
        uid = raw_uid.strip()
        row_qid = normalized.get("question id", normalized.get("questionid"))
        if row_qid is not None and str(row_qid).strip() != question_id:
            errors.append(f"{label} row {index}: Question ID {row_qid} does not match selected Question ID {question_id}."); continue
        content = next((normalized[key] for key in content_aliases if key in normalized), None)
        text_value = _as_text(content)
        if not text_value.strip():
            errors.append(f"{label} row {index}: missing code/text content."); continue
        if uid in seen:
            errors.append(f"{label}: duplicate User ID {uid}."); continue
        seen.add(uid)
        records[uid] = text_value
    return records, errors


def parse_dataset_triplet(original_upload, pseudocode_upload, regenerated_upload, question_id):
    files = [original_upload, pseudocode_upload, regenerated_upload]
    labels = ["Original Code", "Pseudocode", "Regenerated Code"]
    aliases = [
        ("original code", "code"),
        ("pseudocode", "generated pseudocode"),
        ("regenerated code", "pseudocode to code", "pseudocode-to-code"),
    ]
    parsed, errors = [], []
    by_file = []
    for upload, label, accepted in zip(files, labels, aliases):
        if not upload.name.lower().endswith(".json"):
            errors.append(f"{label}: upload a .json file.")
            by_file.append({})
            continue
        records, file_errors = _read_code_json(upload, label, accepted, question_id)
        by_file.append(records)
        errors.extend(file_errors)
    id_sets = [set(records) for records in by_file]
    all_ids = set.union(*id_sets) if id_sets else set()
    for uid in sorted(all_ids):
        missing = [label for label, records in zip(labels, by_file) if uid not in records]
        if missing:
            errors.append(f"User ID {uid}: no matching record in {', '.join(missing)}.")
        else:
            parsed.append({"Question ID": question_id, "User ID": uid,
                           "Original Code": by_file[0][uid], "Pseudocode": by_file[1][uid],
                           "Regenerated Code": by_file[2][uid], "Problem Statement": ""})
    return parsed, errors, [len(ids) for ids in id_sets]


def parse_new_dataset(original_upload, pseudocode_upload, version_uploads, question_id):
    files = [(original_upload, "Original Code", ("original code", "code")),
             (pseudocode_upload, "Pseudocode", ("pseudocode", "generated pseudocode"))]
    files.extend((upload, version, (_code_field(version).lower(), "regenerated code",
                                   "pseudocode to code", "pseudocode-to-code", "code"))
                 for version, upload in version_uploads.items() if upload is not None)
    errors, parsed_by_file = [], []
    for upload, label, aliases in files:
        if not upload.name.lower().endswith(".json"):
            errors.append(f"{label}: upload a .json file.")
            parsed_by_file.append({})
            continue
        records, file_errors = _read_code_json(upload, label, aliases, question_id)
        parsed_by_file.append(records)
        errors.extend(file_errors)
    base_ids = set(parsed_by_file[0])
    for index, (_, label, _) in enumerate(files[1:], 1):
        ids = set(parsed_by_file[index])
        if ids != base_ids:
            missing = sorted(base_ids - ids)
            extra = sorted(ids - base_ids)
            detail = []
            if missing: detail.append("missing User ID(s): " + ", ".join(missing))
            if extra: detail.append("unknown User ID(s): " + ", ".join(extra))
            errors.append(f"{label}: User IDs do not match Original Code ({'; '.join(detail)}).")
    rows = []
    if not errors:
        for uid in sorted(base_ids):
            row = {"Question ID": question_id, "User ID": uid, "Original Code": parsed_by_file[0][uid],
                   "Pseudocode": parsed_by_file[1][uid], "Problem Statement": ""}
            for file_index, (upload, label, _) in enumerate(files[2:], 2):
                row[_code_field(label)] = parsed_by_file[file_index][uid]
            rows.append(row)
    return rows, errors, {label: len(records) for (_, label, _), records in zip(files, parsed_by_file)}


def parse_test_zip(upload):
    if not upload.name.lower().endswith(".zip"):
        raise ValueError("Please upload a ZIP file.")
    pairs = {}
    main_source = None
    main_file_found = False
    main_parent = PurePosixPath()
    fixture_files = {}
    try:
        with zipfile.ZipFile(io.BytesIO(upload.getvalue())) as zf:
            entries = zf.infolist()
            if len(entries) > 5000: raise ValueError("ZIP contains too many entries (limit 5,000).")
            main_paths = [PurePosixPath(entry.filename) for entry in entries
                          if PurePosixPath(entry.filename).name.lower() == "main.py"]
            if len(main_paths) > 1:
                raise ValueError("ZIP contains more than one main.py file.")
            if main_paths:
                main_parent = main_paths[0].parent
            total = 0
            for entry in entries:
                path = PurePosixPath(entry.filename)
                mode = (entry.external_attr >> 16) & 0xFFFF
                if path.is_absolute() or ".." in path.parts or "\\" in entry.filename:
                    raise ValueError("ZIP contains an unsafe path.")
                if (mode & 0o170000) == 0o120000: raise ValueError("ZIP symlinks are not allowed.")
                if entry.is_dir(): continue
                total += entry.file_size
                if total > 25 * 1024 * 1024: raise ValueError("Uncompressed ZIP size exceeds 25 MB.")
                if entry.file_size > 5 * 1024 * 1024: raise ValueError("A ZIP entry exceeds 5 MB.")
                if path.name.lower() == "main.py":
                    if main_file_found:
                        raise ValueError("ZIP contains more than one main.py file.")
                    main_file_found = True
                    candidate = zf.read(entry).decode("utf-8", errors="replace")
                    if "# YOUR CODE GOES HERE" in candidate:
                        main_source = candidate
                if path.suffix.lower() in (".in", ".out"):
                    stem = str(path.with_suffix(""))
                    pairs.setdefault(stem, {})[path.suffix.lower()] = normalize_newlines(
                        zf.read(entry).decode("utf-8", errors="replace")
                    )
                elif (path.name.lower() == "input.txt"
                      or any(part.lower() in {"input_files", "inputs", "fixtures", "resources"}
                             for part in path.parts[:-1])):
                    relative_path = path
                    if main_parent.parts and path.parts[:len(main_parent.parts)] == main_parent.parts:
                        relative_path = PurePosixPath(*path.parts[len(main_parent.parts):])
                    if not relative_path.parts:
                        continue
                    relative_name = str(relative_path)
                    if relative_name in fixture_files:
                        raise ValueError(f"ZIP contains duplicate fixture file: {relative_name}")
                    fixture_files[relative_name] = zf.read(entry).decode("utf-8", errors="replace")
    except zipfile.BadZipFile as exc:
        raise ValueError("The uploaded file is not a valid ZIP.") from exc
    invalid = [name for name, pair in pairs.items() if set(pair) != {".in", ".out"}]
    if invalid: raise ValueError(f"Missing .in or .out partner for: {', '.join(invalid[:8])}")
    if not pairs: raise ValueError("No matching .in/.out test pairs found.")
    cases = [{"name": name, "input": pair[".in"], "expected": pair[".out"]} for name, pair in sorted(pairs.items())]
    return cases, main_source, main_file_found and main_source is None, fixture_files


def normalize_newlines(text):
    """Convert Windows and legacy Mac line endings to Unix newlines."""
    return str(text).replace("\r\n", "\n").replace("\r", "\n")


def code_for_test_case(submission_code, main_source):
    if not main_source:
        return submission_code
    marker = "# YOUR CODE GOES HERE"
    if marker not in main_source:
        raise ValueError("main.py must contain '# YOUR CODE GOES HERE' so submitted code can be inserted.")
    return main_source.replace(marker, submission_code, 1)


def run_page():
    db = st.session_state.db
    submissions = all_submissions()
    st.title("Test Case")
    if not submissions:
        st.info("No submissions available. Upload a dataset in Dataset Management to get started."); return
    question_rows = {}
    question_datasets = {}
    for question_id, _, dataset_id, row in submissions:
        question_rows.setdefault(question_id, []).append(row)
        question_datasets.setdefault(question_id, dataset_id)
    questions = sorted(question_rows)
    q = st.selectbox("Question ID", questions)
    version = st.selectbox("Regenerated Code version", list(VERSIONS), key="test_code_version")
    latest_result_rows = []
    for question_id, user_id, dataset_id, _ in submissions:
        matching_runs = [
            run for run in db.get("runs", [])
            if run.get("dataset") == dataset_id
            and str(run.get("question", "")) == question_id
            and str(run.get("user", "")) == user_id
            and run.get("group") == "Test Cases"
            and run.get("version", "GPT") == version
        ]
        if not matching_runs:
            continue
        latest_run = max(matching_runs, key=lambda run: str(run.get("timestamp", "")))
        cases = latest_run.get("cases", [])
        comparable = [case for case in cases if case.get("status") in ("completed", "runtime_error", "timeout")]
        passed = sum(bool(case.get("passed")) for case in comparable)
        latest_result_rows.append({
            "Version": latest_run.get("version", "GPT"),
            "Question ID": question_id,
            "User ID": user_id,
            "Run time": latest_run.get("timestamp", ""),
            "Test set": latest_run.get("test_set", latest_run.get("group", "")),
            "Passed / total": f"{passed}/{len(comparable)}",
            "Pass rate": f"{100 * passed / len(comparable):.1f}%" if comparable else "N/A",
            "Run status": _run_status(cases),
        })
    latest_results_csv = pd.DataFrame(latest_result_rows).to_csv(index=False).encode("utf-8-sig")
    code_field = _code_field(version)
    dsid = question_datasets[q]
    rows = question_rows[q]
    tests_for_q = db["tests"].get(dsid, {}).get(q, {})
    st.subheader("Test Cases ZIP")
    up = st.file_uploader("Upload Test Cases ZIP", type="zip", key=f"zip_test_cases_{q}")
    if up and st.button("Save Test Cases ZIP", key=f"savezip_test_cases_{q}"):
        try:
            cases, main_source, main_file_ignored, fixture_files = parse_test_zip(up)
            saved_tests = {"filename": up.name, "cases": cases, "files": fixture_files}
            if main_source is not None:
                saved_tests["main"] = main_source
            if main_file_ignored:
                saved_tests["main_file_ignored"] = True
            db["tests"].setdefault(dsid, {}).setdefault(q, {})["Test Cases"] = saved_tests
            save()
            if main_source is not None:
                st.success(f"Saved {up.name}: {len(cases)} test pairs, {len(fixture_files)} fixture files, and main.py template.")
            elif main_file_ignored:
                st.success(f"Saved {up.name}: {len(cases)} test pairs and {len(fixture_files)} fixture files. main.py is a scaffold without an insertion marker; Regenerated Code will run directly.")
            else:
                st.success(f"Saved {up.name}: {len(cases)} test pairs and {len(fixture_files)} fixture files.")
            tests_for_q = db["tests"][dsid][q]
        except (ValueError, OSError) as e: st.error(str(e))
    saved = tests_for_q.get("Test Cases")
    st.caption(f"{saved['filename']} · {len(saved['cases'])} pairs · Saved" if saved else "No Test Cases ZIP saved for this question.")
    st.divider()
    question_submissions = [r for r in rows if str(r["Question ID"]) == q]
    submission_choices = [("All", None)] + [(str(r["User ID"]), str(r["User ID"])) for r in question_submissions]
    selected_user = st.selectbox("Submission (User ID)", submission_choices, format_func=lambda choice: choice[0])
    selected_submissions = question_submissions if selected_user[1] is None else [
        row for row in question_submissions if str(row["User ID"]) == selected_user[1]
    ]
    st.caption(f"{len(selected_submissions)} submission(s) selected.")
    group = "Test Cases" if "Test Cases" in tests_for_q else None
    if not group:
        st.info("No Test Cases ZIP saved for this question yet. Upload one above to get started."); return
    test_zip = st.selectbox("Test ZIP to run", [tests_for_q[group]["filename"]])
    code_description = f"{code_field} inserted into ZIP main.py" if saved.get("main") else code_field
    if saved.get("main_file_ignored"):
        code_description += " (ZIP main.py scaffold is not executable as a template)"
    st.caption(f"Code under test: {code_description}")
    if st.button("Run Test Cases", type="primary"):
        selected_tests = tests_for_q[group]
        cases = selected_tests["cases"]
        bar = st.progress(0)
        records = []
        total_runs = len(selected_submissions) * len(cases)
        completed_runs = 0
        for submission in selected_submissions:
            record = {"dataset": dsid, "question": q, "user": str(submission["User ID"]), "group": group, "version": version,
                      "test_set": test_zip, "timestamp": datetime.now(timezone.utc).isoformat(), "cases": []}
            for case in cases:
                case_input = normalize_newlines(case["input"])
                expected_output = normalize_newlines(case["expected"])
                try:
                    code = code_for_test_case(_version_code(submission, version), selected_tests.get("main"))
                except ValueError as exc:
                    result = {"status": "runtime_error", "error": str(exc)}
                else:
                    fixture_files = dict(selected_tests.get("files", {}))
                    # Some course ZIPs keep input.txt in input_files/ even though
                    # the submitted program opens it from the working directory.
                    input_fixture = next((content for name, content in fixture_files.items()
                                          if PurePosixPath(name).name.lower() == "input.txt"), None)
                    if input_fixture is not None and "input.txt" not in fixture_files:
                        fixture_files["input.txt"] = input_fixture
                    # Otherwise mirror the .in payload as input.txt for file-based tasks.
                    if "input.txt" not in fixture_files:
                        fixture_files["input.txt"] = case_input
                    result = run_python(code, case_input, files=fixture_files)
                item = {"name": case["name"], "input": case_input, "status": result["status"]}
                if result["status"] == "completed":
                    item.update({"passed": normalize_newlines(result["stdout"]).strip() == expected_output.strip(),
                                 "actual": normalize_newlines(result["stdout"]), "expected": expected_output})
                else:
                    item["error"] = result.get("error", "Execution failed")
                record["cases"].append(item)
                completed_runs += 1
                bar.progress(completed_runs / total_runs)
            records.append(record)
        db["runs"].extend(records); save()
        checked = [case for record in records for case in record["cases"] if case["status"] in ("completed", "runtime_error", "timeout")]
        if checked:
            passed = sum(case.get("passed", False) for case in checked)
            st.success(f"Run finished for {len(records)} submission(s): {passed}/{len(checked)} comparable test cases passed.")
        else:
            st.error("No test results could be verified. The run was saved as an infrastructure error and was not scored.")

    display_runs = []
    if selected_user[1] is None:
        st.subheader("Latest results · All submissions")
        st.download_button(
            "Download summary for all questions (CSV)",
            latest_results_csv,
            file_name=f"all_questions_all_submissions_{version.lower()}_latest_test_summary.csv",
            mime="text/csv",
            disabled=not latest_result_rows,
            help=f"One summary row per Question ID and User ID, using the latest saved {version} test run across every question.",
        )
        latest_runs = []
        for submission in selected_submissions:
            run = next((r for r in reversed(db["runs"]) if r["dataset"] == dsid and r["question"] == q and str(r["user"]) == str(submission["User ID"]) and r["group"] == group and r.get("test_set", group) == test_zip and r.get("version", "GPT") == version), None)
            latest_runs.append((submission, run))
        not_run = [str(submission["User ID"]) for submission, run in latest_runs if run is None]
        if not_run:
            st.info(f"Not run yet for User ID(s): {', '.join(not_run)}")
        summary = []
        for submission, run in latest_runs:
            if run is None: continue
            display_runs.append(run)
            finished = [case for case in run["cases"] if case["status"] in ("completed", "runtime_error", "timeout")]
            passed = sum(case.get("passed", False) for case in finished)
            summary.append({"User ID": submission["User ID"], "Time": run["timestamp"], "Passed / completed": f"{passed}/{len(finished)}",
                            "Status": _run_status(run["cases"])})
        if summary:
            st.dataframe(pd.DataFrame(summary), hide_index=True, use_container_width=True)
    else:
        user_id = selected_user[1]
        run = next((r for r in reversed(db["runs"]) if r["dataset"] == dsid and r["question"] == q and str(r["user"]) == user_id and r["group"] == group and r.get("test_set", group) == test_zip and r.get("version", "GPT") == version), None)
        st.subheader(f"Latest result · User {user_id}")
        if not run: st.info("Not run yet.")
        else:
            display_runs.append(run)
            finished = [c for c in run["cases"] if c["status"] in ("completed", "runtime_error", "timeout")]
            passed = sum(c.get("passed", False) for c in finished)
            if finished: st.write(f"{run['timestamp']} · {passed}/{len(finished)} comparable test cases passed")
            else: st.warning("No test cases produced a verifiable result; infrastructure errors are excluded from scoring.")

    st.subheader("Test Case Results")
    result_rows = []
    for run in display_runs:
        for case in run.get("cases", []):
            status = _case_status(case)
            result_rows.append({"Version": run.get("version", "GPT"), "Question ID": run.get("question", q), "User ID": run.get("user", ""),
                                "Test case": case.get("name", ""), "Input": case.get("input", ""), "Status": status,
                                "Expected output": case.get("expected", ""), "Actual output": case.get("actual", ""),
                                "Error": _short_error(case.get("error", ""))})
    if result_rows:
        columns = list(result_rows[0])
        headings = "".join(f"<th>{html.escape(str(column))}</th>" for column in columns)
        body = "".join(
            "<tr>" + "".join(f"<td>{html.escape(str(row.get(column, '')))}</td>" for column in columns) + "</tr>"
            for row in result_rows
        )
        components.html(f"""
            <style>
              * {{ box-sizing: border-box; }}
              .results-scroll {{ height: 420px; width: 100%; overflow-x: scroll; overflow-y: auto;
                scrollbar-width: auto; scrollbar-color: #8993a4 #e9edf3; border: 1px solid #d9dee7;
                border-radius: 8px; background: white; }}
              .results-scroll::-webkit-scrollbar {{ width: 12px; height: 16px; }}
              .results-scroll::-webkit-scrollbar-track {{ background: #e9edf3; border-radius: 8px; }}
              .results-scroll::-webkit-scrollbar-thumb {{ background: #8993a4; border: 3px solid #e9edf3; border-radius: 8px; }}
              table {{ border-collapse: collapse; table-layout: fixed; width: 1920px; color: #242936;
                font: 14px/1.45 sans-serif; }}
              th, td {{ border-bottom: 1px solid #e5e8ee; border-right: 1px solid #e5e8ee;
                padding: 9px 11px; text-align: left; vertical-align: top; white-space: pre-wrap;
                overflow-wrap: anywhere; }}
              th {{ position: sticky; top: 0; z-index: 1; background: #f4f6f9; font-weight: 600; }}
              th:nth-child(1), td:nth-child(1) {{ width: 180px; }}
              th:nth-child(2), td:nth-child(2) {{ width: 110px; }}
              th:nth-child(3), td:nth-child(3) {{ width: 250px; }}
              th:nth-child(4), td:nth-child(4) {{ width: 300px; }}
              th:nth-child(5), td:nth-child(5) {{ width: 140px; }}
              th:nth-child(6), td:nth-child(6) {{ width: 300px; }}
              th:nth-child(7), td:nth-child(7) {{ width: 300px; }}
              th:nth-child(8), td:nth-child(8) {{ width: 340px; }}
            </style>
            <div class="results-scroll"><table><thead><tr>{headings}</tr></thead><tbody>{body}</tbody></table></div>
        """, height=440, scrolling=False)
        st.caption("Drag the horizontal scrollbar below the table to move left and right.")
        csv_data = pd.DataFrame(result_rows).to_csv(index=False).encode("utf-8-sig")
        download_user = "all" if selected_user[1] is None else selected_user[1]
        export_version = st.selectbox("Download version", [*VERSIONS, "All versions"], key=f"results_export_{q}")
        if export_version == "All versions":
            export_runs = []
            target_users = {str(row["User ID"]) for row in selected_submissions}
            for export_v in VERSIONS:
                for uid in target_users:
                    latest = next((r for r in reversed(db["runs"]) if r.get("dataset") == dsid and r.get("question") == q
                                   and str(r.get("user")) == uid and r.get("group") == group
                                   and r.get("test_set", group) == test_zip and r.get("version", "GPT") == export_v), None)
                    if latest: export_runs.append(latest)
            export_rows = []
            for run in export_runs:
                for case in run.get("cases", []):
                    export_rows.append({"Version": run.get("version", "GPT"), "Question ID": q, "User ID": run.get("user", ""),
                                        "Test case": case.get("name", ""), "Input": case.get("input", ""), "Status": _case_status(case),
                                        "Expected output": case.get("expected", ""), "Actual output": case.get("actual", ""),
                                        "Error": _short_error(case.get("error", ""))})
        else:
            export_rows = [row for row in result_rows if row["Version"] == export_version]
        csv_data = pd.DataFrame(export_rows).to_csv(index=False).encode("utf-8-sig")
        st.download_button("Download Test Case Results CSV", csv_data,
                           file_name=f"{q}_{download_user}_{export_version.lower().replace(' ', '_')}_test_case_results.csv", mime="text/csv")
    else:
        st.info("No run results to display yet.")

    st.subheader("Run History")
    history_all = [r for r in db["runs"] if r.get("dataset") == dsid and str(r.get("question")) == q and r.get("group") == group]
    history = [r for r in history_all if r.get("version", "GPT") == version]
    history.sort(key=lambda r: r.get("timestamp", ""), reverse=True)
    if not history:
        st.info("No runs recorded for this Question ID yet.")
    else:
        history_summary = []
        for record in history:
            finished_cases = [case for case in record.get("cases", []) if case.get("status") in ("completed", "runtime_error", "timeout")]
            passed_cases = sum(case.get("passed", False) for case in finished_cases)
            history_summary.append({"Time": record.get("timestamp", "Unknown"), "Question ID": record.get("question", q),
                                    "Version": record.get("version", "GPT"), "Test set": record.get("test_set", group), "User ID": record.get("user", "Unknown"),
                                    "Passed / completed": f"{passed_cases}/{len(finished_cases)}"})
        st.dataframe(pd.DataFrame(history_summary), hide_index=True, use_container_width=True)
        summary_version = st.selectbox("Summary download version", [*VERSIONS, "All versions"], key=f"summary_export_{q}")
        all_summary = []
        for record in history_all:
            finished = [case for case in record.get("cases", []) if case.get("status") in ("completed", "runtime_error", "timeout")]
            passed = sum(case.get("passed", False) for case in finished)
            all_summary.append({"Version": record.get("version", "GPT"), "Time": record.get("timestamp", "Unknown"),
                                "Question ID": record.get("question", q), "Test set": record.get("test_set", group),
                                "User ID": record.get("user", "Unknown"), "Passed / completed": f"{passed}/{len(finished)}"})
        summary_export = all_summary if summary_version == "All versions" else [row for row in all_summary if row["Version"] == summary_version]
        st.download_button("Download Test Summary CSV", pd.DataFrame(summary_export).to_csv(index=False).encode("utf-8-sig"),
                           file_name=f"{q}_{summary_version.lower().replace(' ', '_')}_test_summary.csv", mime="text/csv")
        for record in history:
            title = f"{record.get('timestamp', 'Unknown time')} · User {record.get('user', 'Unknown')} · {record.get('test_set', group)}"
            with st.expander(title):
                for case in record.get("cases", []):
                    status = _case_status(case)
                    if case.get("status") == "completed":
                        st.markdown(f"**{case.get('name', 'Test case')} — {status}**")
                        st.code(f"Expected output:\n{case.get('expected', '')}\n\nActual output:\n{case.get('actual', '')}")
                    else:
                        st.markdown(f"**{case.get('name', 'Test case')} — {status}**")
                        if case.get("error"): st.error(_short_error(case["error"]))


def _case_status(case):
    if case.get("status") == "completed":
        return "Passed" if case.get("passed") else "Failed"
    if case.get("status") in ("runtime_error", "timeout"):
        return "Failed"
    if case.get("status") == "infrastructure_error":
        return "Infrastructure error"
    return "Execution error"


def _short_error(message):
    if not message:
        return ""
    text = str(message).strip()
    unpack = re.search(r"not enough values to unpack \(expected (\d+), got (\d+)\)", text, re.IGNORECASE)
    if unpack:
        return f"Input mismatch: expected {unpack.group(1)} values, received {unpack.group(2)}."
    if "student code exceeded" in text.lower() or "execution exceeded" in text.lower():
        return "Time limit exceeded."
    error_lines = [line.strip() for line in text.splitlines() if re.match(r"^[\w.]+(?:Error|Exception):", line.strip())]
    return (error_lines[-1] if error_lines else text.splitlines()[-1])[:240]


def _run_status(cases):
    comparable = [case for case in cases if case.get("status") in ("completed", "runtime_error", "timeout")]
    if not comparable:
        return "Infrastructure error"
    if any(_case_status(case) == "Failed" for case in comparable):
        return "Failed"
    return "Passed"


def _test_category(score):
    if score < 25:
        return "Poor"
    if score < 50:
        return "Fair"
    if score < 75:
        return "Good"
    return "Excellent"


def completeness_comparison_rows(db, q_filter="All", user_filter="All"):
    latest = {}
    for run in db.get("runs", []):
        if run.get("group") != "Test Cases":
            continue
        key = (run.get("dataset"), str(run.get("question", "")), str(run.get("user", "")))
        if key not in latest or str(run.get("timestamp", "")) >= str(latest[key].get("timestamp", "")):
            latest[key] = run

    rows = []
    for question_id, user_id, dataset_id, _ in all_submissions():
        if q_filter != "All" and question_id != q_filter:
            continue
        if user_filter != "All" and user_id != user_filter:
            continue

        run = latest.get((dataset_id, question_id, user_id))
        comparable = [case for case in run.get("cases", []) if case.get("status") in ("completed", "runtime_error", "timeout")] if run else []
        passed = sum(bool(case.get("passed")) for case in comparable)
        if comparable:
            percentage = 100 * passed / len(comparable)
            category = _test_category(percentage)
            test_score = f"{passed}/{len(comparable)} ({percentage:.1f}%)"
        else:
            percentage = None
            category = "Not run" if run is None else "No verifiable result"
            test_score = "Not run" if run is None else "No verifiable result"

        annotation = db.get("annotations", {}).get(pair_key(question_id, user_id, dataset_id), {})
        llm = db.get("llm_evaluations", {}).get(pair_key(question_id, user_id, dataset_id), {})
        llm_correctness = _llm_dimension(llm, "Correctness") if isinstance(llm, dict) else {}
        row = {"Question ID": question_id, "User ID": user_id,
               "Test score": test_score, "Completeness (test cases)": category if percentage is not None else "Not rated",
               "LLM Correctness": llm_correctness.get("rating", llm_correctness.get("score", "Not scored")),
               "LLM Correctness reason": llm_correctness.get("reason", llm_correctness.get("issue", ""))}
        for annotator in ("Annotation 1", "Annotation 2"):
            rating = annotation.get(annotator, {}).get("Completeness", "")
            row[f"{annotator} Completeness"] = rating or "Not scored"
            row[f"{annotator} level difference"] = (
                abs(LEVELS.index(category) - LEVELS.index(rating))
                if percentage is not None and rating in LEVELS else ""
            )
            row[f"{annotator} Correctness"] = annotation.get(annotator, {}).get("Correctness", "") or "Not scored"
        rows.append(row)
    return rows


def cohen_kappa(pairs, weighted=False):
    """Cohen's kappa, optionally using linear weights for ordered ratings."""
    valid = [(a, b) for a, b in pairs if a in LEVELS and b in LEVELS]
    n = len(valid)
    if n == 0:
        return None, 0
    size = len(LEVELS)
    observed = [[0] * size for _ in range(size)]
    for a, b in valid:
        observed[LEVELS.index(a)][LEVELS.index(b)] += 1
    actual_a = [sum(observed[i]) for i in range(size)]
    actual_b = [sum(observed[i][j] for i in range(size)) for j in range(size)]
    weight = lambda i, j: 1 - abs(i - j) / (size - 1) if weighted else float(i == j)
    observed_agreement = sum(observed[i][j] / n * weight(i, j)
                             for i in range(size) for j in range(size))
    expected_agreement = sum((actual_a[i] / n) * (actual_b[j] / n) * weight(i, j)
                             for i in range(size) for j in range(size))
    if expected_agreement == 1:
        return None, n
    return (observed_agreement - expected_agreement) / (1 - expected_agreement), n


def agreement_summary(rows, metric):
    if metric == "Completeness":
        model_field, rater_field = "Completeness (test cases)", "Completeness"
    else:
        model_field, rater_field = "LLM Correctness", "Correctness"
    summaries = []
    question_ids = sorted({row["Question ID"] for row in rows})
    for question_id in [*question_ids, "All questions"]:
        scoped = rows if question_id == "All questions" else [r for r in rows if r["Question ID"] == question_id]
        for annotator in ("Annotation 1", "Annotation 2"):
            pairs = [(r.get(model_field), r.get(f"{annotator} {rater_field}")) for r in scoped]
            kappa, n = cohen_kappa(pairs)
            weighted, _ = cohen_kappa(pairs, weighted=True)
            summaries.append({"Question ID": question_id, "Dimension": metric,
                              "Compared with": annotator, "Cohen's kappa": kappa,
                              "Linear weighted kappa": weighted,
                              "Paired submissions": n})
    return summaries


def _latest_test_context(db, question_id, user_id, dataset_id):
    candidates = [run for run in db.get("runs", [])
                  if run.get("dataset") == dataset_id
                  and str(run.get("question", "")) == str(question_id)
                  and str(run.get("user", "")) == str(user_id)
                  and run.get("group") == "Test Cases"]
    if not candidates:
        return [], None
    latest = max(candidates, key=lambda run: str(run.get("timestamp", "")))
    cases = [case for case in latest.get("cases", [])
             if case.get("status") in ("completed", "runtime_error", "timeout")]
    return cases, latest


def _test_results_by_version(db, question_id, user_id, dataset_id):
    """Collect the latest saved test run for each generated-code version."""
    candidates = [
        run for run in db.get("runs", [])
        if run.get("dataset") == dataset_id
        and str(run.get("question", "")) == str(question_id)
        and str(run.get("user", "")) == str(user_id)
        and run.get("group") == "Test Cases"
    ]
    results = {}
    for version in VERSIONS:
        version_runs = [run for run in candidates if run.get("version", "GPT") == version]
        latest = max(version_runs, key=lambda run: str(run.get("timestamp", ""))) if version_runs else None
        results[version] = {
            "status": "available" if latest else "not_run",
            "test_set": latest.get("test_set", latest.get("group", "")) if latest else "",
            "timestamp": latest.get("timestamp", "") if latest else "",
            "cases": [
                {
                    key: case.get(key)
                    for key in ("name", "input", "status", "passed", "expected", "actual", "error")
                    if case.get(key) is not None
                }
                for case in (latest.get("cases", []) if latest else [])
                if case.get("status") in ("completed", "runtime_error", "timeout")
            ],
        }
    return results


def _openai_chat_call(api_key, model):
    def call(system_prompt, user_prompt):
        payload = json.dumps({
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "response_format": {"type": "json_object"},
        }).encode("utf-8")
        request = Request(
            "https://api.openai.com/v1/chat/completions", data=payload,
            headers={"Authorization": f"Bearer {api_key}",
                     "Content-Type": "application/json"}, method="POST")
        try:
            with urlopen(request, timeout=90) as response:
                result = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:1200]
            raise RuntimeError(f"OpenAI API returned HTTP {exc.code}: {detail}") from exc
        except (URLError, TimeoutError) as exc:
            raise RuntimeError(f"Could not reach the OpenAI API: {exc}") from exc
        try:
            return result["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise RuntimeError("OpenAI API response did not include a message.") from exc
    return call


def llm_scores_page():
    db = st.session_state.db
    st.title("LLM Scores")
    st.caption("Score Completeness, Correctness, and Clarity with separate prompts, then review saved ratings and evidence.")
    st.info("Each evaluation uses the selected Question ID's criteria and dimension prompt as the scoring basis. The latest GPT, Gemini, and Claude test runs are included as supporting context only for rubric-covered operations explicitly described in the pseudocode. Translation-only bugs are not pseudocode errors.")
    submissions = all_submissions()
    if not submissions:
        st.info("No submissions available. Upload a dataset first.")
        return

    qids = sorted({qid for qid, _, _, _ in submissions})
    qid = st.selectbox("Question ID", qids, key="llm_question_id")
    matching = [(uid, dsid, row) for this_qid, uid, dsid, row in submissions if this_qid == qid]
    user_options = sorted({uid for uid, _, _ in matching})
    selected_uid = st.selectbox("User ID", ["All users", *user_options], key="llm_user_id")
    submission_by_user = {}
    for user, dataset, row in matching:
        submission_by_user.setdefault(user, (dataset, row))
    selected_users = user_options if selected_uid == "All users" else [selected_uid]
    selected_entries = [
        (user, *submission_by_user[user]) for user in selected_users
    ]
    st.caption(f"{len(selected_entries)} submission(s) selected; evaluation uses three LLM calls per user.")
    dataset_id, submission = selected_entries[0][1], selected_entries[0][2]

    st.subheader("Evaluation inputs")
    problem_key = str(qid)
    saved_rubrics = db.setdefault("rubric_criteria", {}).get(problem_key, {})
    completeness_criteria = saved_rubrics.get("Completeness", get_teacher_criteria(qid, "Completeness"))
    correctness_criteria = saved_rubrics.get(
        "Correctness", db.setdefault("correctness_criteria", {}).get(
            problem_key, get_teacher_criteria(qid, "Correctness")
        )
    )
    clarity_criteria = saved_rubrics.get("Clarity", get_teacher_criteria(qid, "Clarity"))
    problem = (db.setdefault("problem_statements", {}).get(problem_key)
               or submission.get("Problem Statement", "")
               or get_problem_statement(qid))
    problem = st.text_area("Problem statement", value=problem, height=120, key=f"llm_problem_{qid}")
    criteria_cols = st.columns(3)
    completeness_criteria = criteria_cols[0].text_area(
        "Completeness criteria", value=completeness_criteria, height=180,
        key=f"llm_completeness_criteria_{qid}",
        help="These criteria are sent only to the Completeness prompt.",
    )
    correctness_criteria = criteria_cols[1].text_area(
        "Correctness criteria", value=correctness_criteria, height=180,
        key=f"llm_correctness_criteria_{qid}",
        help="These criteria are sent only to the Correctness prompt.",
    )
    clarity_criteria = criteria_cols[2].text_area(
        "Clarity criteria", value=clarity_criteria, height=180,
        key=f"llm_clarity_criteria_{qid}",
        help="These criteria are sent only to the Clarity prompt.",
    )
    save_col, _ = st.columns([1, 4])
    if save_col.button("Save problem and criteria", key=f"save_llm_inputs_{qid}"):
        db["problem_statements"][problem_key] = problem
        db["correctness_criteria"][problem_key] = correctness_criteria
        db["rubric_criteria"][problem_key] = {
            "Completeness": completeness_criteria,
            "Correctness": correctness_criteria,
            "Clarity": clarity_criteria,
        }
        save()
        st.success("Problem statement and criteria saved.")

    if selected_uid == "All users":
        test_summaries = []
        for user, user_dataset, _ in selected_entries:
            version_results = _test_results_by_version(db, qid, user, user_dataset)
            summary = {"User ID": user}
            for version, run_result in version_results.items():
                cases = run_result["cases"]
                passed = sum(bool(case.get("passed")) for case in cases)
                summary[f"{version} passed"] = f"{passed}/{len(cases)}" if cases else "Not run"
            test_summaries.append(summary)
        st.caption("Latest saved test run for each generated-code version:")
        st.dataframe(pd.DataFrame(test_summaries), hide_index=True, use_container_width=True)
    else:
        version_results = _test_results_by_version(db, qid, selected_uid, dataset_id)
        if any(run["status"] == "available" for run in version_results.values()):
            with st.expander("Review latest saved test runs by version"):
                st.json(version_results)
        else:
            st.warning("No saved test runs were found for this submission. Run tests for each code version to provide evidence to the evaluator.")

    with st.expander("OpenAI API settings"):
        api_key = st.text_input("OpenAI API key", type="password", key="openai_api_key")
        model = st.text_input(
            "Model ID", value="gpt-5.6-luna", key="openai_model",
            placeholder="OpenAI model ID",
            help="Enter the model ID available to your OpenAI API account.",
        )
        st.caption("The API key stays in this browser session and is not written to system_data.json.")

    if st.button("Evaluate with LLM", type="primary", disabled=not api_key or not model.strip()):
        progress = st.progress(0)
        completed_users = []
        failed_users = []
        for index, (user, user_dataset, user_submission) in enumerate(selected_entries, 1):
            test_results_by_version = _test_results_by_version(db, qid, user, user_dataset)
            test_context = json.dumps(test_results_by_version, ensure_ascii=False, indent=2)
            code_versions = {
                version: user_submission.get(field, "")
                for version, field in VERSIONS.items()
            }
            evaluation_key = pair_key(qid, user, user_dataset)
            try:
                scores = asyncio.run(evaluate_submission(
                    problem_statement=problem,
                    pseudocode=user_submission.get("Pseudocode", ""),
                    generated_code=code_versions,
                    criteria={
                        "Completeness": completeness_criteria,
                        "Correctness": correctness_criteria,
                        "Clarity": clarity_criteria,
                    },
                    call_evaluation=_openai_chat_call(api_key, model.strip()),
                    test_case_results=test_context,
                ))
                retry_attempted = scores.pop("retry_attempted", False)
                scores.update({"dataset_id": user_dataset, "question_id": qid, "user_id": user, "model": model.strip(),
                               "evaluated_at": datetime.now(timezone.utc).isoformat(),
                               "test_cases_used": {
                                   version: len(run["cases"])
                                   for version, run in test_results_by_version.items()
                               },
                               "test_cases_used_by_version": {
                                   version: len(run["cases"])
                                   for version, run in test_results_by_version.items()
                               }})
                result_record = {
                    "problem_id": qid,
                    "submission_id": f"{user_dataset}_{user}_{scores['evaluated_at']}",
                    "problem_statement": problem,
                    "rubric": {
                        "dimensions": [
                            {
                                "name": name,
                                "description": criteria_text,
                                "sub_criteria": [criteria_text] if criteria_text else [],
                            }
                            for name, criteria_text in (
                                ("Completeness", completeness_criteria),
                                ("Correctness", correctness_criteria),
                                ("Clarity", clarity_criteria),
                            )
                        ]
                    },
                    "student_pseudocode": user_submission.get("Pseudocode", ""),
                    "student_pseudocode_lines": user_submission.get("Pseudocode", "").splitlines(),
                    "user_id": user,
                    "reference_student_id": None,
                    "evaluator_provider": "OpenAI",
                    "evaluator_model": model.strip(),
                    "evaluator_thinking": None,
                    "evaluation_result": scores,
                    "validation_result": {
                        "passed": True,
                        "message": "All dimension responses passed schema validation.",
                    },
                    "retry_attempted": retry_attempted,
                    "timestamp": scores["evaluated_at"],
                }
                _save_llm_evaluation_record(result_record)
                db.setdefault("llm_evaluations", {})[evaluation_key] = scores
                db["problem_statements"][problem_key] = problem
                db["correctness_criteria"][problem_key] = correctness_criteria
                db["rubric_criteria"][problem_key] = {
                    "Completeness": completeness_criteria,
                    "Correctness": correctness_criteria,
                    "Clarity": clarity_criteria,
                }
                save()
                completed_users.append(user)
            except Exception as exc:
                failed_users.append({"User ID": user, "Error": str(exc)})
            progress.progress(index / len(selected_entries))
        if completed_users:
            st.success(f"Saved LLM scores for {len(completed_users)} user(s): {', '.join(completed_users)}.")
        if failed_users:
            st.error(f"Evaluation failed for {len(failed_users)} user(s). Successful scores were saved.")
            st.dataframe(pd.DataFrame(failed_users), hide_index=True, use_container_width=True)

    if selected_uid != "All users":
        saved_score = db.get("llm_evaluations", {}).get(pair_key(qid, selected_uid, dataset_id))
    else:
        saved_score = None
    if saved_score:
        st.subheader(f"Saved scores · {selected_uid}")
        score_cols = st.columns(3)
        for col, dimension in zip(score_cols, ("Completeness", "Correctness", "Clarity")):
            result = _llm_dimension(saved_score, dimension)
            with col:
                st.metric(dimension, result.get("rating", result.get("score", "Not scored")))
                st.write(result.get("reason", result.get("correct", "")) or "")
                if result.get("issue"):
                    st.write(f"Issue: {result['issue']}")
                if result.get("hint"):
                    st.caption(f"Hint: {result['hint']}")
        st.caption(f"Model: {saved_score.get('model', 'Unknown')} · Evaluated: {saved_score.get('evaluated_at', 'Unknown')}")
    else:
        if selected_uid != "All users":
            st.info("This submission has no saved LLM evaluation yet.")

    st.subheader("Saved LLM scores")
    score_rows = []
    trace_items = []
    for this_qid, this_uid, this_dataset, _ in submissions:
        result = db.get("llm_evaluations", {}).get(pair_key(this_qid, this_uid, this_dataset), {})
        if result:
            trace = result.get("trace", "")
            score_rows.append({
                "Question ID": this_qid, "User ID": this_uid,
                "Completeness": _llm_dimension(result, "Completeness").get("rating", _llm_dimension(result, "Completeness").get("score", "Not scored")),
                "Correctness": _llm_dimension(result, "Correctness").get("rating", _llm_dimension(result, "Correctness").get("score", "Not scored")),
                "Clarity": _llm_dimension(result, "Clarity").get("rating", _llm_dimension(result, "Clarity").get("score", "Not scored")),
                "Model": result.get("model", ""), "Evaluated": result.get("evaluated_at", ""),
            })
    # The JSONL history preserves repeated runs that the latest-score map replaces.
    for record in _llm_result_history(qid):
        result = record.get("evaluation_result", {})
        trace = result.get("trace", "") if isinstance(result, dict) else ""
        if trace:
            trace_items.append((
                f"{record.get('problem_id', record.get('question_id', qid))} · User {record.get('user_id', '?')} · "
                f"{record.get('timestamp', result.get('evaluated_at', 'saved run'))} · "
                f"{result.get('dataset_id', '')}",
                trace,
            ))
    if score_rows:
        st.dataframe(pd.DataFrame(score_rows), hide_index=True, use_container_width=True)
        if trace_items:
            with st.expander("View saved evaluation traces"):
                trace_labels = [label for label, _ in trace_items]
                selected_trace_label = st.selectbox(
                    "Evaluation trace", trace_labels, key="saved_llm_trace_choice"
                )
                selected_trace = next(
                    trace for label, trace in trace_items if label == selected_trace_label
                )
                st.text_area(
                    "Saved trace",
                    value=selected_trace,
                    height=360,
                    disabled=True,
                    key="saved_llm_trace_text",
                )
        csv_write_error = _write_llm_evaluations_csv(db)
        if csv_write_error:
            st.warning(f"Could not update data/llm_evaluation_details.csv. Close the CSV if it is open, check that it is writable, then rerun. Latest data is still available to download. Details: {csv_write_error}")
        st.download_button(
            "Download LLM Evaluation Details CSV",
            _llm_evaluations_csv_bytes(db),
            file_name="llm_evaluation_details.csv",
            mime="text/csv",
        )
    else:
        st.info("No saved LLM scores yet.")


def _annotation_widget_key(qid, uid, annotator, metric, dataset_id=None):
    dataset_id = dataset_id or st.session_state.db["active"]
    return f"rating::{dataset_id}::{qid}::{uid}::{annotator}::{metric}"


def save_current_annotations(qid, uid, dataset_id=None):
    db = st.session_state.db
    dataset_id = dataset_id or db["active"]
    key = pair_key(qid, uid, dataset_id)
    saved = db["annotations"].get(key, {})
    changed = []
    complete = []
    for annotator in ("Annotation 1", "Annotation 2"):
        values = {metric: st.session_state.get(_annotation_widget_key(qid, uid, annotator, metric, dataset_id), "")
                  for metric in ("Correctness", "Completeness", "Clarity")}
        valid = values["Correctness"] in LEVELS and values["Completeness"] in LEVELS and values["Clarity"] in CLARITY
        if not valid:
            continue
        complete.append(annotator)
        if saved.get(annotator) != values:
            saved[annotator] = values
            changed.append(annotator)
    if changed:
        db["annotations"][key] = saved
        save()
    return complete, changed


def _move_annotation_submission(offset):
    items = all_submissions()
    if not items:
        return
    current = (st.session_state.get("code_qid", ""), st.session_state.get("code_uid", ""))
    pairs = [(qid, uid) for qid, uid, _, _ in items]
    try:
        index = pairs.index(current)
    except ValueError:
        index = 0
    target = min(max(index + offset, 0), len(items) - 1)
    qid, uid, dataset_id, _ = items[target]
    st.session_state["code_qid"], st.session_state["code_uid"] = qid, uid
    st.session_state["code_dataset_id"] = dataset_id


def _save_and_move_annotation():
    qid, uid = st.session_state.get("code_qid", ""), st.session_state.get("code_uid", "")
    dataset_id = st.session_state.get("code_dataset_id")
    complete, changed = save_current_annotations(qid, uid, dataset_id)
    st.session_state["annotation_notice"] = (
        f"Saved {', '.join(changed)}." if changed else "No changed, complete annotation panels to save."
    )
    if complete:
        _move_annotation_submission(1)


def main():
    st.set_page_config(page_title="Pseudocode Evaluation", page_icon="🧩", layout="wide")
    disk_revision = _store_revision()
    if "db" not in st.session_state or st.session_state.get("_db_revision") != disk_revision:
        st.session_state.db = load_data()
        st.session_state["_db_revision"] = disk_revision
    if st.session_state.get("nav") in ("Home", "Test Annotation", "Score Comparison", "Agreement Analysis", "Help / Methodology", "Completeness Comparison"):
        st.session_state.nav = "Dataset Management"
    db = st.session_state.db
    target_run = {
        "timestamp": "2026-11-15T12:28:33.130763+00:00",
        "question": "itds120-cp1-q1",
        "user": "048",
        "test_set": "itds120-cp1-q1-with-edge-cases.zip",
    }
    target_key = "|".join(target_run.values())
    deleted_records = db.setdefault("deleted_run_records", [])
    if target_key not in deleted_records:
        db["runs"] = [run for run in db["runs"] if not all(
            str(run.get(field, "")) == value for field, value in target_run.items()
        )]
        deleted_records.append(target_key)
        save()
    if db["datasets"] and db["active"] not in db["datasets"]:
        db["active"] = sorted(db["datasets"])[0]
    with st.sidebar:
        st.title("Pseudocode Evaluation")
        page = st.radio("Navigation", ["Dataset Management", "Code Annotation", "Test Case", "LLM Scores"], key="nav")

    rows = active_rows()
    if page == "Dataset Management":
        st.title("Dataset Management")
        st.caption("Upload Original Code, Generated Pseudocode, and one to three regenerated-code JSON files. Records are matched by User ID.")
        question_id = st.text_input("Question ID", key="new_dataset_question_id").strip()
        st.subheader("Original Code")
        original_upload = st.file_uploader("Original Code JSON", type=["json"], key="new_original_json")
        st.subheader("Generated Pseudocode")
        pseudocode_upload = st.file_uploader("Pseudocode JSON", type=["json"], key="new_pseudocode_json")
        st.subheader("Regenerated Code versions")
        new_version_uploads = {}
        for version, field in VERSIONS.items():
            new_version_uploads[version] = st.file_uploader(
                f"Regenerated Code - {version} JSON", type=["json"], key=f"new_regen_{version.lower()}_json"
            )
        new_uploads = [original_upload, pseudocode_upload, *new_version_uploads.values()]
        has_new_versions = any(new_version_uploads.values())
        existing_question_ids = {
            str(row.get("Question ID", ""))
            for saved_dataset in db["datasets"].values()
            for row in saved_dataset.get("rows", [])
        }
        new_errors, new_rows = [], []
        new_ready = bool(question_id and original_upload and pseudocode_upload and has_new_versions)
        if new_ready:
            new_rows, new_errors, new_counts = parse_new_dataset(
                original_upload, pseudocode_upload, new_version_uploads, question_id
            )
            if question_id in existing_question_ids or question_id in db["datasets"]:
                new_errors.append(f"Question ID {question_id} already exists. Use the existing-dataset section below to add code.")
            st.write(f"Matched submissions: {len(new_rows)}")
            for label, count in new_counts.items():
                st.caption(f"{label}: {count} records")
            if new_rows:
                st.dataframe(pd.DataFrame(new_rows), use_container_width=True, hide_index=True)
            if new_errors:
                st.warning("Fix the following issue(s) before importing:")
                for error in new_errors[:30]: st.write(f"- {error}")
        elif question_id or any(new_uploads):
            st.info("For a new dataset, provide a Question ID, Original Code, Pseudocode, and at least one regenerated-code JSON.")
        if st.button("Import Dataset", type="primary", disabled=not new_ready or not new_rows or bool(new_errors), key="import_new_dataset"):
            db["datasets"][question_id] = {
                "rows": new_rows,
                "source_files": [upload.name for upload in new_uploads if upload],
                "question_uploads": {question_id: [upload.name for upload in new_uploads if upload]},
                "created": datetime.now(timezone.utc).isoformat(),
            }
            db["active"] = question_id
            save()
            st.success(f"Imported dataset {question_id}.")

        with st.expander("Add GPT, Gemini, or Claude code to an existing dataset"):
            dataset_ids = sorted(db["datasets"])
            if not dataset_ids:
                st.info("Import a dataset first.")
            else:
                selected_dataset = st.selectbox("Dataset", dataset_ids, key="add_code_dataset")
                selected_dataset_data = db["datasets"][selected_dataset]
                existing_qids = sorted({str(row.get("Question ID", "")) for row in selected_dataset_data.get("rows", []) if row.get("Question ID")})
                if existing_qids:
                    update_qid = st.selectbox("Question ID to update", existing_qids, key=f"add_code_qid_{selected_dataset}")
                    existing_rows = [row for row in selected_dataset_data.get("rows", []) if str(row.get("Question ID")) == update_qid]
                    update_uploads = {}
                    for version, field in VERSIONS.items():
                        update_uploads[version] = st.file_uploader(
                            f"{version} Regenerated Code JSON", type=["json"], key=f"update_{selected_dataset}_{update_qid}_{version.lower()}_json"
                        )
                    additions, update_errors = {}, []
                    known_ids = {str(row.get("User ID")) for row in existing_rows}
                    for version, upload in update_uploads.items():
                        if upload is None:
                            continue
                        records, file_errors = _read_code_json(
                            upload, version,
                            (_code_field(version).lower(), "regenerated code", "pseudocode to code", "pseudocode-to-code", "code"),
                            update_qid,
                        )
                        additions[version] = records
                        update_errors.extend(file_errors)
                        unknown = sorted(set(records) - known_ids)
                        if unknown:
                            update_errors.append(f"{version}: unknown User ID(s) for this dataset: {', '.join(unknown)}.")
                    for version, records in additions.items():
                        st.caption(f"{version}: {len(records)} records matched by User ID")
                    if update_errors:
                        st.warning("Fix the following issue(s) before adding code:")
                        for error in update_errors[:30]: st.write(f"- {error}")
                    if st.button("Add code versions", disabled=not additions or bool(update_errors), key=f"save_added_code_{selected_dataset}_{update_qid}"):
                        for version, records in additions.items():
                            add_version_code(selected_dataset_data, update_qid, records, _code_field(version))
                        uploaded_files = [upload for upload in update_uploads.values() if upload]
                        selected_dataset_data.setdefault("source_files", []).extend(upload.name for upload in uploaded_files)
                        q_uploads = selected_dataset_data.setdefault("question_uploads", {})
                        q_uploads[update_qid] = q_uploads.get(update_qid, []) + [upload.name for upload in uploaded_files]
                        db["active"] = selected_dataset
                        save()
                        st.success(f"Added code to {len(known_ids)} submissions in {update_qid}.")
        st.subheader("Saved datasets")
        if not db["datasets"]: st.info("No datasets saved yet.")
        for dsid, ds in sorted(db["datasets"].items()):
            with st.expander(f"{dsid} · {len(ds['rows'])} submissions"):
                if st.button("Use this dataset", key=f"use_{dsid}"): db["active"] = dsid; save(); st.success("Active dataset updated.")
                questions = sorted({str(r["Question ID"]) for r in ds["rows"]})
                question_uploads = ds.get("question_uploads", {})
                columns = ["Original Code", "Generated Pseudocode", *VERSIONS.values()]
                summary = []
                for qid in questions:
                    uploaded = question_uploads.get(qid, [])
                    qrows = [r for r in ds["rows"] if str(r["Question ID"]) == qid]
                    summary.append({"Question ID": qid,
                                    "Original Code": "Uploaded" if any(r.get("Original Code") for r in qrows) else "—",
                                    "Generated Pseudocode": "Uploaded" if any(r.get("Pseudocode") for r in qrows) else "—",
                                    **{field: "Uploaded" if any(r.get(field) for r in qrows) else "—" for field in VERSIONS.values()},
                                    "Matched submissions": len(qrows),
                                    "Overall status": "Complete" if all(any(r.get(field) for r in qrows) for field in VERSIONS.values()) else "Partial"})
                st.dataframe(pd.DataFrame(summary, columns=["Question ID", *columns, "Matched submissions", "Overall status"]), hide_index=True, use_container_width=True)

    elif page == "Code Annotation":
        st.title("Code Annotation")
        annotation_items = all_submissions()
        if not annotation_items: st.info("No submissions available. Upload a dataset in Dataset Management.")
        else:
            qids = sorted({qid for qid, _, _, _ in annotation_items})
            question_rows = {}
            question_datasets = {}
            for qid, _, dataset_id, row in annotation_items:
                question_rows.setdefault(qid, []).append(row)
                question_datasets.setdefault(qid, dataset_id)
            if st.session_state.get("code_qid") not in qids:
                active_qids = [qid for qid, dataset_id in question_datasets.items() if dataset_id == db["active"]]
                st.session_state.code_qid = active_qids[0] if active_qids else qids[0]
            current_qid = st.session_state.code_qid
            user_ids = sorted(str(row["User ID"]) for row in question_rows[current_qid])
            if st.session_state.get("code_uid") not in user_ids:
                st.session_state.code_uid = user_ids[0]
            nav_q, nav_u, nav_progress = st.columns([1, 1, 0.65])
            selected_qid = nav_q.selectbox("Question ID", qids, key="code_qid")
            dataset_id = question_datasets[selected_qid]
            st.session_state.code_dataset_id = dataset_id
            user_ids = sorted(str(row["User ID"]) for row in question_rows[selected_qid])
            if st.session_state.get("code_uid") not in user_ids:
                st.session_state.code_uid = user_ids[0]
            selected_uid = nav_u.selectbox("User ID", user_ids, key="code_uid")
            pairs = [(qid, uid) for qid, uid, _, _ in annotation_items]
            position = pairs.index((selected_qid, selected_uid))
            nav_progress.caption("Progress")
            nav_progress.write(f"Submission {position + 1} of {len(pairs)}")
            nav_progress.progress((position + 1) / len(pairs))
            sub = next(row for row in question_rows[selected_qid] if str(row["User ID"]) == selected_uid)
            st.divider()

            saved = db["annotations"].get(pair_key(selected_qid, selected_uid, dataset_id), {})
            rater_cols = st.columns(2)
            for annotator, container in zip(("Annotation 1", "Annotation 2"), rater_cols):
                with container:
                    st.subheader(annotator.replace("Annotation", "Annotator"))
                    controls = st.columns(3)
                    for control, metric, choices in zip(controls, ("Correctness", "Completeness", "Clarity"), (LEVELS, LEVELS, CLARITY)):
                        widget_key = _annotation_widget_key(selected_qid, selected_uid, annotator, metric, dataset_id)
                        if widget_key not in st.session_state:
                            st.session_state[widget_key] = saved.get(annotator, {}).get(metric, "Select")
                        with control:
                            st.selectbox(metric, ["Select", *choices], key=widget_key)

            st.divider()
            code_cols = st.columns(5)
            for col, title, field in zip(code_cols, ("Original Code", "Generated Pseudocode", *VERSIONS.values()), ("Original Code", "Pseudocode", *VERSIONS.values())):
                with col:
                    st.markdown(f"**{title}**")
                    st.code(sub.get(field, ""), language="python" if field != "Pseudocode" else None)

            prev_col, save_col, next_col = st.columns(3)
            prev_col.button("Previous", disabled=position == 0, on_click=_move_annotation_submission, args=(-1,), use_container_width=True)
            if save_col.button("Save", use_container_width=True):
                complete, changed = save_current_annotations(selected_qid, selected_uid, dataset_id)
                if changed: st.success(f"Saved {', '.join(changed)}.")
                elif complete: st.info("No changes to save.")
                else: st.warning("Complete all three ratings in at least one annotator panel before saving.")
            next_col.button("Save & Next", type="primary", on_click=_save_and_move_annotation, disabled=position == len(pairs) - 1, use_container_width=True)
            notice = st.session_state.pop("annotation_notice", None)
            if notice: st.info(notice)
            st.caption("Changing a selector or choosing Previous leaves the current ratings unsaved. Only complete, changed annotator panels are saved.")

    elif page == "Test Case": run_page()
    elif page == "LLM Scores": llm_scores_page()

if __name__ == "__main__": main()
