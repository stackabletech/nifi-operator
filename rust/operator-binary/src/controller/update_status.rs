//! The update_status step in the NifiCluster controller.

use snafu::{ResultExt, Snafu};
use stackable_operator::{
    client::Client,
    k8s_openapi::api::apps::v1::StatefulSet,
    kube::core::DeserializeGuard,
    status::condition::{
        compute_conditions, operations::ClusterOperationsConditionBuilder,
        statefulset::StatefulSetConditionBuilder,
    },
    v2::cluster_status,
};
use strum::{EnumDiscriminants, IntoStaticStr};

use crate::{
    NIFI_OPERATOR_NAME, built_info,
    controller::{
        Applied, CONTROLLER_NAME, KubernetesResources, OPERATOR_NAME, PRODUCT_NAME,
        ValidatedCluster,
    },
    crd::{NifiStatus, v1alpha1},
};

#[derive(Snafu, Debug, EnumDiscriminants)]
#[strum_discriminants(derive(IntoStaticStr))]
pub enum Error {
    #[snafu(display("failed to update status"))]
    ApplyStatus {
        source: stackable_operator::client::Error,
    },
}

type Result<T, E = Error> = std::result::Result<T, E>;

/// Patches the conditions in the status of the [`v1alpha1::NifiCluster`] after a reconciliation
/// failed.
///
/// All other status fields are not part of the patch and keep their values. There are no applied
/// resources, so the deployed StatefulSets are listed instead.
///
/// `observedGeneration` is not changed, so that a value lower than `metadata.generation` shows
/// that the current spec is not applied.
///
/// The error is not part of the status. The controller publishes it as a Kubernetes Event.
///
/// `nifi` may be invalid, i.e. it could not be deserialized. The status is updated in this case
/// as well.
pub async fn update_status_after_error(
    client: &Client,
    nifi: &DeserializeGuard<v1alpha1::NifiCluster>,
) {
    let stateful_sets = cluster_status::list_deployed_workloads::<StatefulSet>(
        client,
        &PRODUCT_NAME,
        &OPERATOR_NAME,
        &CONTROLLER_NAME,
        nifi,
    )
    .await;
    let ss_cond_builder = StatefulSetConditionBuilder::from_stateful_sets(stateful_sets);

    cluster_status::update_status_after_error(
        client,
        &nifi.0,
        |nifi| &nifi.spec.cluster_operation,
        &[&ss_cond_builder],
    )
    .await;
}

/// Computes the cluster status from the applied resources and patches it onto the
/// [`v1alpha1::NifiCluster`]. Takes [`KubernetesResources<Applied>`] so the type system proves the
/// status derives from applied resources, not merely built ones.
///
/// Unlike the sibling operators this also reports the deployed product version, which is why it
/// takes the [`ValidatedCluster`] as well.
///
/// The status is only patched if it changed, so that the operator does not trigger its own watch.
pub async fn update_status(
    client: &Client,
    nifi: &v1alpha1::NifiCluster,
    cluster: &ValidatedCluster,
    applied: &KubernetesResources<Applied>,
) -> Result<()> {
    let status = build_status(nifi, cluster, applied.stateful_sets.clone());

    if nifi.status.as_ref() != Some(&status) {
        client
            .apply_patch_status(NIFI_OPERATOR_NAME, nifi, &status)
            .await
            .context(ApplyStatusSnafu)?;
    }

    Ok(())
}

fn build_status(
    nifi: &v1alpha1::NifiCluster,
    cluster: &ValidatedCluster,
    stateful_sets: Vec<StatefulSet>,
) -> NifiStatus {
    // NiFi consists only of StatefulSets.
    let ss_cond_builder = StatefulSetConditionBuilder::from_stateful_sets(Some(stateful_sets));

    let cluster_operation_cond_builder =
        ClusterOperationsConditionBuilder::new(&nifi.spec.cluster_operation);

    // A paused reconciliation succeeds without applying the spec, so the operator version which
    // applied it keeps its value.
    let reconciled_by_operator_version = if nifi.spec.cluster_operation.reconciliation_paused {
        nifi.status
            .as_ref()
            .and_then(|status| status.reconciled_by_operator_version.clone())
    } else {
        Some(built_info::PKG_VERSION.to_owned())
    };

    NifiStatus {
        deployed_version: Some(cluster.deployed_product_version.clone()),
        conditions: compute_conditions(nifi, &[&ss_cond_builder, &cluster_operation_cond_builder]),
        observed_generation: nifi.metadata.generation,
        reconciled_by_operator_version,
    }
}

#[cfg(test)]
mod tests {
    use stackable_operator::{
        k8s_openapi::api::apps::v1::{StatefulSetSpec, StatefulSetStatus},
        status::condition::{ClusterCondition, ClusterConditionStatus, ClusterConditionType},
    };

    use super::*;
    use crate::controller::build::properties::test_support::{
        MINIMAL_NIFI_YAML, minimal_validated_cluster,
    };

    /// A cluster at the given generation, as it is before its first reconciliation.
    fn nifi(generation: i64) -> v1alpha1::NifiCluster {
        let mut nifi: v1alpha1::NifiCluster =
            yaml_serde::from_str(MINIMAL_NIFI_YAML).expect("the test YAML should be valid");
        nifi.metadata.generation = Some(generation);
        nifi
    }

    fn stateful_set(replicas: i32, available_replicas: i32) -> StatefulSet {
        StatefulSet {
            spec: Some(StatefulSetSpec {
                replicas: Some(replicas),
                ..StatefulSetSpec::default()
            }),
            status: Some(StatefulSetStatus {
                available_replicas: Some(available_replicas),
                ..StatefulSetStatus::default()
            }),
            ..StatefulSet::default()
        }
    }

    fn condition(
        conditions: &[ClusterCondition],
        type_: ClusterConditionType,
    ) -> &ClusterCondition {
        conditions
            .iter()
            .find(|condition| condition.type_ == type_)
            .expect("the condition should be set")
    }

    #[test]
    fn successful_reconciliation_sets_the_observed_generation_and_the_operator_version() {
        let status = build_status(
            &nifi(2),
            &minimal_validated_cluster(),
            vec![stateful_set(1, 1)],
        );

        assert_eq!(Some(2), status.observed_generation);
        assert_eq!(
            Some(built_info::PKG_VERSION),
            status.reconciled_by_operator_version.as_deref()
        );
        assert_eq!(
            ClusterConditionStatus::True,
            condition(&status.conditions, ClusterConditionType::Available).status
        );
    }

    #[test]
    fn paused_reconciliation_keeps_the_operator_version() {
        let mut nifi = nifi(1);
        nifi.status = Some(NifiStatus {
            reconciled_by_operator_version: Some("previous-version".to_owned()),
            ..NifiStatus::default()
        });
        nifi.metadata.generation = Some(2);
        nifi.spec.cluster_operation.reconciliation_paused = true;

        let status = build_status(
            &nifi,
            &minimal_validated_cluster(),
            vec![stateful_set(1, 1)],
        );

        assert_eq!(Some(2), status.observed_generation);
        assert_eq!(
            Some("previous-version"),
            status.reconciled_by_operator_version.as_deref()
        );
    }

    #[test]
    fn status_is_unchanged_if_nothing_changed() {
        let mut nifi = nifi(1);
        nifi.status = Some(build_status(
            &nifi,
            &minimal_validated_cluster(),
            vec![stateful_set(1, 1)],
        ));

        let status = build_status(
            &nifi,
            &minimal_validated_cluster(),
            vec![stateful_set(1, 1)],
        );

        assert_eq!(nifi.status, Some(status));
    }

    #[test]
    fn cluster_without_stateful_sets_is_not_available() {
        let status = build_status(&nifi(1), &minimal_validated_cluster(), vec![]);

        assert_eq!(
            ClusterConditionStatus::False,
            condition(&status.conditions, ClusterConditionType::Available).status
        );
    }
}
