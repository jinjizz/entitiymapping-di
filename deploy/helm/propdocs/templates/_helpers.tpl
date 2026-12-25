{{- define "propdocs.name" -}}{{ .Release.Name | trunc 40 | trimSuffix "-" }}{{- end }}

{{- define "propdocs.labels" -}}
helm.sh/chart: {{ .root.Chart.Name }}-{{ .root.Chart.Version }}
app.kubernetes.io/version: {{ .root.Chart.AppVersion | quote }}
app.kubernetes.io/managed-by: {{ .root.Release.Service }}
{{ include "propdocs.selector" . }}
{{- end }}

{{- define "propdocs.selector" -}}
app.kubernetes.io/part-of: propdocs
app.kubernetes.io/instance: {{ .root.Release.Name }}
app.kubernetes.io/component: {{ .component }}
{{- end }}

{{- /* The console's image is called admin. */}}
{{- define "propdocs.image" -}}
{{ with .root.Values.image.registry }}{{ . }}/{{ end }}propdocs-{{ eq .component "console" | ternary "admin" .component }}:{{ .root.Values.image.tag | default .root.Chart.AppVersion }}
{{- end }}

{{- define "propdocs.secretName" -}}
{{ required "existingSecret: name the Secret with database-url, secret-key and service-token (docs/KUBERNETES.md)" .Values.existingSecret }}
{{- end }}

{{- /* A name in full: nginx and KEDA do not use the pod's search domains. */}}
{{- define "propdocs.host" -}}
{{ include "propdocs.name" .root }}-{{ .component }}.{{ .root.Release.Namespace }}.svc.{{ .root.Values.clusterDomain }}
{{- end }}

{{- define "propdocs.secretEnv" -}}
- name: {{ .name }}
  valueFrom:
    secretKeyRef: { name: {{ include "propdocs.secretName" .root }}, key: {{ .key }}{{ if .optional }}, optional: true{{ end }} }
{{- end }}

{{- /* Settings and secrets of a Python service. Each gets only the secrets it uses. `extra` overrides `config`. */}}
{{- define "propdocs.env" -}}
{{- $root := .root }}
{{- $name := include "propdocs.name" $root }}
{{- $common := dict
  "PDR_ENVIRONMENT" $root.Values.environment
  "PDR_MANAGE_SCHEMA" "false"
  "PDR_WEBSITE_PUBLIC_URL" (printf "https://%s" $root.Values.hosts.website)
  "PDR_ADMIN_PUBLIC_URL" (printf "https://%s" $root.Values.hosts.console)
  "PDR_API_PUBLIC_URL" (printf "https://%s" $root.Values.hosts.api)
  "PDR_SESSION_COOKIE_SECURE" "true"
  "PDR_SEARCH_SERVICE_URL" (printf "http://%s-search:8100" $name)
  "PDR_CONNECTORS_MCP_URL" (printf "http://%s-connectors:8200/mcp" $name)
  "PDR_ALLOWED_HOSTS" (printf "[\"%s-connectors:*\",\"localhost:*\"]" $name)
  "PDR_VAR_DIR" "/data"
  "PDR_CONNECTOR_ROOT" "/data/shared_drives"
  "WEB_CONCURRENCY" "1" }}
{{- range $key, $value := mergeOverwrite $common $root.Values.config (.extra | default dict) }}
- name: {{ $key }}
  value: {{ $value | quote }}
{{- end }}
{{ include "propdocs.secretEnv" (dict "root" $root "name" "PDR_DATABASE_URL" "key" (.databaseKey | default "database-url")) }}
{{ include "propdocs.secretEnv" (dict "root" $root "name" "PDR_SERVICE_TOKEN" "key" "service-token") }}
{{- if eq .component "search" }}
{{ include "propdocs.secretEnv" (dict "root" $root "name" "PDR_OPENSEARCH_PASSWORD" "key" "opensearch-password" "optional" true) }}
{{- else }}
{{ include "propdocs.secretEnv" (dict "root" $root "name" "PDR_SECRET_KEY" "key" "secret-key") }}
{{ include "propdocs.secretEnv" (dict "root" $root "name" "PDR_SECRET_KEY_PREVIOUS" "key" "secret-key-previous" "optional" true) }}
{{- end }}
{{- if has .component (list "backend" "engine") }}
{{ include "propdocs.secretEnv" (dict "root" $root "name" "PDR_S3_ACCESS_KEY" "key" "s3-access-key" "optional" true) }}
{{ include "propdocs.secretEnv" (dict "root" $root "name" "PDR_S3_SECRET_KEY" "key" "s3-secret-key" "optional" true) }}
{{ include "propdocs.secretEnv" (dict "root" $root "name" "PDR_CACHE_URL" "key" "cache-url" "optional" true) }}
{{- end }}
{{- end }}

{{- /* The "restricted" pod security standard. */}}
{{- define "propdocs.podSecurity" -}}
automountServiceAccountToken: false
securityContext:
  runAsNonRoot: true
  runAsUser: {{ .user | default 10001 }}
  runAsGroup: {{ .user | default 10001 }}
  fsGroup: {{ .user | default 10001 }}
  fsGroupChangePolicy: OnRootMismatch
  seccompProfile: { type: RuntimeDefault }
{{- with .root.Values.image.pullSecrets }}
imagePullSecrets: {{ toYaml . | nindent 2 }}
{{- end }}
{{- with .root.Values.nodeSelector }}
nodeSelector: {{ toYaml . | nindent 2 }}
{{- end }}
{{- with .root.Values.tolerations }}
tolerations: {{ toYaml . | nindent 2 }}
{{- end }}
{{- end }}

{{- define "propdocs.containerSecurity" -}}
securityContext:
  allowPrivilegeEscalation: false
  readOnlyRootFilesystem: true
  capabilities: { drop: [ALL] }
{{- end }}

{{- /* Copies on different nodes, and zones where there are any. */}}
{{- define "propdocs.spread" -}}
topologySpreadConstraints:
{{- range list "topology.kubernetes.io/zone" "kubernetes.io/hostname" }}
  - maxSkew: 1
    topologyKey: {{ . }}
    whenUnsatisfiable: ScheduleAnyway
    labelSelector:
      matchLabels: {{ include "propdocs.selector" $ | nindent 8 }}
{{- end }}
{{- end }}

{{- /* The load balancer needs a moment to hear that a pod is leaving; keep answering until it has. */}}
{{- define "propdocs.preStop" -}}
lifecycle:
  preStop: { exec: { command: [sleep, "8"] } }
{{- end }}
