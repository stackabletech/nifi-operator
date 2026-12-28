#!/usr/bin/env python3
# Upload /flow/flow.json as a process group, enable its controller services and start it.
#
#   provision_flow.py <namespace>
#
# The flow names the services it reaches by their namespaced host, written `${NAMESPACE}` in the file.
#
# Made to run under `check:`: the upload is skipped once the group exists, and each attempt enables
# the controller services it can. A service that references another cannot be enabled before it,
# and the listing is in no dependency order, so an attempt that leaves one disabled fails and the
# next one picks it up.

import sys

import nipyapi
import urllib3
from nipyapi.canvas import (
    get_root_pg_id,
    list_all_controllers,
    recurse_flow,
    schedule_controller,
    schedule_process_group,
)
from nipyapi.nifi.api_client import ApiClient
from nipyapi.security import service_login

namespace = sys.argv[1]
ENDPOINT = f"https://test-nifi-node-default-0.test-nifi-node-default-headless.{namespace}.svc.cluster.local:8443"
FLOW = "/tmp/iceberg-flow.json"
GROUP_NAME = "Iceberg Test"

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


def group_exists() -> bool:
    groups = recurse_flow().process_group_flow.flow.process_groups or []
    return any(group.component.name == GROUP_NAME for group in groups)


def upload(pg_id: str):
    with open("/flow/flow.json") as source, open(FLOW, "w") as target:
        target.write(source.read().replace("${NAMESPACE}", namespace))

    if not nipyapi.config.nifi_config.api_client:
        nipyapi.config.nifi_config.api_client = ApiClient()
    api_client = nipyapi.config.nifi_config.api_client
    api_client.call_api(
        "/process-groups/{pg_id}/process-groups/upload",
        "POST",
        path_params={"pg_id": pg_id},
        header_params={
            "Accept": api_client.select_header_accept(["application/json"]),
            "Content-Type": api_client.select_header_content_type(
                ["multipart/form-data"]
            ),
        },
        _return_http_data_only=True,
        post_params=[
            ("id", pg_id),
            ("groupName", GROUP_NAME),
            ("positionX", 100),
            ("positionY", 10),
            ("clientId", nipyapi.nifi.FlowApi().generate_client_id()),
        ],
        files={"file": FLOW},
        auth_settings=["tokenAuth"],
    )


def disabled_controllers(pg_id: str) -> list:
    return [c for c in list_all_controllers(pg_id) if c.component.state != "ENABLED"]


nipyapi.config.nifi_config.host = f"{ENDPOINT}/nifi-api"
nipyapi.config.nifi_config.verify_ssl = False
service_login(username="admin", password="supersecretpassword")

pg_id = get_root_pg_id()

if group_exists():
    print("process group already uploaded")
else:
    upload(pg_id)
    print("process group uploaded")

for controller in disabled_controllers(pg_id):
    try:
        schedule_controller(controller, scheduled=True)
        print(f"enabled {controller.component.name}")
    except Exception as e:  # noqa: BLE001
        print(f"not yet enabled {controller.component.name}: {e}")

still_disabled = disabled_controllers(pg_id)
if still_disabled:
    sys.exit(
        f"[FAIL] controller services not enabled yet: {[c.component.name for c in still_disabled]}"
    )

schedule_process_group(pg_id, scheduled=True)
print("process group started")
