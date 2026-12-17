#!/usr/bin/env python
import argparse
import json
import sys
from time import sleep

import requests

# The requests verify the certificate, so they also check the certificate of the node's own API
# for its headless DNS name.
CA = "/stackable/tls/ca.crt"


def get_token(nifi_host, username, password):
    nifi_headers = {
        "content-type": "application/x-www-form-urlencoded; charset=UTF-8",
    }
    data = {"username": username, "password": password}

    # TODO: handle actual errors when connecting properly
    nifi_url = nifi_host + "/nifi-api/access/token"
    response = requests.post(nifi_url, headers=nifi_headers, data=data, verify=CA)

    if response.ok:
        nifi_token = response.content.decode("utf-8")
        return "Bearer " + nifi_token
    else:
        print(f"Failed to get token: {response.status_code}: {response.content}")
        sys.exit(-1)


if __name__ == "__main__":
    # Construct an argument parser
    all_args = argparse.ArgumentParser()

    # Add arguments to the parser
    all_args.add_argument("-u", "--user", required=True, help="Username to connect as")
    all_args.add_argument(
        "-p", "--password", required=True, help="Password for the user"
    )
    all_args.add_argument(
        "-n", "--namespace", required=True, help="Namespace the test is running in"
    )
    all_args.add_argument(
        "-c", "--count", required=True, help="The expected number of Nodes"
    )
    args = vars(all_args.parse_args())

    host = f"https://nifi-node-default-1.nifi-node-default-headless.{args['namespace']}.svc.cluster.local:8443"
    token = get_token(host, args["user"], args["password"])
    headers = {"Authorization": token}
    node_count = int(args["count"])

    x = 0
    while x < 30:
        url = host + "/nifi-api/controller/cluster"
        cluster = requests.get(url, headers=headers, verify=CA)
        if cluster.status_code != 200:
            print(
                f"Waiting for cluster (HTTP status code was {cluster.status_code})..."
            )
        else:
            cluster_data = json.loads(cluster.content.decode("utf-8"))
            nodes = cluster_data["cluster"]["nodes"]
            if len(nodes) != node_count:
                print(
                    f"Cluster should have {node_count} nodes at this stage, but has: {len(nodes)}"
                )
            else:
                connected = True
                for node in nodes:
                    if node["status"] != "CONNECTED":
                        print(
                            f"Node {node['nodeId']} is in state {node['status']} but should have been CONNECTED"
                        )
                        connected = False
                if connected:
                    print("Test succeeded!")
                    sys.exit(0)
            print("Retrying...")
        x = x + 1
        sleep(10)

    print("Test failed")
    sys.exit(-1)
