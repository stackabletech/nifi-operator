#!/usr/bin/env python
# Log in to NiFi through Keycloak as each realm user and check what OPA lets each of them do.
#
#   check_access.py <nifi base url> <keycloak base url>
#
# The redirect has to go to <keycloak base url>, so the scheme and port tell the TLS and plain
# Keycloak apart. What a user may do comes from their Keycloak groups, which NiFi never sees: OPA's
# user-info-fetcher reads them from Keycloak, so a fetcher that returned no groups fails alice's
# and bob's process group checks.
import sys

import requests
import urllib3
from bs4 import BeautifulSoup

nifi_url, keycloak_url = sys.argv[1:]

# Neither NiFi's nor Keycloak's certificate is issued by a CA this pod has.
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Instance identifiers from flow.json, as nifi.rego names them.
PROCESS_GROUP_A = "/flow/process-groups/c9186a05-0196-1000-ffff-ffffd8474359"
PROCESS_GROUP_B = "/flow/process-groups/7e08561b-447d-3acb-b510-744d886c3ca4"
PROCESSOR_E = "/processors/9d95cac3-2759-3fce-9c07-71215b0fb554"  # in process group C

# user: (read A, read B, read E, write E, read the counters)
EXPECTED = {
    "alice": (True, False, True, False, False),
    "bob": (False, True, True, False, False),
    "charlie": (False, False, True, False, False),
    "nifi-admin": (True, True, True, True, True),
}


def login(user):
    session = requests.Session()
    session.verify = False
    response = session.get(f"{nifi_url}/nifi-api/authentication/configuration")
    response.raise_for_status()
    login_page = session.get(response.json()["authenticationConfiguration"]["loginUri"])
    expected_prefix = f"{keycloak_url}/realms/test/protocol/openid-connect/auth?response_type=code&client_id=nifi&scope="
    if not login_page.ok or not login_page.url.startswith(expected_prefix):
        sys.exit(
            f"[FAIL] {user}: NiFi redirected to {login_page.url} (HTTP {login_page.status_code}), expected {expected_prefix}..."
        )
    form = BeautifulSoup(login_page.text, "html.parser").form
    welcome = session.post(form["action"], data={"username": user, "password": user})
    if not welcome.ok or welcome.url != f"{nifi_url}/nifi/":
        sys.exit(
            f"[FAIL] {user}: login ended at {welcome.url} (HTTP {welcome.status_code}), expected {nifi_url}/nifi/"
        )
    return session


def permissions(session, user, resource):
    response = session.get(f"{nifi_url}/nifi-api{resource}", params={"uiOnly": "true"})
    if response.status_code != 200:
        sys.exit(
            f"[FAIL] {user}: GET {resource}: HTTP {response.status_code}: {response.text.strip()[:200]}"
        )
    return response.json()["permissions"]


failures = []
for user, expected in EXPECTED.items():
    session = login(user)
    group_a = permissions(session, user, PROCESS_GROUP_A)
    group_b = permissions(session, user, PROCESS_GROUP_B)
    processor_e = permissions(session, user, PROCESSOR_E)
    counters = session.get(f"{nifi_url}/nifi-api/counters").status_code
    if counters not in (200, 403):
        sys.exit(f"[FAIL] {user}: GET /counters: HTTP {counters}")
    actual = (
        group_a["canRead"],
        group_b["canRead"],
        processor_e["canRead"],
        processor_e["canWrite"],
        counters == 200,
    )
    for name, want, got in zip(
        ("read A", "read B", "read E", "write E", "read the counters"), expected, actual
    ):
        if want != got:
            failures.append(
                f"{user} {'may' if got else 'may not'} {name}, expected the opposite"
            )
    print(
        f"{user}: {dict(zip(('read A', 'read B', 'read E', 'write E', 'counters'), actual))}"
    )

if failures:
    sys.exit("[FAIL] " + "; ".join(failures))
print(f"[OK] {len(EXPECTED)} users, each allowed exactly what nifi.rego grants")
