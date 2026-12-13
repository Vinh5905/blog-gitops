#!/usr/bin/env ruby
require 'yaml'
require 'open3'

root = File.expand_path('..', __dir__)
Dir.chdir(root)
rendered, error, status = Open3.capture3('kubectl', 'kustomize', 'platform/manifests/dev/cloudflared')
abort(error) unless status.success?
documents = YAML.load_stream(rendered)
def check(condition, message)
  abort(message) unless condition
end

check(documents.map { |d| d['kind'] }.sort == ['Deployment', 'ServiceAccount'],
      'Connector must not render a Secret, exposed Service or RBAC resource.')
check(documents.all? { |d| d.dig('metadata', 'namespace') == 'cloudflare-tunnel' },
      'Connector resources must stay in cloudflare-tunnel.')
deployment = documents.find { |d| d['kind'] == 'Deployment' }
pod = deployment.dig('spec', 'template', 'spec')
container = pod.fetch('containers').fetch(0)
check(pod['automountServiceAccountToken'] == false, 'Kubernetes API token must not be mounted.')
check(container.fetch('image').match?(/@sha256:[a-f0-9]{64}\z/), 'Image must be pinned by digest.')
check(container.fetch('args').include?('--token-file') && !container.fetch('args').include?('--token'),
      'Use a mounted token file, never an inline token argument.')
check(!container.key?('env') && !container.key?('envFrom'), 'Token must not be embedded in environment variables.')
check(pod.fetch('volumes').all? { |v| !v.key?('hostPath') }, 'Host paths must not be mounted.')
check(pod.fetch('volumes').any? { |v| v.dig('secret', 'secretName') == 'cloudflared-token' },
      'Expected token Secret reference is missing.')
check(container.dig('securityContext', 'readOnlyRootFilesystem') == true &&
      container.dig('securityContext', 'allowPrivilegeEscalation') == false &&
      pod.dig('securityContext', 'runAsNonRoot') == true, 'Connector must run with restricted permissions.')
check(container.dig('readinessProbe', 'httpGet', 'path') == '/ready', 'Readiness must check tunnel connectivity.')
check(container.dig('livenessProbe', 'tcpSocket'), 'Liveness must permit reconnection during tunnel outages.')
check(container.dig('resources', 'requests') && container.dig('resources', 'limits'), 'Set requests and limits.')

application = YAML.safe_load(File.read('platform/applications/dev/platform-cloudflared-dev.yml'))
check(!application.dig('spec', 'syncPolicy').key?('automated'), 'First sync must remain manual.')
check(application.dig('spec', 'source', 'path') == 'platform/manifests/dev/cloudflared',
      'Encrypted backup directory must not be rendered as plain Kubernetes manifests.')
project = YAML.safe_load(File.read('projects/cloudflare-tunnel-dev.yml'))
check(project.dig('spec', 'destinations').map { |d| d['namespace'] } == ['cloudflare-tunnel'],
      'Project must restrict the destination namespace.')
check(project.dig('spec', 'namespaceResourceWhitelist').map { |r| r['kind'] }.sort == ['Deployment', 'ServiceAccount'],
      'Project must not grant Secret or RBAC management.')
secret = YAML.safe_load(File.read('secrets/dev/cloudflared-token.enc.yaml'))
check(secret.keys.sort == ['apiVersion', 'kind', 'metadata', 'sops', 'stringData', 'type'],
      'Unexpected fields in encrypted Secret.')
check(secret['kind'] == 'Secret' && secret.dig('metadata', 'name') == 'cloudflared-token' &&
      secret.dig('metadata', 'namespace') == 'cloudflare-tunnel', 'Encrypted backup has the wrong identity.')
check(secret.fetch('stringData').keys == ['token'] &&
      secret.dig('stringData', 'token').match?(/\AENC\[AES256_GCM,.*\]\z/),
      'Token backup must contain only a SOPS-encrypted token.')
check(secret.dig('sops', 'encrypted_regex') == '^(data|stringData)$' && secret.dig('sops', 'mac'),
      'SOPS metadata missing or encryption scope changed.')
puts 'PASS cloudflared render, credential handling, namespace, privileges and manual sync boundaries.'
