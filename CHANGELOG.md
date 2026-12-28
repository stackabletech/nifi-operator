# Changelog

All notable changes to this project will be documented in this file.

## [Unreleased]

### Added

- Add the `config.containerdebug` field to roles and role groups ([#1023]).
- Add `status.observedGeneration` to the status of the NifiCluster. It is the
  `metadata.generation` which was last reconciled successfully. If it is lower than the current
  one, then the current spec is not applied ([#824]).
- Add `status.reconciledByOperatorVersion` to the status of the NifiCluster. It is the version of
  the operator which last reconciled the cluster successfully, so it shows whether the cluster
  was reconciled after an operator upgrade ([#824]).

### Changed

- Bump `stackable-operator` to 0.124.0 ([#1034]).
- All containers the operator creates now set `allowPrivilegeEscalation: false` and drop all
  capabilities, so product Pods meet the `restricted` Pod Security Standard ([#1034]).

### Fixed

- Fresh clusters created with `clusterOperation.reconciliationPaused` set to `true` no longer put
  the operator into an endless reconciliation loop ([#1034]).
- The NiFi container now reports the exit status of the NiFi process. Previously the status was
  discarded and the container always exited `0`, so a crashed NiFi was reported to Kubernetes as a
  clean exit. A container terminated by `SIGTERM` on Pod deletion now reports `143`, which `kubectl`
  shows as `Reason: Error` ([#1034]).
- A `NifiCluster` with a non-ASCII `spec.image.productVersion` or custom image tag no longer
  crashes the operator. Resolving the product image panicked when it truncated the version label
  at a byte inside a multi-byte character, which put the operator into `CrashLoopBackOff` and
  stopped the reconciliation of every NiFi cluster until the object was deleted. The object
  is now rejected with a reconciliation error ([#1034]).
- Update the conditions of the NifiCluster if the reconciliation failed. Before, they kept
  showing the state of the last successful reconciliation, e.g. `Available=True` or
  `ReconciliationPaused=True`. The error itself is not part of the status, it is only published
  as an Event ([#824]).

[#1023]: https://github.com/stackabletech/nifi-operator/pull/1023
[#1034]: https://github.com/stackabletech/nifi-operator/pull/1034
[#824]: https://github.com/stackabletech/nifi-operator/pull/824

## [26.7.1] - 2026-12-16

This release only contains dependency updates.

## [26.11.0] - 2026-11-20

## [26.11.0-rc1] - 2026-11-19

### Added

- Support floating tags for product images via the new `spec.image.stackableVersionPolicy` field
  ([#994]).
- Add support for 2.12.0 ([#997]).
- The logs of the `containerdebug` process are now collected by the Vector agent and forwarded to
  the Vector aggregator ([#1020]).
- Add `/ready` endpoint to the operator Deployment, which reports the CRD installation status ([#999]).
- Nodes now have a default affinity to the OPA Pods when OPA authorization is configured ([#1002]).

### Changed

- BREAKING: `spec.image.stackableVersion` must now be a full, valid semver version, e.g. `26.7.1`.
  Abbreviated values such as `26.7` are no longer accepted ([#994]).
- BREAKING: `spec.image.pullPolicy` now defaults to `IfNotPresent` for non-floating tags instead of
  always defaulting to `Always` ([#994]).
- Internal operator refactoring: introduce a build() step in the reconciler that
  assembles all relevant Kubernetes resources before anything is applied ([#961]).
- Bump stackable-operator to 0.121.0 ([#970], [#994], [#999], [#1011]).
- The RBAC ServiceAccount and RoleBinding are now built with the operator-rs `v2::rbac`
  functions and carry the full set of recommended labels ([#966]).
- BREAKING: The `nodes` role is now required by the CRD; a NifiCluster without it was
  previously accepted by the API server but failed reconciliation ([#966]).
- The reconciler now applies resources and derives the cluster status in discrete
  apply and update_status steps for the `nifi_controller` ([#974]).
- The sensitive properties key Secret and (for OIDC authentication) the admin password Secret are
  now dereferenced, built and applied like every other resource, instead of being created
  out-of-band before the apply step. They are emitted only while they do not exist yet, so their
  contents are never rotated. The operator therefore now needs the `patch` permission on
  `secrets` ([#974]).
- All product containers now run with `securityContext.runAsNonRoot` set to `true` to improve security ([#975]).
- NiFi startup and readiness probes now use the local management server's `/health` and
  `/health/cluster` endpoints instead of a bare TCP check ([#976], [#982]).
- Environment variable overrides (`envOverrides`) are now merged into the operator-set
  environment variables by name, so an override replaces the operator's value instead of
  producing a duplicated entry whose precedence depended on Kubernetes' duplicate-name
  handling ([#984]).
- Remove the `app.kubernetes.io/component` and `app.kubernetes.io/role-group` labels from the
  resources they don't apply to ([#984], [#1017]).
- Make operations infallible where dependent on static inputs ([#990]).
- Deprecate support for 2.9.0 ([#997]).
- Support Vector 0.58.0 ([#1006], [#1012], [#1013]).
- Replace the unmaintained `serde_yaml` with `yaml_serde` ([#1011]).
- All pods now set `securityContext.seccompProfile.type` to `RuntimeDefault` ([#1011]).
- test: Update OPA to 1.20.2 in integration tests ([#1010]).
- The operator Deployment runs with a restricted security context and a read-only root filesystem, so it can be deployed into namespaces that enforce the `restricted` Pod Security Standard ([#1015]).

### Fixed

- Fix a longstanding problem of including empty `categories`, `shortNames` and `additionalPrinterColumns` in the CRDs,
  which could cause problems with GitOps tools (e.g. ArgoCD) reporting a diff in the custom resources.
  See [our internal issue](https://github.com/stackabletech/hdfs-operator/issues/626) and [the fix](https://github.com/kube-rs/kube/pull/2042) for details ([#975]).
- The operator now watches all resources that it creates and early-exits the reconcile action when the
  cluster is marked for deletion ([#985]).
- The `containerdebug` process writes its log file again. The operator set
  `CONTAINERDEBUG_LOG_DIRECTORY`, which containerdebug stopped reading in its version 0.2.0 when it
  moved to `stackable-telemetry`; the directory is now set via `FILE_LOG_DIRECTORY`. The file is
  rotated hourly and at most two files are kept, because rotation is opt-in ([#1020]).

### Removed

- Remove support for 2.7.2 ([#997]).

[#961]: https://github.com/stackabletech/nifi-operator/pull/961
[#966]: https://github.com/stackabletech/nifi-operator/pull/966
[#970]: https://github.com/stackabletech/nifi-operator/pull/970
[#974]: https://github.com/stackabletech/nifi-operator/pull/974
[#975]: https://github.com/stackabletech/nifi-operator/pull/975
[#976]: https://github.com/stackabletech/nifi-operator/pull/976
[#982]: https://github.com/stackabletech/nifi-operator/pull/982
[#984]: https://github.com/stackabletech/nifi-operator/pull/984
[#985]: https://github.com/stackabletech/nifi-operator/pull/985
[#990]: https://github.com/stackabletech/nifi-operator/pull/990
[#994]: https://github.com/stackabletech/nifi-operator/pull/994
[#997]: https://github.com/stackabletech/nifi-operator/pull/997
[#999]: https://github.com/stackabletech/nifi-operator/pull/999
[#1002]: https://github.com/stackabletech/nifi-operator/pull/1002
[#1006]: https://github.com/stackabletech/nifi-operator/pull/1006
[#1010]: https://github.com/stackabletech/nifi-operator/pull/1010
[#1011]: https://github.com/stackabletech/nifi-operator/pull/1011
[#1012]: https://github.com/stackabletech/nifi-operator/pull/1012
[#1013]: https://github.com/stackabletech/nifi-operator/pull/1013
[#1015]: https://github.com/stackabletech/nifi-operator/pull/1015
[#1017]: https://github.com/stackabletech/nifi-operator/pull/1017
[#1020]: https://github.com/stackabletech/nifi-operator/pull/1020

## [26.7.0] - 2026-07-21

## [26.7.0-rc1] - 2026-07-16

### Added

- BREAKING: Add required CLI argument and env var to set the image repository used to construct final product image names: `IMAGE_REPOSITORY` (`--image-repository`), eg. `oci.example.org/my/namespace` ([#928]).
- Support for passing CAs to GitSync ([#903]).
- Add support for NiFi `2.9.0` ([#922]).

### Changed

- Bump stackable-operator to 0.113.3 ([#959])
- Document Helm deployed RBAC permissions and remove unnecessary permissions ([#916]).
- BREAKING: `configOverrides` now only accepts `bootstrap.conf`, `nifi.properties` and `security.properties`.
  Previously, arbitrary keys were silently accepted but ignored ([#921]).
- Bump `stackable-operator` to 0.110.1 and `kube` to 3.1.0 ([#921]).
- Internal operator refactoring: introduce dereference() and validate() steps in the reconciler ([#935]).
- Default `nifi.cluster.flow.election.max.wait.time` to NiFi's upstream value (`5 mins`) instead of the operator's previous `1 mins`. The operator no longer sets this property explicitly; the previous shorter value was left over from a TODO marked as "for testing" and may have caused flow election to settle on incomplete vote sets in cold-start scenarios ([#936]).
- Set `nifi.content.repository.archive.max.retention.period` to `3 days` (previously empty, which NiFi interprets as `Long.MAX_VALUE` and effectively disables time-based archive purge). Without a time-based ceiling, the content archive can grow to half the content PVC and accumulate millions of files, which makes the synchronous startup directory scan in `FileSystemRepository.initializeRepository` very slow. Users requiring a longer content-replay window can extend via `configOverrides`. The provenance audit trail is independent of this setting and unaffected ([#936]).
- test: Bump vector-aggregator to 0.55.0, replace /graphql call with gRPC call ([#940]).
- BREAKING: Removed product-config machinery. This is a breaking change in terms of configuration.
  Users relying on the product-config `properties.yaml` file have to set these properties via the CRD ([#945]).
- In case the user specifies a fixed number of NiFi nodes (i.e. no auto-scaling), set `nifi.cluster.flow.election.max.candidates` to that number.
  This results in much faster NiFi startups, as it doesn't need to wait for the 5 minutes of `nifi.cluster.flow.election.max.wait.time` ([#953]).

### Fixed

- Fix broken link to the NiFi authorization usage guide in the `spec.clusterConfig.authorization` CRD doc (`usage-guide` -> `usage_guide`) ([#924]).

### Removed

- BREAKING: Remove support for NiFi 1.x.
  This removes the Prometheus reporting-task Job (and its `spec.clusterConfig.createReportingTaskJob` field), the pre-2.x non-rolling upgrade handling, the dedicated metrics port, and the sensitive-properties algorithms that were only supported on NiFi 1.x.
  `status.deployed_version` is retained even though it no longer drives the (now removed) non-rolling upgrade state machine, as we don't want a breaking change to the status just for this ([#954]).

[#903]: https://github.com/stackabletech/nifi-operator/pull/903
[#916]: https://github.com/stackabletech/nifi-operator/pull/916
[#921]: https://github.com/stackabletech/nifi-operator/pull/921
[#922]: https://github.com/stackabletech/nifi-operator/pull/922
[#924]: https://github.com/stackabletech/nifi-operator/pull/924
[#928]: https://github.com/stackabletech/nifi-operator/pull/928
[#935]: https://github.com/stackabletech/nifi-operator/pull/935
[#936]: https://github.com/stackabletech/nifi-operator/pull/936
[#940]: https://github.com/stackabletech/nifi-operator/pull/940
[#945]: https://github.com/stackabletech/nifi-operator/pull/945
[#953]: https://github.com/stackabletech/nifi-operator/pull/953
[#954]: https://github.com/stackabletech/nifi-operator/pull/954
[#959]: https://github.com/stackabletech/nifi-operator/pull/959

## [26.3.0] - 2026-03-16

## [26.3.0-rc1] - 2026-03-16

### Added

- Add conversion webhook ([#898]).
- Support objectOverrides using `.spec.objectOverrides`.
  See [objectOverrides concepts page](https://docs.stackable.tech/home/nightly/concepts/overrides/#object-overrides) for details ([#885]).
- Enable the [restart-controller](https://docs.stackable.tech/home/nightly/commons-operator/restarter/), so that the Pods are automatically restarted on config changes ([#888]).
- Added support for `2.7.2` ([#893]).

### Changed

- Bump stackable-operator to 0.108.0 and strum to 0.28 ([#906], [#909]).
- Gracefully shutdown all concurrent tasks by forwarding the SIGTERM signal ([#894]).
- BREAKING: Reworked authorization config to closer match the Apache NiFi internal authorizer interfaces ([#884]).

### Fixed

- Also listen on the loopback interface so that k8s port-forwards work ([#870]).
- The operator now utilizes the `.spec.clusterConfig.authorization.opa.package` property instead of hard-coding the package name to `nifi` ([#881]).
- An `initialAdminUser` can now be provided for file-based authorization (e.g. LDAP) ([#884]).
- Fix "404 page not found" error for the initial object list ([#909]).

### Removed

- Removed support for `1.27.0` and `2.4.0` ([#893]).

[#870]: https://github.com/stackabletech/nifi-operator/pull/870
[#881]: https://github.com/stackabletech/nifi-operator/pull/881
[#884]: https://github.com/stackabletech/nifi-operator/pull/884
[#885]: https://github.com/stackabletech/nifi-operator/pull/885
[#888]: https://github.com/stackabletech/nifi-operator/pull/888
[#893]: https://github.com/stackabletech/nifi-operator/pull/893
[#894]: https://github.com/stackabletech/nifi-operator/pull/894
[#898]: https://github.com/stackabletech/nifi-operator/pull/898
[#906]: https://github.com/stackabletech/nifi-operator/pull/906
[#909]: https://github.com/stackabletech/nifi-operator/pull/909

## [25.11.0] - 2025-11-07

## [25.11.0-rc1] - 2025-11-06

### Added

- Helm: Allow Pod `priorityClassName` to be configured ([#840]).
- Add support for `2.6.0` ([#849]).
- Add `prometheus.io/path|port|scheme` annotations to metrics service ([#855]).
- Add end-of-support checker ([#860]).
  - `EOS_CHECK_MODE` (`--eos-check-mode`) to set the EoS check mode. Currently, only "offline" is supported.
  - `EOS_INTERVAL` (`--eos-interval`) to set the interval in which the operator checks if it is EoS.
  - `EOS_DISABLED` (`--eos-disabled`) to disable the EoS checker completely.
- Add support for OPA with TLS enabled ([#863]).

### Changed

- Bump stackable-operator to `0.100.1` and product-config to `0.8.0` ([#859]).
- Deprecate support for `1.27.0`, `1.28.1`, and `2.4.0` ([#849]).
- Bump testing-tools to `0.3.0-stackable0.0.0-dev` ([#882]).

### Fixed

- Previously we had a bug that could lead to missing certificates ([#844]).

  This could be the case when you specified multiple CAs in your SecretClass.
  We now correctly handle multiple certificates in this cases.
  See [this GitHub issue](https://github.com/stackabletech/issues/issues/764) for details

[#840]: https://github.com/stackabletech/nifi-operator/pull/840
[#844]: https://github.com/stackabletech/nifi-operator/pull/844
[#849]: https://github.com/stackabletech/nifi-operator/pull/849
[#855]: https://github.com/stackabletech/nifi-operator/pull/855
[#859]: https://github.com/stackabletech/nifi-operator/pull/859
[#860]: https://github.com/stackabletech/nifi-operator/pull/860
[#863]: https://github.com/stackabletech/nifi-operator/pull/863
[#882]: https://github.com/stackabletech/nifi-operator/pull/882

## [25.7.0] - 2025-07-23

## [25.7.0-rc1] - 2025-07-18

### Added

- Add rolling upgrade support for upgrades between NiFi 2 versions ([#771]).
- BREAKING: Added Listener support for NiFi ([#784], [#818], [#819], [#822]).
- Adds new telemetry CLI arguments and environment variables ([#782]).
  - Use `--file-log-max-files` (or `FILE_LOG_MAX_FILES`) to limit the number of log files kept.
  - Use `--file-log-rotation-period` (or `FILE_LOG_ROTATION_PERIOD`) to configure the frequency of rotation.
  - Use `--console-log-format` (or `CONSOLE_LOG_FORMAT`) to set the format to `plain` (default) or `json`.
- NiFi 2.x now supports storing cluster state in Kubernetes instead of ZooKeeper ([#775]).
- Add test for Apache Iceberg integration ([#785]).
- Add support for custom components via git-sync ([#793]).
- Add RBAC rule to helm template for automatic cluster domain detection ([#817]).

### Changed

- BREAKING: Replace stackable-operator `initialize_logging` with stackable-telemetry `Tracing` ([#767], [#776], [#782]).
  - The console log level was set by `NIFI_OPERATOR_LOG`, and is now set by `CONSOLE_LOG_LEVEL`.
  - The file log level was set by `NIFI_OPERATOR_LOG`, and is now set by `FILE_LOG_LEVEL`.
  - The file log directory was set by `NIFI_OPERATOR_LOG_DIRECTORY`, and is now set
    by `FILE_LOG_DIRECTORY` (or via `--file-log-directory <DIRECTORY>`).
  - Replace stackable-operator `print_startup_string` with `tracing::info!` with fields.
- BREAKING: Inject the vector aggregator address into the vector config using the env var `VECTOR_AGGREGATOR_ADDRESS` instead
    of having the operator write it to the vector config ([#772]).
- test: Bump to Vector `0.46.1` ([#789]).
- The ReportingTask metrics ports now is only exposed in NiFi 1.x.x ([#794])
- BREAKING: Previously this operator would hardcode the UID and GID of the Pods being created to 1000/0, this has changed now ([#801])
  - The `runAsUser` and `runAsGroup` fields will not be set anymore by the operator
  - The defaults from the docker images itself will now apply, which will be different from 1000/0 going forward
  - This is marked as breaking because tools and policies might exist, which require these fields to be set
- test: Bump trino to 476 ([#808]).
- BREAKING: Bump stackable-operator to 0.94.0 and update other dependencies ([#817]).
  - The default Kubernetes cluster domain name is now fetched from the kubelet API unless explicitly configured.
  - This requires operators to have the RBAC permission to get nodes/proxy in the apiGroup "". The helm-chart takes care of this.
  - The CLI argument `--kubernetes-node-name` or env variable `KUBERNETES_NODE_NAME` needs to be set. The helm-chart takes care of this.
- The operator helm-chart now grants RBAC `patch` permissions on `events.k8s.io/events`,
  so events can be aggregated (e.g. "error happened 10 times over the last 5 minutes") ([#824]).

### Fixed

- Use `json` file extension for log files ([#774]).
- Fix a bug where changes to ConfigMaps that are referenced in the NifiCluster spec didn't trigger a reconciliation ([#772]).
- The operator now emits a warning (1.x.x) or errors out (2.x.x) if a deprecated or unsupported sensitive properties algorithm is used ([#799]).
- Allow uppercase characters in domain names ([#817]).

### Removed

- test: ZooKeeper 3.9.2 removed ([#787]).
- Remove the `lastUpdateTime` field from the stacklet status ([#817]).
- Remove role binding to legacy service accounts ([#817]).

[#767]: https://github.com/stackabletech/nifi-operator/pull/767
[#771]: https://github.com/stackabletech/nifi-operator/pull/771
[#772]: https://github.com/stackabletech/nifi-operator/pull/772
[#774]: https://github.com/stackabletech/nifi-operator/pull/774
[#775]: https://github.com/stackabletech/nifi-operator/pull/775
[#776]: https://github.com/stackabletech/nifi-operator/pull/776
[#782]: https://github.com/stackabletech/nifi-operator/pull/782
[#785]: https://github.com/stackabletech/nifi-operator/pull/785
[#787]: https://github.com/stackabletech/nifi-operator/pull/787
[#784]: https://github.com/stackabletech/nifi-operator/pull/784
[#789]: https://github.com/stackabletech/nifi-operator/pull/789
[#793]: https://github.com/stackabletech/nifi-operator/pull/793
[#794]: https://github.com/stackabletech/nifi-operator/pull/794
[#799]: https://github.com/stackabletech/nifi-operator/pull/799
[#801]: https://github.com/stackabletech/nifi-operator/pull/801
[#808]: https://github.com/stackabletech/nifi-operator/pull/808
[#817]: https://github.com/stackabletech/nifi-operator/pull/817
[#818]: https://github.com/stackabletech/nifi-operator/pull/818
[#819]: https://github.com/stackabletech/nifi-operator/pull/819
[#822]: https://github.com/stackabletech/nifi-operator/pull/822
[#824]: https://github.com/stackabletech/nifi-operator/pull/824

## [25.3.0] - 2025-03-21

### Added

- The lifetime of auto generated TLS certificates is now configurable with the role and roleGroup
  config property `requestedSecretLifetime`. This helps reducing frequent Pod restarts ([#722]).
- Run a `containerdebug` process in the background of each Nifi container to collect debugging information ([#730]).
- Support configuring JVM arguments ([#724]).
- Aggregate emitted Kubernetes events on the CustomResources ([#742]).
- Document flow versioning with NiFi 2 ([#761]).

### Changed

- Bump Rust dependencies ([#758]).
  - `stackable-operator` to 0.87.0
  - `stackable-versioned` to 0.6.0
  - `rand` to 0.9
- Default to OCI for image metadata and product image selection ([#741]).

[#722]: https://github.com/stackabletech/nifi-operator/pull/722
[#724]: https://github.com/stackabletech/nifi-operator/pull/724
[#730]: https://github.com/stackabletech/nifi-operator/pull/730
[#741]: https://github.com/stackabletech/nifi-operator/pull/741
[#742]: https://github.com/stackabletech/nifi-operator/pull/742
[#758]: https://github.com/stackabletech/nifi-operator/pull/758
[#761]: https://github.com/stackabletech/nifi-operator/pull/761

## [24.11.1] - 2025-01-10

### Fixed

- Fix OIDC endpoint construction in case the `rootPath` does not have a trailing slash ([#718]).
- BREAKING: Use distinct ServiceAccounts for the Stacklets, so that multiple Stacklets can be
  deployed in one namespace. Existing Stacklets will use the newly created ServiceAccounts after
  restart ([#717]).

[#717]: https://github.com/stackabletech/nifi-operator/pull/717
[#718]: https://github.com/stackabletech/nifi-operator/pull/718

## [24.11.0] - 2024-11-18

### Added

- Support OpenID Connect authentication ([#660]).
- Allow configuring proxy host behavior ([#668]).
- Support disabling the `create-reporting-task` Job ([#690]).
- Support podOverrides on the `create-reporting-task` Job using the field `spec.clusterConfig.createReportingTaskJob.podOverrides` ([#690]).
- The operator can now run on Kubernetes clusters using a non-default cluster domain.
  Use the env var `KUBERNETES_CLUSTER_DOMAIN` or the operator Helm chart property `kubernetesClusterDomain` to set a non-default cluster domain ([#694]).

### Changed

- Reduce CRD size from `637KB` to `105KB` by accepting arbitrary YAML input instead of the underlying schema for the following fields ([#664]):
  - `podOverrides`
  - `affinity`
  - `extraVolumes`
- Increase `log` Volume size from 33 MiB to 500 MiB ([#671]).
- Replaced experimental NiFi `2.0.0-M4` with `2.0.0` ([#702]).
- Don't deploy the `PrometheusReportingTask` Job for NiFi versions `2.x.x` and up ([#708]).

### Fixed

- Switch from `flow.xml.gz` to `flow.json.gz` to allow seamless upgrades to version 2.0 ([#675]).
- Failing to parse one `NifiCluster`/`AuthenticationClass` should no longer cause the whole operator to stop functioning ([#662]).
- NiFi will now use the JDK trust store when an OIDC provider uses WebPKI as CA ([#686], [#698]).

### Removed

- Removed support for NiFi versions 1.21.0 and 1.25.0 ([#665]).
- test: Remove ZooKeeper 3.8.4 ([#672]).

[#660]: https://github.com/stackabletech/nifi-operator/pull/660
[#662]: https://github.com/stackabletech/nifi-operator/pull/662
[#664]: https://github.com/stackabletech/nifi-operator/pull/664
[#665]: https://github.com/stackabletech/nifi-operator/pull/665
[#668]: https://github.com/stackabletech/nifi-operator/pull/668
[#671]: https://github.com/stackabletech/nifi-operator/pull/671
[#672]: https://github.com/stackabletech/nifi-operator/pull/672
[#675]: https://github.com/stackabletech/nifi-operator/pull/675
[#686]: https://github.com/stackabletech/nifi-operator/pull/686
[#690]: https://github.com/stackabletech/nifi-operator/pull/690
[#694]: https://github.com/stackabletech/nifi-operator/pull/694
[#698]: https://github.com/stackabletech/nifi-operator/pull/698
[#702]: https://github.com/stackabletech/nifi-operator/pull/702
[#708]: https://github.com/stackabletech/nifi-operator/pull/708

## [24.7.0] - 2024-07-24

### Added

- Support specifying the SecretClass that is used to obtain TLS certificates ([#622]).
- Support for NiFi `1.27.0` and `2.0.0-M4` ([#639]).

### Changed

- Bump `stackable-operator` from `0.64.0` to `0.70.0` ([#641]).
- Bump `product-config` from `0.6.0` to `0.7.0` ([#641]).
- Bump other dependencies ([#642]).
- Make it easy to test custom NiFi images ([#616]).

### Fixed

- Use [config-utils](https://github.com/stackabletech/config-utils/) for text-replacement of variables in configs.
  This fixes escaping problems, especially when you have special characters in your password ([#627]).
- Processing of corrupted log events fixed; If errors occur, the error
  messages are added to the log event ([#628]).

### Removed

- Removed support for `1.23.2` ([#639]).

[#616]: https://github.com/stackabletech/nifi-operator/pull/616
[#622]: https://github.com/stackabletech/nifi-operator/pull/622
[#627]: https://github.com/stackabletech/nifi-operator/pull/627
[#628]: https://github.com/stackabletech/nifi-operator/pull/628
[#639]: https://github.com/stackabletech/nifi-operator/pull/639
[#641]: https://github.com/stackabletech/nifi-operator/pull/641
[#642]: https://github.com/stackabletech/nifi-operator/pull/642

## [24.3.0] - 2024-03-20

### Added

- Various documentation of the CRD ([#537]).
- Document support for Apache Iceberg extensions ([#556]).
- Helm: support labels in values.yaml ([#560]).
- Support for NiFi `1.25.0` ([#571]).

### Changed

- A service for a single NiFi node is created for the reporting task to avoid JWT issues ([#571]).

[#537]: https://github.com/stackabletech/nifi-operator/pull/537
[#556]: https://github.com/stackabletech/nifi-operator/pull/556
[#560]: https://github.com/stackabletech/nifi-operator/pull/560
[#571]: https://github.com/stackabletech/nifi-operator/pull/571

## [23.11.0] - 2023-11-24

### Added

- Default stackableVersion to operator version. It is recommended to remove `spec.image.stackableVersion` from your custom resources ([#493]).
- Configuration overrides for the JVM security properties, such as DNS caching ([#497]).
- Support PodDisruptionBudgets ([#509]).
- Support for 1.23.2 ([#513]).
- Support graceful shutdown ([#528]).

### Changed

- `vector` `0.26.0` -> `0.33.0` ([#494], [#513]).
- `operator-rs` `0.44.0` -> `0.55.0` ([#493], [#498], [#509], [#513]).
- [BREAKING] Consolidated authentication config to a list of AuthenticationClasses ([#498]).
- Let secret-operator handle certificate conversion ([#505]).

### Removed

- [BREAKING] Removed crd support for nifi.security.allow.anonymous.authentication that was never actually used ([#498]).
- [BREAKING] Removed crd support for the auto generation of admin credentials (obsolete since the user now always has to provide an AuthenticationClass) ([#498]).
- Support for 1.15.x, 1.16.x, 1.18.x, 1.20.x ([#513]).

[#493]: https://github.com/stackabletech/nifi-operator/pull/493
[#494]: https://github.com/stackabletech/nifi-operator/pull/494
[#497]: https://github.com/stackabletech/nifi-operator/pull/497
[#498]: https://github.com/stackabletech/nifi-operator/pull/498
[#505]: https://github.com/stackabletech/nifi-operator/pull/505
[#509]: https://github.com/stackabletech/nifi-operator/pull/509
[#513]: https://github.com/stackabletech/nifi-operator/pull/513
[#528]: https://github.com/stackabletech/nifi-operator/pull/528

## [23.7.0] - 2023-07-14

### Added

- Added support for NiFi versions 1.20.0 and 1.21.0 ([#464]).
- Generate OLM bundle for Release 23.4.0 ([#467]).
- Missing CRD defaults for `status.conditions` field ([#471]).
- Set explicit resources on all containers ([#476]).
- Support podOverrides ([#483]).

### Changed

- `operator-rs` `0.40.2` -> `0.44.0` ([#461], [#486]).
- Use 0.0.0-dev product images for testing ([#463])
- Use testing-tools 0.2.0 ([#463])
- Added kuttl test suites ([#480])

### Fixed

- Use ou with spaces in LDAP tests ([#466]).
- Reporting task now escapes user and password input in case of whitespaces ([#466]).
- Increase the size limit of the log volume ([#486]).

[#461]: https://github.com/stackabletech/nifi-operator/pull/461
[#463]: https://github.com/stackabletech/nifi-operator/pull/463
[#464]: https://github.com/stackabletech/nifi-operator/pull/464
[#466]: https://github.com/stackabletech/nifi-operator/pull/466
[#467]: https://github.com/stackabletech/nifi-operator/pull/467
[#471]: https://github.com/stackabletech/nifi-operator/pull/471
[#476]: https://github.com/stackabletech/nifi-operator/pull/476
[#480]: https://github.com/stackabletech/nifi-operator/pull/480
[#483]: https://github.com/stackabletech/nifi-operator/pull/483
[#486]: https://github.com/stackabletech/nifi-operator/pull/486

## [23.4.0] - 2023-04-17

### Added

- Enabled logging and log aggregation ([#418])
- Deploy default and support custom affinities ([#436], [#451])
- Added the ability to mount extra volumes for files that may be needed for NiFi processors to work ([#434])
- Openshift compatibility ([#446]).
- Extend cluster resources for status and cluster operation (paused, stopped) ([#447])
- Cluster status conditions ([#448])

### Changed

- [BREAKING]: Renamed global `config` to `clusterConfig` ([#417])
- [BREAKING]: Moved `zookeeper_configmap_name` to `clusterConfig` ([#417])
- `operator-rs` `0.33.0` -> `0.40.2` ([#418], [#447], [#452])
- [BREAKING] Support specifying Service type.
  This enables us to later switch non-breaking to using `ListenerClasses` for the exposure of Services.
  This change is breaking, because - for security reasons - we default to the `cluster-internal` `ListenerClass`.
  If you need your cluster to be accessible from outside of Kubernetes you need to set `clusterConfig.listenerClass`
  to `external-unstable` ([#449]).

### Fixed

- Avoid empty log events dated to 1970-01-01 and improve the precision of the
  log event timestamps ([#452]).
- Fix `create-reporting-task` to support multiple rolegroups ([#453])
- Fix proxy hosts list missing an entry for the load-balanced Service ([#453])
- Remove hardcoded `kubernetes.io/os=linux` selector when determining list of valid proxy nodes ([#453])

[#417]: https://github.com/stackabletech/nifi-operator/pull/417
[#418]: https://github.com/stackabletech/nifi-operator/pull/418
[#434]: https://github.com/stackabletech/nifi-operator/pull/434
[#436]: https://github.com/stackabletech/nifi-operator/pull/436
[#446]: https://github.com/stackabletech/nifi-operator/pull/446
[#447]: https://github.com/stackabletech/nifi-operator/pull/447
[#448]: https://github.com/stackabletech/nifi-operator/pull/448
[#449]: https://github.com/stackabletech/nifi-operator/pull/449
[#451]: https://github.com/stackabletech/nifi-operator/pull/451
[#452]: https://github.com/stackabletech/nifi-operator/pull/452
[#453]: https://github.com/stackabletech/nifi-operator/pull/453

## [23.1.0] - 2023-01-23

### Changed

- Updated operator-rs to 0.31.0 ([#382], [#401], [#408])
- Do not run init container as root anymore and avoid chmod and chown ([#390])
- [BREAKING] Use Product image selection instead of version. `spec.version` has been replaced by `spec.image` ([#394])
- [BREAKING]: Removed tools image (reporting task job and init container) and replaced with NiFi product image. This means the latest stackable version has to be used in the product image selection ([#397])
- Fixed the RoleGroup `selector`. It was not used before. ([#401])
- Refactoring of authentication handling ([#408])

[#382]: https://github.com/stackabletech/nifi-operator/pull/382
[#390]: https://github.com/stackabletech/nifi-operator/pull/390
[#394]: https://github.com/stackabletech/nifi-operator/pull/394
[#397]: https://github.com/stackabletech/nifi-operator/pull/397
[#401]: https://github.com/stackabletech/nifi-operator/pull/401
[#408]: https://github.com/stackabletech/nifi-operator/pull/408

## [0.8.1] - 2022-11-10

### Changed

- Fixed a regression that made PVC configs mandatory in some cases ([#375])
- Updated stackable image versions ([#376])

[#375]: https://github.com/stackabletech/nifi-operator/pull/375
[#376]: https://github.com/stackabletech/nifi-operator/pull/376

## [0.8.0] - 2022-11-08

### Added

- Support for in-place NiFi cluster upgrades ([#323])
- Added default resource requests (memory and cpu) for NiFi pods ([#353])
- Added support for NiFi version 1.18.0 ([#360])

### Changed

- Updated operator-rs to 0.26.1 ([#371])
- NiFi repository sizes are now adjusted based on declared PVC sizes ([#371])

[#323]: https://github.com/stackabletech/nifi-operator/pull/323
[#353]: https://github.com/stackabletech/nifi-operator/pull/353
[#360]: https://github.com/stackabletech/nifi-operator/pull/360
[#371]: https://github.com/stackabletech/nifi-operator/pull/371

## [0.7.0] - 2022-09-06

### Added

- Add support for LDAP authentication ([#303], [#318])

### Changed

- Include chart name when installing with a custom release name ([#300], [#301]).
- Orphaned resources are deleted ([#319])
- Updated operator-rs to 0.25.0 ([#319], [#328])
- Operator will not error out any more if admin credential need to be generated but `auto_generate` is not set.
  Instead the pods are written but will stay in initializing state until the necessary secrets have been
  created. ([#319])

[#300]: https://github.com/stackabletech/nifi-operator/pull/300
[#301]: https://github.com/stackabletech/nifi-operator/pull/301
[#303]: https://github.com/stackabletech/nifi-operator/pull/303
[#318]: https://github.com/stackabletech/nifi-operator/pull/318
[#319]: https://github.com/stackabletech/nifi-operator/pull/319
[#328]: https://github.com/stackabletech/nifi-operator/pull/328

## [0.6.0] - 2022-06-30

### Added

- Reconciliation errors are now reported as Kubernetes events ([#218]).
- Use cli argument `watch-namespace` / env var `WATCH_NAMESPACE` to specify
  a single namespace to watch ([#223]).
- Enable prometheus metrics via a `Job`. This is done via a python script that creates a ReportingTask via the NiFi REST API in the `tools` docker image ([#230]).
- Monitoring scraping label prometheus.io/scrape: true ([#230]).

### Changed

- `operator-rs` `0.10.0` -> `0.15.0` ([#218], [#223], [#230]).
- [BREAKING] Specifying the product version has been changed to adhere to [ADR018](https://docs.stackable.tech/home/contributor/adr/ADR018-product_image_versioning.html) instead of just specifying the product version you will now have to add the Stackable image version as well, so `version: 3.5.8` becomes (for example) `version: 3.5.8-stackable0.1.0` ([#270])
- [BREAKING] CRD overhaul: Moved `authenticationConfig` to top level `config.authentication`. `SingleUser` now proper camelCase `singleUser`. `adminCredentialsSecret` now takes a String instead of `SecretReference` ([#277]).
- [BREAKING] CRD overhaul: Moved `sensitivePropertiesConfig` to top level `config.sensitiveProperties` ([#277]).

### Removed

- The `monitoring.rs` module which is obsolete ([#230]).

[#218]: https://github.com/stackabletech/nifi-operator/pull/218
[#223]: https://github.com/stackabletech/nifi-operator/pull/223
[#230]: https://github.com/stackabletech/nifi-operator/pull/230
[#270]: https://github.com/stackabletech/nifi-operator/pull/270
[#277]: https://github.com/stackabletech/nifi-operator/pull/277

## [0.5.0] - 2022-02-14

### Changed

- The ZooKeeper discovery now references config map name of ZNode ([#207]).
- `operator-rs` `0.9.0` → `0.10.0` ([#207]).

[#207]: https://github.com/stackabletech/nifi-operator/pull/207

## [0.4.0] - 2021-12-06

### Added

- Support for 1.15.0 ([#125])
- Sensitive property key is settable via a secret ([#125])

### Changed

- Removed support for 1.13.2 ([#125])
- Added/removed some default config settings that changed from 1.13 to 1.15 ([#125])
- `operator-rs` `0.3.0` → `0.4.0` ([#101]).
- `stackable-zookeeper-crd`: `0.4.1` → `0.5.0` ([#101]).
- Adapted pod image and container command to docker image ([#101]).
- Adapted documentation to represent new workflow with docker images ([#101]).

[#101]: https://github.com/stackabletech/nifi-operator/pull/101
[#125]: https://github.com/stackabletech/nifi-operator/pull/125

## [0.3.0] - 2021-10-27

### Added

- Added versioning code from operator-rs for up and downgrades ([#81]).
- Added `ProductVersion` to status ([#81]).
- Added `Condition` to status ([#81]).
- Use sticky scheduler ([#87])

### Changed

- `stackable-zookeeper-crd`: `0.3.0` → `0.4.1` ([#92]).
- `operator-rs`: `0.3.0` ([#92]).
- `kube-rs`: `0.58` → `0.60` ([#83]).
- `k8s-openapi` `0.12` → `0.13` and features: `v1_21` → `v1_22` ([#83]).
- `operator-rs` `0.2.1` → `0.2.2` ([#83]).

### Fixed

- Fixed a bug where `wait_until_crds_present` only reacted to the main CRD, not the commands ([#92]).

[#92]: https://github.com/stackabletech/nifi-operator/pull/92
[#83]: https://github.com/stackabletech/nifi-operator/pull/83
[#81]: https://github.com/stackabletech/nifi-operator/pull/81
[#87]: https://github.com/stackabletech/nifi-operator/pull/87

## [0.2.0] - 2021-09-14

### Changed

- **Breaking:** Repository structure was changed and the -server crate renamed to -binary. As part of this change the -server suffix was removed from both the package name for os packages and the name of the executable ([#72]).

[#72]: https://github.com/stackabletech/nifi-operator/pull/72

## [0.1.0] - 2021.09.07

### Added

- Initial release
