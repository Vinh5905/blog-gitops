{{- define "blogapp.tracingEnv" -}}
{{- $root := .root -}}
- name: JAVA_TOOL_OPTIONS
  value: "-javaagent:/app/opentelemetry-javaagent.jar"
- name: LOGGING_PATTERN_LEVEL
  value: "trace_id=%mdc{trace_id} span_id=%mdc{span_id} trace_flags=%mdc{trace_flags} %5p"
- name: OTEL_SERVICE_NAME
  value: {{ .serviceName | quote }}
- name: OTEL_EXPORTER_OTLP_ENDPOINT
  value: {{ required "tracing.endpoint is required when tracing is enabled" $root.Values.tracing.endpoint | quote }}
- name: OTEL_EXPORTER_OTLP_PROTOCOL
  value: "http/protobuf"
- name: OTEL_TRACES_EXPORTER
  value: "otlp"
- name: OTEL_METRICS_EXPORTER
  value: "none"
- name: OTEL_LOGS_EXPORTER
  value: "none"
- name: OTEL_PROPAGATORS
  value: "tracecontext,baggage"
- name: OTEL_TRACES_SAMPLER
  value: "parentbased_traceidratio"
- name: OTEL_TRACES_SAMPLER_ARG
  value: {{ $root.Values.tracing.samplingRatio | quote }}
- name: OTEL_RESOURCE_ATTRIBUTES
  value: {{ printf "deployment.environment.name=%s,k8s.namespace.name=%s" (required "tracing.environment is required when tracing is enabled" $root.Values.tracing.environment) $root.Release.Namespace | quote }}
{{- end -}}
{{/*
Render revision-specific Prometheus analysis before promotion.
*/}}
{{- define "blogapp.prePromotionAnalysis" -}}
{{- $monitoring := .root.Values.monitoring -}}
{{- $analysis := $monitoring.prePromotionAnalysis -}}
{{- if and $monitoring.enabled $analysis.enabled (has .service $analysis.services) }}
prePromotionAnalysis:
  templates:
    - templateName: blogapp-revision-metrics
  args:
    - name: service
      value: {{ .service | quote }}
    - name: revision
      valueFrom:
        podTemplateHashValue: Latest
{{- end }}
{{- end }}

{{/* Balance dev app pods and prefer another host for siblings, including Blue/Green. */}}
{{- define "blogapp.placement" -}}
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: kubernetes.io/hostname
    whenUnsatisfiable: ScheduleAnyway
    labelSelector:
      matchExpressions:
        - key: app
          operator: In
          values: [api-gateway-server, blog-client, commentservice, postservice, userauthservice]
affinity:
  podAntiAffinity:
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 100
        podAffinityTerm:
          topologyKey: kubernetes.io/hostname
          labelSelector:
            matchLabels:
              app: {{ . | quote }}
{{- end }}
