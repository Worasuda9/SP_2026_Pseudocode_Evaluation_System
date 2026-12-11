from __future__ import annotations

import html, importlib, io, json, re, zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

import runner
runner = importlib.reload(runner)
run_python = runner.run_python

DATA_DIR = Path(__file__).parent / "data"
STORE = DATA_DIR / "system_data.json"
CODE_VERSIONS = {
    "GPT": "Regenerated Code",
    "Gemini": "Regenerated Code - Gemini",
    "Claude": "Regenerated Code - Claude",
}
FIELDS = ["Question ID", "User ID", "Original Code", "Pseudocode", *CODE_VERSIONS.values()]
LEVELS = ["Poor", "Fair", "Good", "Excellent"]
CLARITY = ["Unclear", "Clear"]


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
                        "problem_statements": data.get("problem_statements", {}),
                        "llm_evaluations": data.get("llm_evaluations", {})}
        except (OSError, json.JSONDecodeError):
            st.error("Could not read saved data. Check data/system_data.json.")
    return {"datasets": {}, "active": "", "tests": {}, "annotations": {}, "runs": [],
            "deleted_run_records": [], "correctness_criteria": {},
            "problem_statements": {}, "llm_evaluations": {}}


def save():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tmp = STORE.with_suffix(".tmp")
    tmp.write_text(json.dumps(st.session_state.db, ensure_ascii=False), encoding="utf-8")
    tmp.replace(STORE)
    st.session_state["_db_revision"] = _store_revision()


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
        normalized = {re.sub(r"[^a-z0-9]+", " ", str(key).strip().lower()).strip(): value
                      for key, value in row.items()}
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


def parse_dataset_triplet(original_upload, pseudocode_upload, regenerated_uploads, question_id):
    if not isinstance(regenerated_uploads, (list, tuple)):
        regenerated_uploads = [regenerated_uploads]
    files = [original_upload, pseudocode_upload, *regenerated_uploads]
    labels = ["Original Code", "Pseudocode", *CODE_VERSIONS.values()][:len(files)]
    aliases = [
        ("original code", "code"),
        ("pseudocode", "generated pseudocode"),
        ("regenerated code", "pseudocode to code"),
        ("regenerated code gemini", "gemini regenerated code", "regenerated code", "pseudocode to code"),
        ("regenerated code claude", "claude regenerated code", "regenerated code", "pseudocode to code"),
    ]
    parsed, errors = [], []
    by_file = []
    for file_index, (upload, label, accepted) in enumerate(zip(files, labels, aliases)):
        if upload is None and file_index >= 3:
            by_file.append({})
            continue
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
        missing = [label for index, (label, records) in enumerate(zip(labels, by_file))
                   if (index < 3 or files[index] is not None) and uid not in records]
        if missing:
            errors.append(f"User ID {uid}: no matching record in {', '.join(missing)}.")
        else:
            item = {"Question ID": question_id, "User ID": uid,
                    "Original Code": by_file[0][uid], "Pseudocode": by_file[1][uid],
                    "Regenerated Code": by_file[2][uid], "Problem Statement": ""}
            for index, field in enumerate(tuple(CODE_VERSIONS.values())[1:], 3):
                item[field] = by_file[index].get(uid, "") if index < len(by_file) else ""
            parsed.append(item)
    return parsed, errors, [len(ids) for ids in id_sets]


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
    dsid = question_datasets[q]
    rows = question_rows[q]
    tests_for_q = db["tests"].get(dsid, {}).get(q, {})
    # Older saved ZIPs remain available as non-edge tests.
    if "Test Cases" in tests_for_q and "Non-edge cases" not in tests_for_q:
        tests_for_q["Non-edge cases"] = tests_for_q.pop("Test Cases")
        save()
    categories = ("Non-edge cases", "Edge cases")
    st.subheader("Test Case ZIPs")
    upload_cols = st.columns(2)
    for col, category in zip(upload_cols, categories):
        with col:
            st.markdown(f"**{category}**")
            up = st.file_uploader(f"Upload {category} ZIP", type="zip", key=f"zip_{category}_{q}")
            if up and st.button(f"Save {category} ZIP", key=f"savezip_{category}_{q}"):
                try:
                    cases, main_source, main_file_ignored, fixture_files = parse_test_zip(up)
                    saved_tests = {"filename": up.name, "cases": cases, "files": fixture_files}
                    if main_source is not None:
                        saved_tests["main"] = main_source
                    if main_file_ignored:
                        saved_tests["main_file_ignored"] = True
                    db["tests"].setdefault(dsid, {}).setdefault(q, {})[category] = saved_tests
                    save()
                    st.success(f"Saved {up.name}: {len(cases)} test pairs and {len(fixture_files)} fixture files.")
                    tests_for_q = db["tests"][dsid][q]
                except (ValueError, OSError) as e:
                    st.error(str(e))
            saved_category = tests_for_q.get(category)
            if saved_category:
                st.caption(f"{saved_category['filename']} ? {len(saved_category['cases'])} pairs ? Saved")
            else:
                st.caption("No ZIP saved yet.")
    st.divider()
    question_submissions = [r for r in rows if str(r["Question ID"]) == q]
    submission_choices = [("All", None)] + [(str(r["User ID"]), str(r["User ID"])) for r in question_submissions]
    selected_user = st.selectbox("Submission (User ID)", submission_choices, format_func=lambda choice: choice[0])
    selected_submissions = question_submissions if selected_user[1] is None else [
        row for row in question_submissions if str(row["User ID"]) == selected_user[1]
    ]
    st.caption(f"{len(selected_submissions)} submission(s) selected.")
    available_categories = [category for category in categories if category in tests_for_q]
    if not available_categories:
        st.info("Upload a ZIP for Non-edge cases, Edge cases, or both to get started."); return
    group = st.selectbox("Test category to run", available_categories)
    code_version = st.selectbox("Regenerated Code version", list(CODE_VERSIONS))
    code_field = CODE_VERSIONS[code_version]
    version_submissions = [row for row in selected_submissions if str(row.get(code_field, "")).strip()]
    st.caption(f"{len(version_submissions)} submission(s) have {code_version} code available.")
    selected_tests = tests_for_q[group]
    test_zip = selected_tests["filename"]
    code_description = f"{code_version} Regenerated Code inserted into ZIP main.py" if selected_tests.get("main") else f"{code_version} Regenerated Code"
    if selected_tests.get("main_file_ignored"):
        code_description += " (ZIP main.py scaffold is not executable as a template)"
    st.caption(f"Code under test: {code_description}")
    if st.button("Run Test Cases", type="primary", disabled=not version_submissions):
        selected_tests = tests_for_q[group]
        cases = selected_tests["cases"]
        bar = st.progress(0)
        records = []
        total_runs = len(version_submissions) * len(cases)
        completed_runs = 0
        for submission in version_submissions:
            record = {"dataset": dsid, "question": q, "user": str(submission["User ID"]), "group": group,
                      "test_set": test_zip, "code_version": code_version,
                      "timestamp": datetime.now(timezone.utc).isoformat(), "cases": []}
            for case in cases:
                case_input = normalize_newlines(case["input"])
                expected_output = normalize_newlines(case["expected"])
                try:
                    code = code_for_test_case(submission[code_field], selected_tests.get("main"))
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
            percentage = 100 * passed / len(checked)
            rating = _test_category(percentage)
            st.success(f"Run finished for {len(records)} submission(s): {passed}/{len(checked)} comparable test cases passed ({percentage:.1f}%) · {rating}.")
        else:
            st.error("No test results could be verified. The run was saved as an infrastructure error and was not scored.")

    display_runs = []
    if selected_user[1] is None:
        st.subheader("Latest results · All submissions")
        latest_runs = []
        for submission in selected_submissions:
            run = next((r for r in reversed(db["runs"]) if r["dataset"] == dsid and r["question"] == q and str(r["user"]) == str(submission["User ID"]) and r["group"] == group and r.get("test_set", group) == test_zip and r.get("code_version", "GPT") == code_version), None)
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
            percentage = 100 * passed / len(finished) if finished else None
            rating = _test_category(percentage) if percentage is not None else "Not rated"
            summary.append({"User ID": submission["User ID"], "Time": run["timestamp"], "Passed / completed": f"{passed}/{len(finished)}",
                            "Score": f"{percentage:.1f}%" if percentage is not None else "Not rated",
                            "Rating": rating,
                            "Status": _run_status(run["cases"])})
        if summary:
            st.dataframe(pd.DataFrame(summary), hide_index=True, use_container_width=True)
        summary_version = st.selectbox(
            "Code version for summary download",
            [*CODE_VERSIONS, "All versions"],
            key="summary_download_version",
        )
        summary_category = st.selectbox(
            "Categories for summary download",
            ["All categories", "Non-edge cases", "Edge cases"],
            key="summary_download_category",
        )
        summary_groups = ("Non-edge cases", "Edge cases") if summary_category == "All categories" else (summary_category,)
        latest_summary_runs = {}
        for record in db.get("runs", []):
            if record.get("group") not in (*summary_groups, "Test Cases" if "Non-edge cases" in summary_groups else ""):
                continue
            if summary_version != "All versions" and record.get("code_version", "GPT") != summary_version:
                continue
            normalized_group = "Non-edge cases" if record.get("group") == "Test Cases" else record.get("group")
            key = (record.get("dataset"), str(record.get("question", "")),
                   str(record.get("user", "")), normalized_group,
                   record.get("code_version", "GPT") if summary_version == "All versions" else "")
            previous = latest_summary_runs.get(key)
            if previous is None or str(record.get("timestamp", "")) >= str(previous.get("timestamp", "")):
                latest_summary_runs[key] = record

        summary_export = []
        export_versions = list(CODE_VERSIONS) if summary_version == "All versions" else [summary_version]
        for question_id, user, dataset_id, _ in all_submissions():
            for export_version in export_versions:
                selected_runs = [latest_summary_runs.get((dataset_id, question_id, user, category,
                                                          export_version if summary_version == "All versions" else ""))
                                 for category in summary_groups]
                selected_runs = [record for record in selected_runs if record]
                cases = [case for record in selected_runs for case in record.get("cases", [])
                         if case.get("status") in ("completed", "runtime_error", "timeout")]
                passed = sum(bool(case.get("passed")) for case in cases)
                percentage = 100 * passed / len(cases) if cases else None
                summary_export.append({
                    "Question ID": question_id, "User ID": user, "Code version": export_version,
                    "Test categories": summary_category,
                    "Test cases completed": len(cases), "Passed": passed,
                    "Score": f"{percentage:.1f}%" if percentage is not None else "Not run",
                    "Rating": _test_category(percentage) if percentage is not None else "Not rated",
                    "Status": _run_status([case for record in selected_runs for case in record.get("cases", [])]) if selected_runs else "Not run",
                    "Latest run": max((record.get("timestamp", "") for record in selected_runs), default="Not run"),
                })
        summary_csv = pd.DataFrame(summary_export).to_csv(index=False).encode("utf-8-sig")
        summary_suffix = summary_category.lower().replace(" ", "_")
        summary_version_suffix = summary_version.lower().replace(" ", "_")
        st.download_button(
            "Download Summary for All Questions and Users (CSV)", summary_csv,
            file_name=f"all_questions_all_users_{summary_version_suffix}_{summary_suffix}_summary.csv",
            mime="text/csv", key="download_latest_all_summary",
        )
    else:
        user_id = selected_user[1]
        run = next((r for r in reversed(db["runs"]) if r["dataset"] == dsid and r["question"] == q and str(r["user"]) == user_id and r["group"] == group and r.get("test_set", group) == test_zip and r.get("code_version", "GPT") == code_version), None)
        st.subheader(f"Latest result · User {user_id}")
        if not run: st.info("Not run yet.")
        else:
            display_runs.append(run)
            finished = [c for c in run["cases"] if c["status"] in ("completed", "runtime_error", "timeout")]
            passed = sum(c.get("passed", False) for c in finished)
            if finished:
                percentage = 100 * passed / len(finished)
                rating = _test_category(percentage)
                st.write(f"{run['timestamp']} · {passed}/{len(finished)} comparable test cases passed ({percentage:.1f}%) · **{rating}**")
            else: st.warning("No test cases produced a verifiable result; infrastructure errors are excluded from scoring.")

    st.subheader("Test Case Results")
    result_rows = []
    for run in display_runs:
        for case in run.get("cases", []):
            status = _case_status(case)
            result_rows.append({"Question ID": run.get("question", q), "Test category": run.get("group", group),
                                "Code version": run.get("code_version", "GPT"),
                                "User ID": run.get("user", ""),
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
              table {{ border-collapse: collapse; table-layout: fixed; width: 2170px; color: #242936;
                font: 14px/1.45 sans-serif; }}
              th, td {{ border-bottom: 1px solid #e5e8ee; border-right: 1px solid #e5e8ee;
                padding: 9px 11px; text-align: left; vertical-align: top; white-space: pre-wrap;
                overflow-wrap: anywhere; }}
              th {{ position: sticky; top: 0; z-index: 1; background: #f4f6f9; font-weight: 600; }}
              th:nth-child(1), td:nth-child(1) {{ width: 170px; }}
              th:nth-child(2), td:nth-child(2) {{ width: 170px; }}
              th:nth-child(3), td:nth-child(3) {{ width: 100px; }}
              th:nth-child(4), td:nth-child(4) {{ width: 220px; }}
              th:nth-child(5), td:nth-child(5) {{ width: 280px; }}
              th:nth-child(6), td:nth-child(6) {{ width: 130px; }}
              th:nth-child(7), td:nth-child(7) {{ width: 300px; }}
              th:nth-child(8), td:nth-child(8) {{ width: 300px; }}
              th:nth-child(9), td:nth-child(9) {{ width: 500px; }}
            </style>
            <div class="results-scroll"><table><thead><tr>{headings}</tr></thead><tbody>{body}</tbody></table></div>
        """, height=440, scrolling=False)
        st.caption("Drag the horizontal scrollbar below the table to move left and right.")
        csv_data = pd.DataFrame(result_rows).to_csv(index=False).encode("utf-8-sig")
        download_user = "all" if selected_user[1] is None else selected_user[1]
        st.download_button("Download Test Case Results CSV", csv_data,
                           file_name=f"{q}_{group.lower().replace(' ', '_')}_{download_user}_results.csv",
                           mime="text/csv")
    else:
        st.info("No run results to display yet.")

    all_result_rows = []
    for record in db.get("runs", []):
        run_cases = [case for case in record.get("cases", [])
                     if case.get("status") in ("completed", "runtime_error", "timeout")]
        run_passed = sum(bool(case.get("passed")) for case in run_cases)
        run_percentage = 100 * run_passed / len(run_cases) if run_cases else None
        for case in record.get("cases", []):
            all_result_rows.append({
                "Dataset": record.get("dataset", ""),
                "Question ID": record.get("question", ""),
                "Test category": record.get("group", "Test Cases"),
                "Test set": record.get("test_set", ""),
                "User ID": record.get("user", ""),
                "Code version": record.get("code_version", "GPT"),
                "Run time": record.get("timestamp", ""),
                "Test case": case.get("name", ""),
                "Input": case.get("input", ""),
                "Status": _case_status(case),
                "Passed": case.get("passed", ""),
                "Expected output": case.get("expected", ""),
                "Actual output": case.get("actual", ""),
                "Error": _short_error(case.get("error", "")),
                "Run score": f"{run_passed}/{len(run_cases)}" if run_cases else "Not rated",
                "Run percentage": f"{run_percentage:.1f}%" if run_percentage is not None else "Not rated",
                "Run rating": _test_category(run_percentage) if run_percentage is not None else "Not rated",
            })
    if all_result_rows:
        download_version = st.selectbox(
            "Code version for all-results download",
            [*CODE_VERSIONS, "All versions"],
            key="all_results_download_version",
        )
        download_category = st.selectbox(
            "Test category for all-results download",
            ["All categories", "Non-edge cases", "Edge cases"],
            key="all_results_download_category",
        )
        filtered_rows = [row for row in all_result_rows
                         if (download_version == "All versions" or row["Code version"] == download_version)
                         and (download_category == "All categories"
                         or row["Test category"] == download_category
                         or (download_category == "Non-edge cases" and row["Test category"] == "Test Cases"))]
        all_csv = pd.DataFrame(filtered_rows).to_csv(index=False).encode("utf-8-sig")
        download_suffix = download_category.lower().replace(" ", "_")
        download_version_suffix = download_version.lower().replace(" ", "_")
        st.download_button(
            f"Download All {download_version} {download_category} Results (All Questions and Users)", all_csv,
            file_name=f"all_questions_all_users_{download_version_suffix}_{download_suffix}_test_case_results.csv",
            mime="text/csv", key="download_all_test_case_results",
        )
    else:
        st.info("No test case runs are available to download yet.")

    st.subheader("Run History")
    history = [r for r in db["runs"] if r.get("dataset") == dsid and str(r.get("question")) == q and r.get("group") == group and r.get("code_version", "GPT") == code_version]
    history.sort(key=lambda r: r.get("timestamp", ""), reverse=True)
    if not history:
        st.info("No runs recorded for this Question ID yet.")
    else:
        history_summary = []
        for record in history:
            finished_cases = [case for case in record.get("cases", []) if case.get("status") in ("completed", "runtime_error", "timeout")]
            passed_cases = sum(case.get("passed", False) for case in finished_cases)
            history_summary.append({"Time": record.get("timestamp", "Unknown"), "Question ID": record.get("question", q),
                                    "Code version": record.get("code_version", "GPT"),
                                    "Test set": record.get("test_set", group), "User ID": record.get("user", "Unknown"),
                                    "Passed / completed": f"{passed_cases}/{len(finished_cases)}"})
        st.dataframe(pd.DataFrame(history_summary), hide_index=True, use_container_width=True)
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
    if not text:
        return ""
    unpack = re.search(r"not enough values to unpack \(expected (\d+), got (\d+)\)", text, re.IGNORECASE)
    if unpack:
        return f"Input mismatch: expected {unpack.group(1)} values, received {unpack.group(2)}."
    if "student code exceeded" in text.lower() or "execution exceeded" in text.lower():
        return "Time limit exceeded."
    error_lines = [line.strip() for line in text.splitlines() if re.match(r"^[\w.]+(?:Error|Exception):", line.strip())]
    lines = text.splitlines()
    return (error_lines[-1] if error_lines else lines[-1] if lines else text)[:240]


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
        if run.get("group") not in ("Test Cases", "Non-edge cases", "Edge cases"):
            continue
        key = (run.get("dataset"), str(run.get("question", "")),
               str(run.get("user", "")), run.get("group", "Test Cases"))
        if key not in latest or str(run.get("timestamp", "")) >= str(latest[key].get("timestamp", "")):
            latest[key] = run

    rows = []
    for question_id, user_id, dataset_id, _ in all_submissions():
        if q_filter != "All" and question_id != q_filter:
            continue
        if user_filter != "All" and user_id != user_filter:
            continue

        runs = [latest.get((dataset_id, question_id, user_id, group))
                for group in ("Test Cases", "Non-edge cases", "Edge cases")]
        runs = [run for run in runs if run]
        comparable = [case for run in runs for case in run.get("cases", [])
                      if case.get("status") in ("completed", "runtime_error", "timeout")]
        passed = sum(bool(case.get("passed")) for case in comparable)
        if comparable:
            percentage = 100 * passed / len(comparable)
            category = _test_category(percentage)
            test_score = f"{passed}/{len(comparable)} ({percentage:.1f}%)"
        else:
            percentage = None
            category = "Not run" if not runs else "No verifiable result"
            test_score = "Not run" if not runs else "No verifiable result"

        annotation = db.get("annotations", {}).get(pair_key(question_id, user_id, dataset_id), {})
        row = {"Question ID": question_id, "User ID": user_id,
               "Test score": test_score, "Completeness (test cases)": category if percentage is not None else "Not rated"}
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
        model_field, rater_field = "Correctness", "Correctness"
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
        page = st.radio("Navigation", ["Dataset Management", "Code Annotation", "Test Case"], key="nav")

    rows = active_rows()
    if page == "Dataset Management":
        st.title("Dataset Management")
        st.caption("Upload Original Code, Generated Pseudocode, and one to three regenerated-code JSON files. Records are matched by User ID.")
        question_id = st.text_input("Question ID", help="The Question ID identifies the saved dataset. Additional records for this question can be added with new User IDs.").strip()
        st.subheader("Original Code")
        original_upload = st.file_uploader("Original Code JSON", type=["json"], key="original_json")
        st.subheader("Generated Pseudocode")
        pseudocode_upload = st.file_uploader("Pseudocode JSON", type=["json"], key="pseudocode_json")
        st.subheader("Regenerated Code versions")
        regenerated_uploads = [st.file_uploader(f"Regenerated Code - {version} JSON", type=["json"],
                               key=f"regenerated_{version.lower()}_json") for version in CODE_VERSIONS]
        uploads = (original_upload, pseudocode_upload, *regenerated_uploads)
        required_uploads = (original_upload, pseudocode_upload, regenerated_uploads[0])
        if all(required_uploads) and question_id:
            try:
                parsed, errors, counts = parse_dataset_triplet(original_upload, pseudocode_upload, regenerated_uploads, question_id)
                st.write(f"Matched submissions · {len(parsed)} · Original {counts[0]} · Pseudocode {counts[1]} · " +
                         " · ".join(f"{version} {counts[index + 2]}" for index, version in enumerate(CODE_VERSIONS)))
                if parsed: st.dataframe(pd.DataFrame(parsed), use_container_width=True, hide_index=True)
                if errors:
                    st.warning(f"{len(errors)} issue(s) found. Fix these before saving; incomplete data will not be imported.")
                    for error in errors[:30]: st.write(f"- {error}")
                if st.button("Save Dataset", type="primary", disabled=not parsed or bool(errors) or not question_id):
                    dataset_id = question_id
                    existing = db["datasets"].get(dataset_id)
                    old_rows = existing.get("rows", []) if existing else []
                    old_keys = {(str(r["Question ID"]), str(r["User ID"])) for r in old_rows}
                    duplicate_keys = old_keys & {(question_id, r["User ID"]) for r in parsed}
                    if duplicate_keys:
                        st.error("This Question ID and User ID already exist in the selected dataset. Choose a new Question ID or dataset name.")
                    else:
                        db["datasets"][dataset_id] = {
                            "rows": old_rows + parsed,
                            "source_files": (existing.get("source_files", []) if existing else []) + [u.name for u in uploads if u],
                            "question_uploads": (existing.get("question_uploads", {}) if existing else {}) | {question_id: [u.name if u else "" for u in uploads]},
                            "created": existing.get("created", datetime.now(timezone.utc).isoformat()) if existing else datetime.now(timezone.utc).isoformat(),
                        }
                        db["active"] = dataset_id; save(); st.success(f"Saved dataset {dataset_id}.")
            except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as e: st.error(f"Could not read dataset: {e}")
        elif any(uploads) or question_id:
            st.info("Enter a Question ID and upload Original Code, Pseudocode, and GPT JSON. Gemini and Claude files are optional.")
        if db["datasets"]:
            with st.expander("Add GPT, Gemini, or Claude code to an existing dataset"):
                update_dataset_id = st.selectbox("Dataset", sorted(db["datasets"]), key="model_update_dataset")
                update_questions = sorted({str(r["Question ID"]) for r in db["datasets"][update_dataset_id]["rows"]})
                update_qid = st.selectbox("Question ID to update", update_questions, key="model_update_question")
                gpt_file = st.file_uploader("GPT Regenerated Code JSON", type=["json"], key="model_update_gpt")
                gemini_file = st.file_uploader("Gemini Regenerated Code JSON", type=["json"], key="model_update_gemini")
                claude_file = st.file_uploader("Claude Regenerated Code JSON", type=["json"], key="model_update_claude")
                if st.button("Add code versions", key="save_model_updates", disabled=not (gpt_file or gemini_file or claude_file)):
                    target_rows = [r for r in db["datasets"][update_dataset_id]["rows"]
                                   if str(r["Question ID"]) == update_qid]
                    target_by_uid = {str(r["User ID"]): r for r in target_rows}
                    update_errors = []
                    pending_updates = []
                    for version, upload, field, aliases, metadata_index in (
                        ("GPT", gpt_file, CODE_VERSIONS["GPT"],
                         ("regenerated code", "pseudocode to code"), 2),
                        ("Gemini", gemini_file, CODE_VERSIONS["Gemini"],
                         ("regenerated code gemini", "gemini regenerated code", "regenerated code", "pseudocode to code"), 3),
                        ("Claude", claude_file, CODE_VERSIONS["Claude"],
                         ("regenerated code claude", "claude regenerated code", "regenerated code", "pseudocode to code"), 4),
                    ):
                        if not upload:
                            continue
                        if not upload.name.lower().endswith(".json"):
                            update_errors.append(f"{version}: upload a .json file.")
                            continue
                        model_records, file_errors = _read_code_json(upload, version, aliases, update_qid)
                        update_errors.extend(file_errors)
                        unknown = sorted(set(model_records) - set(target_by_uid))
                        if unknown:
                            update_errors.append(f"{version}: unknown User ID(s): {', '.join(unknown[:20])}.")
                        for uid, code_text in model_records.items():
                            if uid in target_by_uid:
                                pending_updates.append((target_by_uid[uid], field, code_text))
                        pending_updates.append((None, metadata_index, upload.name))
                    if update_errors:
                        st.error("Could not add all code versions: " + " ".join(update_errors))
                    elif pending_updates:
                        update_count = 0
                        for target, field, value in pending_updates:
                            if target is None:
                                stored_uploads = db["datasets"][update_dataset_id].setdefault("question_uploads", {}).setdefault(update_qid, [])
                                while len(stored_uploads) < 5:
                                    stored_uploads.append("")
                                stored_uploads[field] = value
                                db["datasets"][update_dataset_id].setdefault("source_files", []).append(value)
                            else:
                                target[field] = value
                                update_count += 1
                        save()
                        st.success(f"Added regenerated code for {update_count} model/User ID record(s).")
                    else:
                        st.info("No matching code records were found to add.")
        st.subheader("Saved datasets")
        if not db["datasets"]: st.info("No datasets saved yet.")
        for dsid, ds in sorted(db["datasets"].items()):
            with st.expander(f"{dsid} · {len(ds['rows'])} submissions"):
                if st.button("Use this dataset", key=f"use_{dsid}"): db["active"] = dsid; save(); st.success("Active dataset updated.")
                questions = sorted({str(r["Question ID"]) for r in ds["rows"]})
                question_uploads = ds.get("question_uploads", {})
                columns = ["Original Code", "Generated Pseudocode", *CODE_VERSIONS.values()]
                summary = []
                for qid in questions:
                    uploaded = question_uploads.get(qid, [])
                    summary.append({"Question ID": qid,
                                    "Original Code": "Uploaded" if len(uploaded) > 0 and uploaded[0] else "—",
                                    "Generated Pseudocode": "Uploaded" if len(uploaded) > 1 and uploaded[1] else "—",
                                    **{field: "Uploaded" if len(uploaded) > index + 2 and uploaded[index + 2] else "—"
                                       for index, field in enumerate(CODE_VERSIONS.values())},
                                    "Matched submissions": sum(str(r["Question ID"]) == qid for r in ds["rows"]),
                                    "Overall status": "Complete" if len(uploaded) >= 3 else "Legacy / unknown"})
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
            for col, title, field in zip(code_cols,
                    ("Original Code", "Generated Pseudocode", *CODE_VERSIONS.keys()),
                    ("Original Code", "Pseudocode", *CODE_VERSIONS.values())):
                with col:
                    st.markdown(f"**{title}**")
                    st.code(sub.get(field, sub.get("Regenerated Code", "") if title == "GPT" else ""),
                            language="python" if field != "Pseudocode" else None)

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

if __name__ == "__main__": main()
