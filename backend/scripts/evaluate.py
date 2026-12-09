
import argparse
import json
import time
from pathlib import Path
from datetime import datetime
import uuid


import requests
from app.config import settings

ROOT = Path(__file__).resolve().parents[2]
SAMPLES = ROOT / "samples"
FILES = SAMPLES / "files"
EXPECTED_DEFAULT = SAMPLES / "expected.json"
API_BASE = "http://localhost:8000/api"

TERMINAL_STATUSES = {"valid", "needs_review", "failed"}


def load_expected(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def extract_document_id(response_data):
    if isinstance(response_data, dict):
        if "id" in response_data:
            return response_data["id"]
        if "documents" in response_data and response_data["documents"]:
            return extract_document_id(response_data["documents"][0])

    if isinstance(response_data, list) and response_data:
        return extract_document_id(response_data[0])

    return None

def get_evaluator_token():
    if not settings.EVALUATOR_EMAIL or not settings.EVALUATOR_PASSWORD:
        raise RuntimeError(
            "EVALUATOR_EMAIL and EVALUATOR_PASSWORD "
            "must be configured in backend/.env"
        )

    _, separator, domain = (
        settings.EVALUATOR_EMAIL.strip().lower().partition("@")
    )

    if not separator or not domain:
        raise RuntimeError("Invalid EVALUATOR_EMAIL configuration")

    run_email = f"evaluator-{uuid.uuid4().hex}@{domain}"

    response = requests.post(
        f"{API_BASE}/auth/register",
        json={
            "email": run_email,
            "password": settings.EVALUATOR_PASSWORD,
            "full_name": "Automated Evaluator",
        },
        timeout=30,
    )

    response.raise_for_status()

    token = response.json().get("access_token")

    if not token:
        raise RuntimeError(
            "Evaluator registration did not return an access token."
        )

    return token



def upload_file(filepath, token, batch_name=None):
    data = {"batch_name": batch_name} if batch_name else None

    headers = {
        "Authorization": f"Bearer {token}"
    }

    with open(filepath, "rb") as f:
        response = requests.post(
            f"{API_BASE}/documents",
            files={"files": (filepath.name, f)},
            data=data,
            headers=headers,
            timeout=120,
        )

    response.raise_for_status()
    return response.json()

def wait_for_document(doc_id, token, timeout=600):
    start = time.time()

    headers = {
        "Authorization": f"Bearer {token}"
    }

    while time.time() - start < timeout:
        response = requests.get(
            f"{API_BASE}/documents/{doc_id}",
            headers=headers,
            timeout=30,
        )
        response.raise_for_status()
        data = response.json()

        status = data.get("status", "")
        if status in TERMINAL_STATUSES:
            return data

        time.sleep(3)

    raise TimeoutError(f"Timed out waiting for document {doc_id}")

def field_map(document):
    fields = document.get("fields", document.get("extracted_fields", {}))

    if isinstance(fields, list):
        result = {}
        for item in fields:
            if isinstance(item, dict):
                key = item.get("field_name", item.get("name", item.get("key")))
                value = item.get("value")
                if key:
                    result[key] = value
        return result

    if isinstance(fields, dict):
        return fields

    return {}


def get_flags(document):
    flags = document.get("validation_flags", document.get("flags", []))
    errors = []
    warnings = []

    for flag in flags or []:
        if not isinstance(flag, dict):
            continue

        code = flag.get("code", "")
        level = flag.get("level", "")

        if level == "error":
            errors.append(code)
        elif level == "warning":
            warnings.append(code)

    return errors, warnings


def compare_fields(actual, expected):
    mismatches = []

    for key, expected_value in expected.items():
        actual_value = actual.get(key)

        if key == "total" and actual_value is not None:
            try:
                if abs(float(actual_value) - float(expected_value)) <= 0.01:
                    continue
            except (ValueError, TypeError):
                pass

        if actual_value != expected_value:
            mismatches.append(
                f"{key}: expected={expected_value}, actual={actual_value}"
            )

    return mismatches


def evaluate(folder, expected_path):
    expected = load_expected(expected_path)
    results = []
    total_fields = 0
    correct_fields = 0
    processing_times = []

    try:
        health = requests.get(f"http://localhost:8000/api/health", timeout=10)
        health.raise_for_status()
        print("API health check: OK")
    except Exception as exc:
        print(f"API is unavailable: {exc}")
        return 1

    try:
        token = get_evaluator_token()
        print("Evaluator login: OK")
    except Exception as exc:
        print(f"Evaluator login failed: {exc}")
        return 1    

    for filename, target in expected.items():
        filepath = folder / filename

        if not filepath.exists():
            print(f"Missing sample file: {filename}")
            results.append((filename, "MISSING", "FAIL"))
            continue

        print(f"\nUploading: {filename}")

        start = time.time()

        try:
            uploaded = upload_file(filepath, token, batch_name="Evaluation run")
            doc_id = extract_document_id(uploaded)

            if not doc_id:
                print("Could not identify document ID from upload response:")
                print(uploaded)
                results.append((filename, "UPLOAD_ERROR", "FAIL"))
                continue

            document = wait_for_document(doc_id, token)
            elapsed = time.time() - start
            processing_times.append(elapsed)

            actual_status = document.get("status", "")
            actual_doc_type = document.get("doc_type", "")
            actual_fields = field_map(document)
            actual_errors, actual_warnings = get_flags(document)

            status_ok = actual_status == target.get("status")
            doc_type_ok = (
                actual_doc_type == target.get("doc_type")
                if target.get("doc_type")
                else True
            )

            expected_fields = target.get("fields", {})
            field_mismatches = compare_fields(actual_fields, expected_fields)

            total_fields += len(expected_fields)
            correct_fields += len(expected_fields) - len(field_mismatches)

            expected_errors = target.get("errors", [])
            expected_warnings = target.get("warnings", [])

            errors_ok = set(actual_errors) == set(expected_errors)
            warnings_ok = set(actual_warnings) == set(expected_warnings)

            passed = (
                status_ok
                and doc_type_ok
                and errors_ok
                and warnings_ok
                and not field_mismatches
            )

            results.append(
                (filename, actual_status, "PASS" if passed else "FAIL")
            )

            if not passed:
                print(f"Expected status: {target.get('status')}")
                print(f"Actual status:   {actual_status}")

                if not doc_type_ok:
                    print(f"Expected doc type: {target.get('doc_type')}")
                    print(f"Actual doc type:   {actual_doc_type}")

                if not errors_ok:
                    print(f"Expected errors: {expected_errors}")
                    print(f"Actual errors:   {actual_errors}")

                if not warnings_ok:
                    print(f"Expected warnings: {expected_warnings}")
                    print(f"Actual warnings:   {actual_warnings}")

                for mismatch in field_mismatches:
                    print("Field mismatch:", mismatch)

            print(f"Processing time: {elapsed:.2f}s")

        except Exception as exc:
            print(f"Evaluation failed for {filename}: {exc}")
            results.append((filename, "ERROR", "FAIL"))

    print("\n" + "=" * 70)
    print(f"{'FILE':<30} {'STATUS':<20} {'RESULT':<10}")
    print("=" * 70)

    for filename, status, result in results:
        print(f"{filename:<30} {status:<20} {result:<10}")

    print("=" * 70)

    accuracy = (
        (correct_fields / total_fields * 100)
        if total_fields
        else 0
    )

    average_time = (
        sum(processing_times) / len(processing_times)
        if processing_times
        else 0
    )

    print(f"\nField accuracy: {correct_fields}/{total_fields} ({accuracy:.2f}%)")
    print(f"Average processing time: {average_time:.2f}s")
    print(f"Documents evaluated: {len(results)}")

    failed = sum(1 for _, _, result in results if result == "FAIL")

    print(f"Failed evaluations: {failed}")

    return 1 if failed else 0


def main():
    parser = argparse.ArgumentParser(description="Evaluate document processing samples")
    parser.add_argument("--folder", type=Path, default=FILES)
    parser.add_argument("--expected", type=Path, default=EXPECTED_DEFAULT)
    args = parser.parse_args()

    exit_code = evaluate(args.folder, args.expected)
    raise SystemExit(exit_code)


if __name__ == "__main__":
    main()

