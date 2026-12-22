{{/*
Shared NetworkPolicy egress stanzas eliminating copy-paste drift across cell bulkheads.
Every rule explicitly specifies a `to:` peer block (never peerless `- ports:`).
*/}}
{{- define "integrena-cell.netpol.egress.postgres" -}}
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

{{- define "integrena-cell.netpol.egress.objectStore" -}}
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

{{- define "integrena-cell.netpol.egress.kafka" -}}
- to:
    {{- range .Values.security.kafkaEgressCidrs }}
    - ipBlock:
        cidr: {{ . | quote }}
    {{- end }}
    - namespaceSelector:
        matchLabels:
          {{- toYaml .Values.security.platformNamespaceSelector | nindent 10 }}
  ports:
    - protocol: TCP
      port: 9092
    - protocol: TCP
      port: 9093
    - protocol: TCP
      port: 9094
    - protocol: TCP
      port: 9098
{{- end -}}

{{- define "integrena-cell.netpol.egress.temporal" -}}
- to:
    - namespaceSelector:
        matchLabels:
          {{- toYaml .Values.security.platformNamespaceSelector | nindent 10 }}
  ports:
    - protocol: TCP
      port: 7233
{{- end -}}

{{- define "integrena-cell.netpol.egress.otel" -}}
- to:
    - namespaceSelector:
        matchLabels:
          {{- toYaml .Values.security.observabilityNamespaceSelector | nindent 10 }}
    {{- if .Values.observability.otelCollector.enabled }}
    - podSelector:
        matchLabels:
          app.kubernetes.io/name: integrena-otel-collector
          app.kubernetes.io/instance: {{ .Release.Name }}
    {{- end }}
  ports:
    - protocol: TCP
      port: 4317
    - protocol: TCP
      port: 4318
{{- end -}}

{{- define "integrena-cell.netpol.egress.polaris" -}}
- to:
    - podSelector:
        matchLabels:
          app.kubernetes.io/name: integrena-polaris
          app.kubernetes.io/instance: {{ .Release.Name }}
    - namespaceSelector:
        matchLabels:
          {{- toYaml .Values.security.platformNamespaceSelector | nindent 10 }}
  ports:
    - protocol: TCP
      port: {{ .Values.optionalComponents.polarisIcebergCatalog.servicePort }}
{{- end -}}

{{- define "integrena-cell.netpol.egress.cidrs" -}}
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
