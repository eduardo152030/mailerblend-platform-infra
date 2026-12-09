#!/bin/sh
# Generate a self-signed TLS certificate for the infra-agent-memory ingress.
# Run once on CT640 (or locally for isolated tests) after defining
# INFRA_AGENT_MEMORY_SECRETS_DIR. Refuses to overwrite existing files.
set -eu

: "${INFRA_AGENT_MEMORY_SECRETS_DIR:?Secrets directory required}"

TLS_DIR="$INFRA_AGENT_MEMORY_SECRETS_DIR/tls"
mkdir -p -m 700 "$TLS_DIR"

CERT_FILE="$TLS_DIR/infra-agent-memory.crt"
KEY_FILE="$TLS_DIR/infra-agent-memory.key"

if [ -f "$CERT_FILE" ] && [ -f "$KEY_FILE" ]; then
    echo "TLS certificate already exists; refusing to overwrite."
    exit 0
fi

CN="${INFRA_AGENT_MEMORY_TLS_CN:-infra-agent-memory}"
IP_SAN="${INFRA_AGENT_MEMORY_IP:-192.168.1.76}"

# Create a temporary openssl config so the certificate includes the LAN IP SAN.
OPENSSL_CNF=$(mktemp)
trap 'rm -f "$OPENSSL_CNF"' EXIT
cat > "$OPENSSL_CNF" <<EOF
[req]
distinguished_name = dn
prompt = no
x509_extensions = v3_req

[dn]
CN = $CN

[v3_req]
subjectAltName = DNS:$CN,IP:$IP_SAN
EOF

openssl req -x509 -nodes -newkey rsa:2048 -days 365 \
    -keyout "$KEY_FILE" -out "$CERT_FILE" -config "$OPENSSL_CNF" -extensions v3_req

chmod 600 "$KEY_FILE"
chmod 644 "$CERT_FILE"

echo "TLS certificate created:"
echo "  cert: $CERT_FILE"
echo "  key:  $KEY_FILE"
