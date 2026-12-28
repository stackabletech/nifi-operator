#!/usr/bin/env python3
# `run` uploads a process group, runs it for five seconds, stops it and prints how many flow files
# it left queued, as the only line on stdout, for the step's `bind:`. `check <count>` fails unless
# the same process group still has exactly that many queued, without running anything.

import os
import sys
import time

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

ENDPOINT = f"https://test-nifi-node-default-0.test-nifi-node-default-headless.{os.environ['NAMESPACE']}.svc.cluster.local:8443"
USERNAME = "admin"
PASSWORD = "supersecretpassword"
FLOWFILE = "/flow/generate-and-log-flowfiles.json"
GROUP_NAME = "Upgrade Test"
CONNECTION_NAME = "output-connection"


urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


def log(message: str):
    """Everything but the count goes to stderr, since stdout is the bound value."""
    print(message, file=sys.stderr)


def schedule(pg_id: str, toggle: bool) -> bool:
    for controller in list_all_controllers(pg_id):
        schedule_controller(controller, scheduled=toggle)

    return schedule_process_group(pg_id, scheduled=toggle)


def flow_files_queued() -> int:
    """The flow files queued on the output connection of the uploaded process group."""
    groups = recurse_flow().process_group_flow.flow.process_groups or []
    group = [g for g in groups if g.component.name == GROUP_NAME]
    if len(group) != 1:
        sys.exit(f"Expected one process group named '{GROUP_NAME}', found {len(group)}")

    inner_flow = recurse_flow(group[0].id)
    conn = [
        conn
        for conn in inner_flow.process_group_flow.flow.connections
        if conn.status.name == CONNECTION_NAME
    ]
    if not conn:
        sys.exit(f"No connection named '{CONNECTION_NAME}' found")
    return int(conn[0].status.aggregate_snapshot.flow_files_queued)


def upload_and_run():
    pg_id = get_root_pg_id()
    log(f"Got root process group id: {pg_id}")

    if not nipyapi.config.nifi_config.api_client:
        nipyapi.config.nifi_config.api_client = ApiClient()

    header_params = {}
    header_params["Accept"] = (
        nipyapi.config.nifi_config.api_client.select_header_accept(["application/json"])
    )
    header_params["Content-Type"] = (
        nipyapi.config.nifi_config.api_client.select_header_content_type(
            ["multipart/form-data"]
        )
    )

    log("Uploading process group")
    nipyapi.config.nifi_config.api_client.call_api(
        "/process-groups/{pg_id}/process-groups/upload",
        "POST",
        path_params={"pg_id": pg_id},
        header_params=header_params,
        _return_http_data_only=True,
        post_params=[
            ("id", pg_id),
            ("groupName", GROUP_NAME),
            ("positionX", 100),
            ("positionY", 10),
            ("clientId", nipyapi.nifi.FlowApi().generate_client_id()),
        ],
        files={"file": FLOWFILE},
        auth_settings=["tokenAuth"],
    )
    log("Process group uploaded")

    schedule(pg_id, True)
    time.sleep(5)
    schedule(pg_id, False)


def settled_queue() -> int:
    """The queue once two reads two seconds apart agree.

    Stopping a processor does not interrupt a trigger already running, so one that commits after
    the first read would leave `check` expecting one flow file too few.
    """
    previous = flow_files_queued()
    for _ in range(15):
        time.sleep(2)
        current = flow_files_queued()
        if current == previous:
            return current
        previous = current
    sys.exit("The queue was still changing 30 seconds after the flow was stopped")


def main():
    if sys.argv[1:2] != ["run"] and (sys.argv[1:2] != ["check"] or len(sys.argv) != 3):
        sys.exit("usage: flow.py run | flow.py check <count queued before>")

    nipyapi.config.nifi_config.host = f"{ENDPOINT}/nifi-api"
    nipyapi.config.nifi_config.verify_ssl = False
    service_login(username=USERNAME, password=PASSWORD)

    if sys.argv[1] == "run":
        upload_and_run()
        queued = settled_queue()
        if queued == 0:
            sys.exit("The flow ran for five seconds and queued nothing")
        print(queued)
    else:
        before = int(sys.argv[2])
        after = flow_files_queued()
        if after != before:
            sys.exit(
                f"{before} flow files were queued before the upgrade, {after} after it"
            )
        print(f"{after} flow files queued, as before the upgrade")


if __name__ == "__main__":
    main()
