#!/usr/bin/env python3
# Upload /flow/flow.json as a process group, enable its controller services and start it.
#
#   provision_flow.py <namespace>
#
# The flow names Garage and Keycloak by their namespaced host, written `${NAMESPACE}` in the file.
# Not safe to retry: a second run uploads a second process group.

import sys
import time

import nipyapi
import urllib3
from nipyapi.canvas import (
    get_root_pg_id,
    list_all_controllers,
    schedule_controller,
    schedule_process_group,
)
from nipyapi.nifi.api_client import ApiClient
from nipyapi.security import service_login

namespace = sys.argv[1]
ENDPOINT = f"https://test-nifi-node-default-0.test-nifi-node-default-headless.{namespace}.svc.cluster.local:8443"
FLOW = "/tmp/iceberg-flow.json"

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

with open("/flow/flow.json") as source, open(FLOW, "w") as target:
    target.write(source.read().replace("${NAMESPACE}", namespace))

nipyapi.config.nifi_config.host = f"{ENDPOINT}/nifi-api"
nipyapi.config.nifi_config.verify_ssl = False
service_login(username="admin", password="supersecretpassword")

pg_id = get_root_pg_id()
if not nipyapi.config.nifi_config.api_client:
    nipyapi.config.nifi_config.api_client = ApiClient()
api_client = nipyapi.config.nifi_config.api_client
api_client.call_api(
    "/process-groups/{pg_id}/process-groups/upload",
    "POST",
    path_params={"pg_id": pg_id},
    header_params={
        "Accept": api_client.select_header_accept(["application/json"]),
        "Content-Type": api_client.select_header_content_type(["multipart/form-data"]),
    },
    _return_http_data_only=True,
    post_params=[
        ("id", pg_id),
        ("groupName", "Iceberg Test"),
        ("positionX", 100),
        ("positionY", 10),
        ("clientId", nipyapi.nifi.FlowApi().generate_client_id()),
    ],
    files={"file": FLOW},
    auth_settings=["tokenAuth"],
)
print("process group uploaded")

# A service that references another cannot be enabled before it, and the listing is in no
# dependency order, so enable whatever is left until nothing is.
for _ in range(10):
    pending = [c for c in list_all_controllers(pg_id) if c.component.state != "ENABLED"]
    if not pending:
        break
    for controller in pending:
        try:
            schedule_controller(controller, scheduled=True)
            print(f"enabled {controller.component.name}")
        # A dependency not enabled yet. The next round retries.
        except Exception as e:  # noqa: BLE001
            print(f"not yet enabled {controller.component.name}: {e}")
    time.sleep(3)
else:
    sys.exit(
        f"[FAIL] controller services still not enabled: {[c.component.name for c in pending]}"
    )

schedule_process_group(pg_id, scheduled=True)
print("process group started")
