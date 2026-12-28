#!/usr/bin/env python
# Log in and check that the cluster reports the expected number of nodes, all CONNECTED.
#
#   check_cluster.py <base url> <user> <password> <expected nodes>
#
# Checks once and exits non-zero on anything else; the `check:` step does the retrying.
import sys

import requests
import urllib3

base_url, user, password, expected_nodes = sys.argv[1:]
expected_nodes = int(expected_nodes)

# NiFi's certificate is issued by the secret operator's CA, which this pod does not have.
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

response = requests.post(
    f"{base_url}/nifi-api/access/token",
    data={"username": user, "password": password},
    verify=False,
    timeout=30,
)
if response.status_code != 201:
    sys.exit(
        f"[FAIL] no token for {user}: HTTP {response.status_code}: {response.text.strip()[:200]}"
    )

response = requests.get(
    f"{base_url}/nifi-api/controller/cluster",
    headers={"Authorization": f"Bearer {response.text}"},
    verify=False,
    timeout=30,
)
if response.status_code != 200:
    sys.exit(
        f"[FAIL] cluster not readable: HTTP {response.status_code}: {response.text.strip()[:200]}"
    )

nodes = response.json()["cluster"]["nodes"]
if len(nodes) != expected_nodes:
    sys.exit(f"[FAIL] the cluster has {len(nodes)} nodes, expected {expected_nodes}")
not_connected = [
    f"{node['address']}: {node['status']}"
    for node in nodes
    if node["status"] != "CONNECTED"
]
if not_connected:
    sys.exit(f"[FAIL] not CONNECTED: {', '.join(not_connected)}")

print(f"[OK] {expected_nodes} nodes, all CONNECTED")
