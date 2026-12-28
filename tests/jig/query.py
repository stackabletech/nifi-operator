#!/usr/bin/env python3
# Run SQL statements against Trino, one after another, and print the last one's rows.
#
#   query.py <coordinator url> <statement>... [--expect-positive]
#
# With --expect-positive, the last statement must return a single number above zero.
# Speaks Trino's client protocol over HTTP, because the helper image has no Trino client.
import sys

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

args = sys.argv[1:]
expect_positive = "--expect-positive" in args
coordinator, *statements = [a for a in args if a != "--expect-positive"]


def run(statement):
    response = requests.post(
        f"{coordinator}/v1/statement",
        data=statement,
        headers={"X-Trino-User": "admin"},
        verify=False,
        timeout=30,
    )
    rows = []
    while True:
        response.raise_for_status()
        result = response.json()
        if "error" in result:
            sys.exit(f"[FAIL] {statement}: {result['error']['message']}")
        rows += result.get("data", [])
        if "nextUri" not in result:
            return rows
        response = requests.get(
            result["nextUri"],
            headers={"X-Trino-User": "admin"},
            verify=False,
            timeout=30,
        )


for statement in statements:
    rows = run(statement)
print(rows)

if expect_positive and not (
    len(rows) == 1 and isinstance(rows[0][0], int) and rows[0][0] > 0
):
    sys.exit(f"[FAIL] expected one positive count, got {rows}")
