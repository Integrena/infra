{{/*
Single-source-of-truth OpenTelemetry Collector Gateway config (consumed by both ConfigMap and checksum/config).
*/}}
{{- define "integrena-observability.otelCollectorConfig" -}}
{{- $otel := .Values.otelCollector -}}
{{- $ksm := .Values.kubeStateMetrics -}}
{{- $clusterName := .Values.global.clusterName | default (printf "%s-%s" .Values.global.cellId .Values.global.env) -}}
{{- $o2Endpoint := $otel.openobserveEndpoint | default (printf "http://%s-openobserve:%d/api/default" .Release.Name (int .Values.openobserve.servicePort)) -}}
{{- $ksmTarget := "" -}}
{{- if $ksm.enabled -}}
{{- $ksmTarget = printf "%s-kube-state-metrics:8080" .Release.Name -}}
{{- else if $ksm.externalEndpoint -}}
{{- $ksmTarget = $ksm.externalEndpoint -}}
{{- end -}}
{{- $hasPromScrape := or (and $otel.enableKubernetesMetrics (ne $ksmTarget "")) $otel.enableFluxMetrics (gt (len $otel.scrapeTargets) 0) -}}
extensions:
  health_check:
    endpoint: 0.0.0.0:13133

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318
  {{- if $hasPromScrape }}
  prometheus:
    config:
      scrape_configs:
        {{- if and $otel.enableKubernetesMetrics (ne $ksmTarget "") }}
        - job_name: kube-state-metrics
          scrape_interval: 30s
          metrics_path: /metrics
          static_configs:
            - targets: [{{ $ksmTarget | quote }}]
        {{- end }}
        {{- if $otel.enableFluxMetrics }}
        - job_name: flux-controllers
          scrape_interval: 30s
          metrics_path: /metrics
          kubernetes_sd_configs:
            - role: pod
              namespaces:
                names: [{{ $otel.fluxNamespace | default "flux-system" | quote }}]
          relabel_configs:
            - source_labels: [__meta_kubernetes_pod_container_port_name]
              action: keep
              regex: http-prom
            - source_labels: [__meta_kubernetes_pod_label_app]
              target_label: flux_controller
        {{- end }}
        {{- range $otel.scrapeTargets }}
        - job_name: {{ .name | quote }}
          scrape_interval: {{ .scrapeInterval | default "30s" }}
          metrics_path: {{ .metricsPath | default "/metrics" | quote }}
          scheme: {{ .scheme | default "http" }}
          static_configs:
            - targets:
                {{- range .targets }}
                - {{ . | quote }}
                {{- end }}
        {{- end }}
  {{- end }}
  {{- if $otel.enableKubernetesMetrics }}
  # Single source of truth for K8s events + non-sensitive live object metadata (ZERO secrets/configmaps).
  k8sobjects:
    objects:
      - name: events
        mode: watch
        group: events.k8s.io
      - name: nodes
        mode: watch
      - name: namespaces
        mode: watch
      - name: pods
        mode: watch
      - name: services
        mode: watch
      - name: persistentvolumeclaims
        mode: watch
      - name: deployments
        mode: watch
        group: apps
      - name: daemonsets
        mode: watch
        group: apps
      - name: replicasets
        mode: watch
        group: apps
      - name: statefulsets
        mode: watch
        group: apps
      - name: jobs
        mode: watch
        group: batch
      - name: cronjobs
        mode: watch
        group: batch
      - name: horizontalpodautoscalers
        mode: watch
        group: autoscaling
  {{- end }}

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 384
    spike_limit_mib: 96
  k8sattributes:
    auth_type: serviceAccount
    passthrough: false
    extract:
      metadata:
        - k8s.pod.name
        - k8s.pod.uid
        - k8s.deployment.name
        - k8s.namespace.name
        - k8s.node.name
  resource/cell:
    attributes:
      - key: k8s.cluster.name
        value: {{ $clusterName | quote }}
        action: upsert
      - key: integrena.cell_id
        value: {{ .Values.global.cellId | quote }}
        action: upsert
      - key: integrena.tenancy_mode
        value: {{ .Values.global.tenancyMode | quote }}
        action: upsert
      - key: deployment.environment
        value: {{ .Values.global.env | quote }}
        action: upsert
  {{- if $otel.enableKubernetesMetrics }}
  # Hexagonal OpenObserve adapter: translates OTel k8sobjects into OpenObserve k8s_events schema at the sink boundary.
  transform/k8s_events:
    error_mode: ignore
    log_statements:
      - context: resource
        statements:
          - set(attributes["k8s.cluster"], {{ $clusterName | quote }})
      - context: log
        statements:
          - set(attributes["event_name"], body["object"]["metadata"]["name"]) where IsMap(body) and IsMap(body["object"]) and IsMap(body["object"]["metadata"]) and body["object"]["metadata"]["name"] != nil
          - set(attributes["k8s.namespace.name"], body["object"]["metadata"]["namespace"]) where IsMap(body) and IsMap(body["object"]) and IsMap(body["object"]["metadata"]) and body["object"]["metadata"]["namespace"] != nil
  {{- end }}
  batch:
    timeout: 2s
    send_batch_size: 1024

exporters:
  otlphttp/openobserve:
    endpoint: {{ $o2Endpoint | quote }}
    headers:
      Authorization: "Basic ${env:OPENOBSERVE_BASIC_AUTH}"
      organization: "default"
      stream-name: "default"
  otlphttp/openobserve_k8s_events:
    endpoint: {{ $o2Endpoint | quote }}
    headers:
      Authorization: "Basic ${env:OPENOBSERVE_BASIC_AUTH}"
      organization: "default"
      stream-name: "k8s_events"

service:
  extensions: [health_check]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, k8sattributes, resource/cell, batch]
      exporters: [otlphttp/openobserve]
    metrics:
      receivers: [otlp{{- if $hasPromScrape }}, prometheus{{- end }}]
      processors: [memory_limiter, k8sattributes, resource/cell, batch]
      exporters: [otlphttp/openobserve]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, k8sattributes, resource/cell, batch]
      exporters: [otlphttp/openobserve]
    {{- if $otel.enableKubernetesMetrics }}
    logs/k8s_events:
      receivers: [k8sobjects]
      processors: [memory_limiter, resource/cell, transform/k8s_events, batch]
      exporters: [otlphttp/openobserve_k8s_events]
    {{- end }}
{{- end -}}

{{/*
Single-source-of-truth OpenTelemetry Node Agent DaemonSet config (consumed by both ConfigMap and checksum/config).
*/}}
{{- define "integrena-observability.otelNodeAgentConfig" -}}
{{- $otel := .Values.otelCollector -}}
{{- $agent := $otel.nodeAgent -}}
{{- $clusterName := .Values.global.clusterName | default (printf "%s-%s" .Values.global.cellId .Values.global.env) -}}
{{- $o2Endpoint := $otel.openobserveEndpoint | default (printf "http://%s-openobserve:%d/api/default" .Release.Name (int .Values.openobserve.servicePort)) -}}
extensions:
  health_check:
    endpoint: 0.0.0.0:13133

receivers:
  kubeletstats:
    collection_interval: 30s
    auth_type: serviceAccount
    endpoint: "https://${env:K8S_NODE_IP}:10250"
    ca_file: /var/run/secrets/kubernetes.io/serviceaccount/ca.crt
    insecure_skip_verify: {{ $agent.kubeletInsecureSkipVerify }}
    metric_groups: [node, pod, container, volume]
  {{- if $agent.enableHostPodLogs }}
  filelog:
    include:
      - /var/log/pods/*/*/*.log
    exclude:
      - /var/log/pods/*/otel-node-agent/*.log
    start_at: end
    include_file_path: true
    operators:
      - type: container
        id: container-parser
      - type: json_parser
        id: json-stdout-parser
        if: 'body matches "^\\{"'
        parse_from: body
        on_error: send_quiet
  {{- end }}

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 256
    spike_limit_mib: 64
  k8sattributes:
    auth_type: serviceAccount
    passthrough: false
    extract:
      metadata:
        - k8s.pod.name
        - k8s.pod.uid
        - k8s.deployment.name
        - k8s.namespace.name
        - k8s.node.name
  resource/cell:
    attributes:
      - key: k8s.cluster.name
        value: {{ $clusterName | quote }}
        action: upsert
      - key: integrena.cell_id
        value: {{ .Values.global.cellId | quote }}
        action: upsert
      - key: integrena.tenancy_mode
        value: {{ .Values.global.tenancyMode | quote }}
        action: upsert
      - key: deployment.environment
        value: {{ .Values.global.env | quote }}
        action: upsert
  batch:
    timeout: 2s
    send_batch_size: 1024

exporters:
  otlphttp/openobserve:
    endpoint: {{ $o2Endpoint | quote }}
    headers:
      Authorization: "Basic ${env:OPENOBSERVE_BASIC_AUTH}"
      organization: "default"
      stream-name: "default"

service:
  extensions: [health_check]
  pipelines:
    metrics:
      receivers: [kubeletstats]
      processors: [memory_limiter, k8sattributes, resource/cell, batch]
      exporters: [otlphttp/openobserve]
    {{- if $agent.enableHostPodLogs }}
    logs:
      receivers: [filelog]
      processors: [memory_limiter, k8sattributes, resource/cell, batch]
      exporters: [otlphttp/openobserve]
    {{- end }}
{{- end -}}
