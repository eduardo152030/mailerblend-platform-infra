# IaC-managed private TLS for the infra-agent-memory ingress (CT640).
# The certificate is self-signed for the 192.168.1.76 management address and
# the infra-agent-memory DNS name. Secrets are written to the gitignored
# secrets/tls directory and mounted into the nginx ingress container.

resource "tls_private_key" "infra_agent_memory" {
  algorithm = "RSA"
  rsa_bits  = 2048
}

resource "tls_self_signed_cert" "infra_agent_memory" {
  private_key_pem = tls_private_key.infra_agent_memory.private_key_pem

  subject {
    common_name = "infra-agent-memory"
  }

  validity_period_hours = 8760
  allowed_uses          = ["server_auth"]

  dns_names    = ["infra-agent-memory"]
  ip_addresses = ["192.168.1.76"]
}

resource "local_sensitive_file" "infra_agent_memory_cert" {
  filename        = "${path.module}/services/infra-agent-memory/secrets/tls/infra-agent-memory.crt"
  content         = tls_self_signed_cert.infra_agent_memory.cert_pem
  file_permission = "0644"
}

resource "local_sensitive_file" "infra_agent_memory_key" {
  filename        = "${path.module}/services/infra-agent-memory/secrets/tls/infra-agent-memory.key"
  content         = tls_private_key.infra_agent_memory.private_key_pem
  file_permission = "0600"
}
