{{/*
Standardized labels for every Integrena Cell resource.
*/}}
{{- define "integrena-cell.labels" -}}
helm.sh/chart: {{ printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
app.kubernetes.io/part-of: integrena-cell
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
app.kubernetes.io/instance: {{ .Release.Name }}
integrena.io/cell-id: {{ .Values.global.cellId | quote }}
integrena.io/tenancy-mode: {{ .Values.global.tenancyMode | quote }}
integrena.io/env: {{ .Values.global.env | quote }}
{{- with .Values.global.commonLabels }}
{{ toYaml . }}
{{- end }}
{{- end -}}

{{/*
Resolve immutable container image reference (digest-pinned when .digest is provided).
Precedence: global.airgapMirrorRegistry > image.registry > global.imageRegistry.
*/}}
{{- define "integrena-cell.image" -}}
{{- $mirror := (.airgapMirror | default "") | trimSuffix "/" -}}
{{- $imgReg := (.image.registry | default "") | trimSuffix "/" -}}
{{- $defaultReg := .registry | trimSuffix "/" -}}
{{- $resolvedReg := $defaultReg -}}
{{- if $mirror -}}
{{- $resolvedReg = $mirror -}}
{{- else if $imgReg -}}
{{- $resolvedReg = $imgReg -}}
{{- end -}}
{{- $repo := .image.repository -}}
{{- if .image.digest -}}
{{- printf "%s/%s@%s" $resolvedReg $repo .image.digest -}}
{{- else -}}
{{- printf "%s/%s:%s" $resolvedReg $repo .image.tag -}}
{{- end -}}
{{- end -}}

{{/*
Strict NERC-CIP / Kubernetes Restricted PodSecurityContext.
*/}}
{{- define "integrena-cell.podSecurityContext" -}}
runAsNonRoot: {{ .Values.security.runAsNonRoot }}
runAsUser: {{ .Values.security.runAsUser }}
runAsGroup: {{ .Values.security.runAsGroup }}
fsGroup: {{ .Values.security.fsGroup }}
seccompProfile:
  type: RuntimeDefault
{{- end -}}

{{/*
Strict NERC-CIP / Kubernetes Restricted ContainerSecurityContext.
*/}}
{{- define "integrena-cell.containerSecurityContext" -}}
allowPrivilegeEscalation: false
readOnlyRootFilesystem: {{ .Values.security.readOnlyRootFilesystem }}
runAsNonRoot: {{ .Values.security.runAsNonRoot }}
runAsUser: {{ .Values.security.runAsUser }}
runAsGroup: {{ .Values.security.runAsGroup }}
capabilities:
  drop:
    - ALL
seccompProfile:
  type: RuntimeDefault
{{- end -}}

{{/*
Shared CellSettings environment variables matching integrena CellSettings.from_env() 1:1.
*/}}
{{- define "integrena-cell.commonEnv" -}}
- name: INTEGRENA_INSTANCE_ID
  value: {{ .Values.global.cellId | quote }}
- name: INTEGRENA_TENANCY_MODE
  value: {{ .Values.global.tenancyMode | quote }}
{{- if or (eq .Values.global.tenancyMode "multi_tenant") (and .Values.global.mtAppSlug (ne .Values.global.mtAppSlug "platform")) }}
- name: INTEGRENA_MT_APP_SLUG
  value: {{ .Values.global.mtAppSlug | default "platform" | quote }}
{{- end }}
- name: INTEGRENA_ENV
  value: {{ .Values.global.env | quote }}
- name: INTEGRENA_CELL_ORG_UNIT_ID
  value: {{ .Values.global.cellOrgUnitId | quote }}
- name: INTEGRENA_ENABLED_MODULES
  value: {{ .Values.global.enabledModules | default "" | quote }}
- name: INTEGRENA_TEMPORAL_ADDRESS
  value: {{ .Values.endpoints.temporalAddress | quote }}
- name: INTEGRENA_TEMPORAL_NAMESPACE
  value: {{ .Values.endpoints.temporalNamespace | quote }}
- name: INTEGRENA_KAFKA_BOOTSTRAP_SERVERS
  value: {{ .Values.endpoints.kafkaBootstrapServers | quote }}
- name: INTEGRENA_OBJECT_STORE_SCHEME
  value: {{ .Values.endpoints.objectStoreScheme | default "s3" | quote }}
- name: INTEGRENA_OBJECT_STORE_ENDPOINT
  value: {{ .Values.endpoints.objectStoreEndpoint | quote }}
- name: INTEGRENA_OBJECT_STORE_BUCKET
  value: {{ .Values.endpoints.objectStoreBucket | quote }}
- name: INTEGRENA_OBJECT_STORE_ALLOW_HTTP
  value: {{ .Values.endpoints.objectStoreAllowHttp | quote }}
- name: INTEGRENA_ICEBERG_REST_URI
  value: {{ .Values.endpoints.icebergRestUri | quote }}
- name: INTEGRENA_CLICKHOUSE_ENABLED
  value: {{ .Values.optionalComponents.clickhouseHotSink.enabled | quote }}
{{- if .Values.optionalComponents.clickhouseHotSink.enabled }}
- name: INTEGRENA_CLICKHOUSE_URL
  value: {{ .Values.endpoints.clickhouseUrl | quote }}
{{- end }}
- name: INTEGRENA_OIDC_ISSUER_URL
  value: {{ .Values.endpoints.oidcIssuerUrl | quote }}
- name: INTEGRENA_OIDC_JWKS_URI
  value: {{ .Values.endpoints.oidcJwksUri | quote }}
- name: INTEGRENA_OIDC_AUDIENCE
  value: {{ .Values.endpoints.oidcAudience | quote }}
- name: INTEGRENA_TRUSTED_PROXY_CIDRS
  value: {{ .Values.endpoints.trustedProxyCidrs | quote }}
- name: INTEGRENA_EGRESS_ALLOW_PRIVATE_IPS
  value: {{ .Values.endpoints.egressAllowPrivateIps | default false | quote }}
{{- if .Values.endpoints.egressAllowedHosts }}
- name: INTEGRENA_EGRESS_ALLOWED_HOSTS
  value: {{ .Values.endpoints.egressAllowedHosts | quote }}
{{- end }}
{{- if .Values.endpoints.egressAllowedCidrs }}
- name: INTEGRENA_EGRESS_ALLOWED_CIDRS
  value: {{ .Values.endpoints.egressAllowedCidrs | quote }}
{{- end }}
{{- if .Values.authzManifest.enabled }}
- name: INTEGRENA_AUTHZ_MANIFEST_PATH
  value: "/etc/integrena/authz/manifest.json"
{{- end }}
- name: INTEGRENA_SECRETS_DIR
  value: "/var/run/integrena/secrets"
{{- if .Values.endpoints.otelExporterOtlpEndpoint }}
- name: OTEL_EXPORTER_OTLP_ENDPOINT
  value: {{ .Values.endpoints.otelExporterOtlpEndpoint | quote }}
{{- end }}
- name: INTEGRENA_DATABASE_URL
  valueFrom:
    secretKeyRef:
      name: {{ .Values.externalSecrets.databaseSecretName | quote }}
      key: database_url
- name: INTEGRENA_DB_POOL_SIZE
  value: {{ .Values.database.pool.size | quote }}
- name: INTEGRENA_DB_MAX_OVERFLOW
  value: {{ .Values.database.pool.maxOverflow | quote }}
- name: INTEGRENA_DB_POOL_RECYCLE_SECONDS
  value: {{ .Values.database.pool.recycleSeconds | quote }}
- name: INTEGRENA_DB_POOL_TIMEOUT_SECONDS
  value: {{ .Values.database.pool.timeoutSeconds | quote }}
- name: INTEGRENA_DB_COMMAND_TIMEOUT_SECONDS
  value: {{ .Values.database.pool.commandTimeoutSeconds | quote }}
{{- if not (kindIs "invalid" .Values.database.pool.statementCacheSize) }}
- name: INTEGRENA_DB_STATEMENT_CACHE_SIZE
  value: {{ .Values.database.pool.statementCacheSize | quote }}
{{- end }}
{{- if eq .Values.global.tenancyMode "multi_tenant" }}
- name: INTEGRENA_CONTROL_PLANE_DATABASE_URL
  valueFrom:
    secretKeyRef:
      name: {{ .Values.externalSecrets.controlPlaneDatabaseSecretName | quote }}
      key: control_plane_database_url
{{- end }}
{{- end -}}

{{/*
Spread worker replicas across nodes so a single node failure cannot take down a bulkhead.
*/}}
{{- define "integrena-cell.topologySpread" -}}
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: kubernetes.io/hostname
    whenUnsatisfiable: ScheduleAnyway
    labelSelector:
      matchLabels:
        app.kubernetes.io/name: {{ .name }}
        app.kubernetes.io/instance: {{ .instance }}
{{- end -}}

{{/*
Shared zero-downtime rollout policy for stateless Utility Cell Deployments.
*/}}
{{- define "integrena-cell.rollingUpdateSpec" -}}
revisionHistoryLimit: 3
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxUnavailable: 0
    maxSurge: 1
{{- end -}}

{{/*
Optional imagePullSecrets stanza.
*/}}
{{- define "integrena-cell.imagePullSecrets" -}}
{{- if .Values.global.imagePullSecrets }}
imagePullSecrets:
{{- range .Values.global.imagePullSecrets }}
  - name: {{ . | quote }}
{{- end }}
{{- end }}
{{- end -}}

{{/*
Scoped Kafka TLS/mTLS & SASL auth env vars mounted ONLY on Kafka-capable pods (api + stream-worker).
Matches core/platform/pubsub build_kafka_security_config_from_env() 1:1.
*/}}
{{- define "integrena-cell.kafkaAuthEnv" -}}
{{- if not (empty (trim .Values.endpoints.kafkaBootstrapServers)) }}
{{- $proto := .Values.endpoints.kafkaSecurityProtocol | default "SSL" }}
- name: INTEGRENA_KAFKA_SECURITY_PROTOCOL
  value: {{ $proto | quote }}
{{- if .Values.endpoints.kafkaMtlsEnabled }}
- name: INTEGRENA_KAFKA_CA_FILE
  value: "/var/run/integrena/kafka-tls/ca.crt"
- name: INTEGRENA_KAFKA_CERT_FILE
  value: "/var/run/integrena/kafka-tls/client.crt"
- name: INTEGRENA_KAFKA_KEY_FILE
  value: "/var/run/integrena/kafka-tls/client.key"
{{- end }}
{{- if or (eq $proto "SASL_SSL") (eq $proto "SASL_PLAINTEXT") }}
- name: INTEGRENA_KAFKA_SASL_MECHANISM
  value: {{ .Values.endpoints.kafkaSaslMechanism | quote }}
{{- if ne .Values.endpoints.kafkaSaslMechanism "OAUTHBEARER" }}
- name: INTEGRENA_KAFKA_SASL_USERNAME
  valueFrom:
    secretKeyRef:
      name: {{ .Values.externalSecrets.kafkaSaslSecretName | quote }}
      key: username
- name: INTEGRENA_KAFKA_SASL_PASSWORD
  valueFrom:
    secretKeyRef:
      name: {{ .Values.externalSecrets.kafkaSaslSecretName | quote }}
      key: password
{{- end }}
{{- end }}
{{- end }}
{{- end -}}

{{/*
Read-only tmpfs volumeMount for Kafka mTLS client certificate + CA bundle (api + stream-worker only).
*/}}
{{- define "integrena-cell.kafkaTlsVolumeMount" -}}
{{- if and (not (empty (trim .Values.endpoints.kafkaBootstrapServers))) .Values.endpoints.kafkaMtlsEnabled }}
- name: kafka-tls-certs
  mountPath: /var/run/integrena/kafka-tls
  readOnly: true
{{- end }}
{{- end -}}

{{/*
Read-only Secret volume for Kafka mTLS client certificate + CA bundle (api + stream-worker only).
*/}}
{{- define "integrena-cell.kafkaTlsVolume" -}}
{{- if and (not (empty (trim .Values.endpoints.kafkaBootstrapServers))) .Values.endpoints.kafkaMtlsEnabled }}
- name: kafka-tls-certs
  secret:
    secretName: {{ .Values.externalSecrets.kafkaMtlsSecretName | quote }}
    optional: {{ not .Values.externalSecrets.enabled }}
{{- end }}
{{- end -}}
