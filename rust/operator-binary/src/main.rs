// TODO: Look into how to properly resolve `clippy::result_large_err`.
// This will need changes in our and upstream error types.
#![allow(clippy::result_large_err)]
use std::sync::Arc;

use anyhow::anyhow;
use clap::Parser;
use crd::v1alpha1::NifiClusteringBackend;
use futures::{FutureExt, StreamExt, TryFutureExt};
use stackable_operator::{
    YamlSchema,
    cli::{Command, RunArguments},
    crd::{authentication::core as auth_core, listener},
    eos::EndOfSupportChecker,
    k8s_openapi::api::{
        apps::v1::StatefulSet,
        core::v1::{ConfigMap, Service, ServiceAccount},
        networking::v1::NetworkPolicy,
        policy::v1::PodDisruptionBudget,
        rbac::v1::RoleBinding,
    },
    kube::{
        CustomResourceExt as _, ResourceExt,
        core::DeserializeGuard,
        runtime::{
            Controller,
            events::{Recorder, Reporter},
            reflector::ObjectRef,
            watcher,
        },
    },
    logging::controller::report_controller_reconciled,
    shared::yaml::SerializeOptions,
    telemetry::Tracing,
    utils::signal::{self, SignalWatcher},
    webhook::health::HealthCheckRegistry,
};

use crate::{
    crd::{NifiCluster, NifiClusterVersion, authorization::NifiOpaConfig, v1alpha1},
    nifi_controller::NIFI_FULL_CONTROLLER_NAME,
    webhooks::conversion::create_webhook_server,
};

mod controller;
mod crd;
mod nifi_controller;
mod security;
mod webhooks;

mod built_info {
    use std::{str::FromStr, sync::LazyLock};

    include!(concat!(env!("OUT_DIR"), "/built.rs"));

    pub static PKG_VERSION_SEMVER: LazyLock<semver::Version> = LazyLock::new(|| {
        semver::Version::from_str(PKG_VERSION)
            .expect("PKG_VERSION must be able to be parsed as semver")
    });
}

const NIFI_OPERATOR_NAME: &str = "nifi.stackable.tech";
const FIELD_MANAGER: &str = "nifi-operator";

#[derive(Parser)]
#[clap(about, author)]
struct Opts {
    #[clap(subcommand)]
    cmd: Command,
}

#[tokio::main]
async fn main() -> anyhow::Result<()> {
    let opts = Opts::parse();
    match opts.cmd {
        Command::Crd => NifiCluster::merged_crd(NifiClusterVersion::V1Alpha1)?
            .print_yaml_schema(built_info::PKG_VERSION, &SerializeOptions::default())?,
        Command::Run(RunArguments {
            operator_environment,
            watch_namespace,
            maintenance,
            network_policies,
            common,
        }) => {
            // NOTE (@NickLarsenNZ): Before stackable-telemetry was used:
            // - The console log level was set by `NIFI_OPERATOR_LOG`, and is now `CONSOLE_LOG` (when using Tracing::pre_configured).
            // - The file log level was set by `NIFI_OPERATOR_LOG`, and is now set via `FILE_LOG` (when using Tracing::pre_configured).
            // - The file log directory was set by `NIFI_OPERATOR_LOG_DIRECTORY`, and is now set by `ROLLING_LOGS_DIR` (or via `--rolling-logs <DIRECTORY>`).
            let _tracing_guard =
                Tracing::pre_configured(built_info::PKG_NAME, common.telemetry).init()?;

            tracing::info!(
                built_info.pkg_version = built_info::PKG_VERSION,
                built_info.git_version = built_info::GIT_VERSION,
                built_info.target = built_info::TARGET,
                built_info.built_time_utc = built_info::BUILT_TIME_UTC,
                built_info.rustc_version = built_info::RUSTC_VERSION,
                "Starting {description}",
                description = built_info::PKG_DESCRIPTION
            );

            // Watches for the SIGTERM signal and sends a signal to all receivers, which gracefully
            // shuts down all concurrent tasks below (EoS checker, controller).
            let sigterm_watcher = SignalWatcher::sigterm()?;

            let eos_checker =
                EndOfSupportChecker::new(built_info::BUILT_TIME_UTC, &maintenance.end_of_support)?
                    .run(sigterm_watcher.handle())
                    .map(anyhow::Ok);

            let client = stackable_operator::client::initialize_operator(
                Some(NIFI_OPERATOR_NAME.to_string()),
                &common.cluster_info,
            )
            .await?;

            let mut readiness_checks = HealthCheckRegistry::new();
            let nifi_cluster_crd_check = readiness_checks.register(format!(
                "CRD {crd} established",
                crd = v1alpha1::NifiCluster::crd_name()
            ));

            let webhook_server = create_webhook_server(
                &operator_environment,
                maintenance.disable_crd_maintenance,
                readiness_checks,
                client.as_kube_client(),
            )
            .await?;

            let webhook_server = webhook_server
                .run(sigterm_watcher.handle())
                .map_err(|err| anyhow!(err).context("failed to run webhook server"));

            let event_recorder = Arc::new(Recorder::new(
                client.as_kube_client(),
                Reporter {
                    controller: NIFI_FULL_CONTROLLER_NAME.to_string(),
                    instance: None,
                },
            ));

            let nifi_controller = Controller::new(
                watch_namespace.get_api::<DeserializeGuard<v1alpha1::NifiCluster>>(&client),
                watcher::Config::default(),
            );

            let authentication_class_store = nifi_controller.store();
            let config_map_store = nifi_controller.store();

            let nifi_controller = nifi_controller
                .owns(
                    watch_namespace.get_api::<DeserializeGuard<ConfigMap>>(&client),
                    watcher::Config::default(),
                )
                .owns(
                    watch_namespace
                        .get_api::<DeserializeGuard<listener::v1alpha1::Listener>>(&client),
                    watcher::Config::default(),
                )
                .owns(
                    watch_namespace.get_api::<DeserializeGuard<PodDisruptionBudget>>(&client),
                    watcher::Config::default(),
                )
                .owns(
                    watch_namespace.get_api::<DeserializeGuard<NetworkPolicy>>(&client),
                    watcher::Config::default(),
                )
                .owns(
                    watch_namespace.get_api::<DeserializeGuard<RoleBinding>>(&client),
                    watcher::Config::default(),
                )
                .owns(
                    watch_namespace.get_api::<DeserializeGuard<Service>>(&client),
                    watcher::Config::default(),
                )
                .owns(
                    watch_namespace.get_api::<DeserializeGuard<ServiceAccount>>(&client),
                    watcher::Config::default(),
                )
                .owns(
                    watch_namespace.get_api::<DeserializeGuard<StatefulSet>>(&client),
                    watcher::Config::default(),
                )
                .watches(
                    client
                        .get_api::<DeserializeGuard<auth_core::v1alpha1::AuthenticationClass>>(&()),
                    watcher::Config::default(),
                    move |_| {
                        authentication_class_store
                            .state()
                            .into_iter()
                            .map(|nifi| ObjectRef::from_obj(&*nifi))
                    },
                )
                .watches(
                    watch_namespace.get_api::<DeserializeGuard<ConfigMap>>(&client),
                    watcher::Config::default(),
                    move |config_map| {
                        config_map_store
                            .state()
                            .into_iter()
                            .filter(move |nifi| references_config_map(nifi, &config_map))
                            .map(|nifi| ObjectRef::from_obj(&*nifi))
                    },
                )
                .graceful_shutdown_on(sigterm_watcher.handle())
                .run(
                    nifi_controller::reconcile_nifi,
                    nifi_controller::error_policy,
                    Arc::new(nifi_controller::Ctx {
                        client: client.clone(),
                        operator_environment,
                        network_policies,
                    }),
                )
                // We can let the reporting happen in the background
                .for_each_concurrent(
                    16, // concurrency limit
                    move |result| {
                        // The event_recorder needs to be shared across all invocations, so that
                        // events are correctly aggregated
                        let event_recorder = event_recorder.clone();
                        async move {
                            report_controller_reconciled(
                                &event_recorder,
                                NIFI_FULL_CONTROLLER_NAME,
                                &result,
                            )
                            .await;
                        }
                    },
                )
                .map(anyhow::Ok);

            let delayed_nifi_controller = async {
                signal::crd_established(&client, v1alpha1::NifiCluster::crd_name()).await?;
                nifi_cluster_crd_check.mark_passed();
                nifi_controller.await
            };

            futures::try_join!(delayed_nifi_controller, eos_checker, webhook_server)?;
        }
    }

    Ok(())
}

fn references_config_map(
    nifi: &DeserializeGuard<v1alpha1::NifiCluster>,
    config_map: &DeserializeGuard<ConfigMap>,
) -> bool {
    let Ok(nifi) = &nifi.0 else {
        return false;
    };

    let references_zookeeper_config_map = match &nifi.spec.cluster_config.clustering_backend {
        NifiClusteringBackend::ZooKeeper {
            zookeeper_config_map_name,
        } => zookeeper_config_map_name.to_string() == config_map.name_any(),
        NifiClusteringBackend::Kubernetes {} => false,
    };
    let references_authorization_config_map = references_authorization_config_map(nifi, config_map);

    references_zookeeper_config_map || references_authorization_config_map
}

fn references_authorization_config_map(
    nifi: &v1alpha1::NifiCluster,
    config_map: &DeserializeGuard<ConfigMap>,
) -> bool {
    match &nifi.spec.cluster_config.authorization {
        crd::authorization::NifiAuthorization::Opa {
            opa: NifiOpaConfig { opa, .. },
        } => opa.config_map_name == config_map.name_any(),
        crd::authorization::NifiAuthorization::SingleUser {} => false,
        crd::authorization::NifiAuthorization::Standard { .. } => false,
    }
}
