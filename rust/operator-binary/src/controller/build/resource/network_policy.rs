use stackable_operator::{
    k8s_openapi::api::networking::v1::NetworkPolicy,
    v2::builder::network_policy::{OpenPort, build_role_network_policy},
};

use crate::{
    controller::{CONTROLLER_NAME, OPERATOR_NAME, ValidatedCluster, build::HTTPS_PORT},
    crd::NifiRole,
};

/// Builds the NetworkPolicy for the given role if NetworkPolicies are enabled for the cluster.
///
/// Only the HTTPS port is open to everyone: it serves the UI, the REST API, site-to-site over
/// HTTP and the Prometheus metrics, and it carries the request replication between nodes. The
/// cluster protocol and load balancing ports stay reachable from the Pods of the cluster only.
pub fn build_network_policy(cluster: &ValidatedCluster, role: &NifiRole) -> Option<NetworkPolicy> {
    cluster.network_policies_enabled.then(|| {
        build_role_network_policy(
            cluster,
            &cluster.cluster_resource_names(),
            role,
            &OPERATOR_NAME,
            &CONTROLLER_NAME,
            &[OpenPort::Tcp(HTTPS_PORT)],
        )
    })
}
