{{/*
Standardized labels for every Integrena Observability Platform resource.
*/}}
{{- define "integrena-observability.labels" -}}
helm.sh/chart: {{ printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
app.kubernetes.io/part-of: integrena-observability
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
{{- define "integrena-observability.image" -}}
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

{{- define "integrena-observability.podSecurityContext" -}}
runAsNonRoot: {{ .Values.security.runAsNonRoot }}
runAsUser: {{ .Values.security.runAsUser }}
runAsGroup: {{ .Values.security.runAsGroup }}
fsGroup: {{ .Values.security.fsGroup }}
seccompProfile:
  type: RuntimeDefault
{{- end -}}

{{- define "integrena-observability.containerSecurityContext" -}}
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

{{- define "integrena-observability.topologySpread" -}}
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
Shared rollout strategy & revision history policy for observability platform Deployments.
Pass "recreate": true for singleton scrapers or local SQLite mode to prevent overlap.
*/}}
{{- define "integrena-observability.deploymentStrategySpec" -}}
revisionHistoryLimit: 5
strategy:
  {{- if .recreate }}
  type: Recreate
  {{- else }}
  type: RollingUpdate
  rollingUpdate:
    maxUnavailable: 0
    maxSurge: 1
  {{- end }}
{{- end -}}

{{- define "integrena-observability.imagePullSecrets" -}}
{{- if .Values.global.imagePullSecrets }}
imagePullSecrets:
{{- range .Values.global.imagePullSecrets }}
  - name: {{ . | quote }}
{{- end }}
{{- end }}
{{- end -}}

{{- define "integrena-observability.netpol.egress.postgres" -}}
- to:
    {{- range .Values.security.databaseEgressCidrs }}
    - ipBlock:
        cidr: {{ . | quote }}
    {{- end }}
    - namespaceSelector:
        matchLabels:
          {{- toYaml .Values.security.platformNamespaceSelector | nindent 10 }}
  ports:
    - protocol: TCP
      port: 5432
{{- end -}}

{{- define "integrena-observability.netpol.egress.objectStore" -}}
- to:
    {{- range .Values.security.objectStoreEgressCidrs }}
    - ipBlock:
        cidr: {{ . | quote }}
    {{- end }}
    - namespaceSelector:
        matchLabels:
          {{- toYaml .Values.security.platformNamespaceSelector | nindent 10 }}
  ports:
    - protocol: TCP
      port: 443
    - protocol: TCP
      port: 9000
{{- end -}}

{{- define "integrena-observability.netpol.egress.cidrs" -}}
- to:
    {{- range .cidrs }}
    - ipBlock:
        cidr: {{ . | quote }}
    {{- end }}
  ports:
    {{- range .ports }}
    - protocol: TCP
      port: {{ . }}
    {{- end }}
{{- end -}}
