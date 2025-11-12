#!/usr/bin/env bash
# Automated script to update the OCPP/TLS server private key in a running citrine container.
# - Backups the existing key in container and optionally on the host (Server/src/assets/certificates)
# - Decrypts an encrypted private key using a passphrase
# - Replaces the container key and sets secure permissions
# - Restarts the citrine server
# - Verifies modulus match between certificate and private key

set -euo pipefail
IFS=$'\n\t'

# Default values
CONTAINER_NAME="server-citrine-1"
CONTAINER_KEY_PATH="/usr/local/apps/citrineos/Server/dist/assets/certificates/leafKey.pem"
HOST_KEY_PATH="Server/src/assets/certificates/leafKey.pem"
DEFAULT_PASSPHRASE="ocatool"
CERT_PATH="docs/ocpp/certification/certs/csms_identification_rsa_cert.pem"
KEY_PATH="docs/ocpp/certification/privatekey/csms_identification_rsa_key.pem"
COMPOSE_FILES=("Server/docker-compose.yml" "Server/docker-compose-directus.yml")

usage() {
  cat <<EOF
Usage: $0 [options]

Options:
  --cert <file>           Path to PEM certificate file (default: $CERT_PATH)
  --key <file>            Path to private key PEM (encrypted) (default: $KEY_PATH)
  --container <name>      Docker container name (default: $CONTAINER_NAME)
  --container-key-path    Path to private key inside container (default: $CONTAINER_KEY_PATH)
  --host-key-path         Path to host key in repo (default: $HOST_KEY_PATH)
  --passphrase <pass>     Private key passphrase; if not provided, will prompt (defaults to "$DEFAULT_PASSPHRASE")
  --force                 Proceed without interactive confirmation
  -h, --help              Show this help

Example:
  OCPP_KEY_PASS="ocatool" $0 --key docs/ocpp/certification/privatekey/csms_identification_rsa_key.pem

EOF
}

# Parse args
FORCE="false"
PASSPHRASE=""
while [[ $# -gt 0 ]]; do
  case $1 in
    --cert)
      CERT_PATH="$2"; shift 2;;
    --key)
      KEY_PATH="$2"; shift 2;;
    --container)
      CONTAINER_NAME="$2"; shift 2;;
    --container-key-path)
      CONTAINER_KEY_PATH="$2"; shift 2;;
    --host-key-path)
      HOST_KEY_PATH="$2"; shift 2;;
    --passphrase)
      PASSPHRASE="$2"; shift 2;;
    --force)
      FORCE="true"; shift;;
    -h|--help)
      usage; exit 0;;
    *)
      echo "Unknown option $1"; usage; exit 1;;
  esac
done

# If user provided PASSPHRASE via env var, honor it
if [[ -z "${PASSPHRASE:-}" && -n "${OCPP_KEY_PASS:-}" ]]; then
  PASSPHRASE="$OCPP_KEY_PASS"
fi

# If still empty, default to known 'ocatool' if not forced
if [[ -z "$PASSPHRASE" ]]; then
  echo "No passphrase provided via --passphrase or env OCPP_KEY_PASS."
  if [[ "$FORCE" == "true" ]]; then
    PASSPHRASE="$DEFAULT_PASSPHRASE"
    echo "Using default passphrase";
  else
    echo "Will prompt for passphrase (or press enter to use default '$DEFAULT_PASSPHRASE').";
    read -r -s -p "Enter passphrase (hidden): " PASSPHRASE
    echo
    if [[ -z "$PASSPHRASE" ]]; then
      PASSPHRASE="$DEFAULT_PASSPHRASE"
      echo "Using default passphrase";
    fi
  fi
fi

# Validation
if [[ ! -f "$CERT_PATH" ]]; then
  echo "Certificate file not found: $CERT_PATH"; exit 1
fi
if [[ ! -f "$KEY_PATH" ]]; then
  echo "Key file not found: $KEY_PATH"; exit 1
fi

# Confirm
if [[ "$FORCE" != "true" ]]; then
  cat <<-CONF
About to:
  - Backup current key at container:$CONTAINER_KEY_PATH
  - Decrypt: $KEY_PATH (passphrase used: ***hidden***)
  - Copy decrypted PEM to container:$CONTAINER_KEY_PATH (and host copy: $HOST_KEY_PATH)
  - Restart citrine via docker compose

Proceed? (y/N)
CONF
  read -r REPLY
  if [[ ! "$REPLY" =~ ^[Yy]$ ]]; then
    echo "Aborted by user."; exit 1
  fi
fi

# Generate temporary filenames
TMP_DIR=$(mktemp -d -t ocppcert.XXXXXXXX)
TMP_DEC_KEY="$TMP_DIR/decrypted_key.pem"
TMP_DEC_KEY_2="$TMP_DIR/decrypted_key2.pem"

cleanup() {
  set +e
  # Secure delete if shred available
  if command -v shred >/dev/null 2>&1; then
    shred -u "$TMP_DEC_KEY" 2>/dev/null || true
    shred -u "$TMP_DEC_KEY_2" 2>/dev/null || true
  else
    rm -f "$TMP_DEC_KEY" "$TMP_DEC_KEY_2" 2>/dev/null || true
  fi
  [[ -d "$TMP_DIR" ]] && rmdir "$TMP_DIR" 2>/dev/null || true
}
trap cleanup EXIT

# Check dependencies
if ! command -v openssl >/dev/null 2>&1; then
  echo "openssl required but not found in PATH"; exit 1
fi
if ! command -v docker >/dev/null 2>&1; then
  echo "docker required but not found in PATH"; exit 1
fi

# Generate cert modulus
echo "Calculating certificate modulus..."
CERT_MODUS=$(openssl x509 -in "$CERT_PATH" -noout -modulus 2>/dev/null | openssl md5)
if [[ -z "$CERT_MODUS" ]]; then
  echo "Failed to calculate cert modulus. Ensure certificate is PEM format."; exit 1
fi

echo "Cert modulus: $CERT_MODUS"

# Try decrypting with openssl rsa (RSA key)
set +e
openssl rsa -in "$KEY_PATH" -out "$TMP_DEC_KEY" -passin pass:"$PASSPHRASE" 2>/dev/null
RET1=$?
set -e

if [[ $RET1 -ne 0 ]]; then
  echo "openss1 rsa failed, trying openssl pkey to support PKCS#8/other..."
  set +e
  openssl pkey -in "$KEY_PATH" -out "$TMP_DEC_KEY_2" -passin pass:"$PASSPHRASE" 2>/dev/null
  RET2=$?
  set -e
  if [[ $RET2 -ne 0 ]]; then
    echo "Failed to decrypt private key with provided passphrase. Exiting."; exit 1
  else
    mv "$TMP_DEC_KEY_2" "$TMP_DEC_KEY"
  fi
fi

# Compute key modulus
KEY_MODUS=$(openssl rsa -in "$TMP_DEC_KEY" -noout -modulus | openssl md5 2>/dev/null || true)
if [[ -z "$KEY_MODUS" ]]; then
  # try pkey modulus
  KEY_MODUS=$(openssl pkey -in "$TMP_DEC_KEY" -noout -modulus | openssl md5 2>/dev/null || true)
fi

if [[ -z "$KEY_MODUS" ]]; then
  echo "Failed to compute key modulus from decrypted key; unsupported format."; exit 1
fi

echo "Key modulus (local decrypted): $KEY_MODUS"

# Compare
if [[ "$CERT_MODUS" != "$KEY_MODUS" ]]; then
  echo "Certificate and decrypted key do NOT match. Aborting."; exit 1
fi

# Backups
TIMESTAMP=$(date -u +%Y%m%dT%H%M%SZ)
CONTAINER_BAK_PATH="${CONTAINER_KEY_PATH}.bak.$TIMESTAMP"
HOST_BAK_PATH="${HOST_KEY_PATH}.bak.$TIMESTAMP"

echo "Backing up container key to $CONTAINER_BAK_PATH"
# make backup inside container
docker exec "$CONTAINER_NAME" bash -lc "if [ -f '$CONTAINER_KEY_PATH' ]; then cp '$CONTAINER_KEY_PATH' '$CONTAINER_BAK_PATH'; fi"

# Make host backup if host file exists
if [[ -f "$HOST_KEY_PATH" ]]; then
  echo "Backing up host key to $HOST_BAK_PATH"
  cp "$HOST_KEY_PATH" "$HOST_BAK_PATH"
fi

# Copy decrypted key to host path (for repo consistency) if repo path exists
if [[ -d "$(dirname "$HOST_KEY_PATH")" ]]; then
  echo "Updating host key $HOST_KEY_PATH"
  cp "$TMP_DEC_KEY" "$HOST_KEY_PATH"
  chmod 600 "$HOST_KEY_PATH" || true
fi

# Copy decrypted key to container
echo "Copying new key to container:$CONTAINER_KEY_PATH"
docker cp "$TMP_DEC_KEY" "$CONTAINER_NAME":"$CONTAINER_KEY_PATH"

# Fix ownership & permission inside container
docker exec "$CONTAINER_NAME" bash -lc "chmod 600 '$CONTAINER_KEY_PATH' || true; chown root:root '$CONTAINER_KEY_PATH' || true"

# Verify in-container modulus
echo "Verifying modulus in the container..."
CONTAINER_KEY_MODUS=$(docker exec "$CONTAINER_NAME" bash -lc "openssl rsa -in '$CONTAINER_KEY_PATH' -noout -modulus 2>/dev/null | openssl md5 || openssl pkey -in '$CONTAINER_KEY_PATH' -noout -modulus 2>/dev/null | openssl md5 || true")

if [[ -z "$CONTAINER_KEY_MODUS" ]]; then
  echo "Unable to compute modulus inside container (openssl may be missing). Trying fallback: pulling key to host and computing locally..."
  TEMP_CONTAINER_KEY="$TMP_DIR/container_key.pem"
  docker cp "$CONTAINER_NAME":"$CONTAINER_KEY_PATH" "$TEMP_CONTAINER_KEY"
  CONTAINER_KEY_MODUS=$(openssl rsa -in "$TEMP_CONTAINER_KEY" -noout -modulus | openssl md5 2>/dev/null || openssl pkey -in "$TEMP_CONTAINER_KEY" -noout -modulus | openssl md5 2>/dev/null || true)
fi

if [[ -z "$CONTAINER_KEY_MODUS" ]]; then
  echo "Failed to compute modulus from in-container key (even via fallback). Key may be encrypted or unsupported format."; exit 1
fi

if [[ "$CONTAINER_KEY_MODUS" != "$CERT_MODUS" ]]; then
  echo "In-container key modulus does NOT match certificate modulus. Aborting."; exit 1
fi

# Restart citrine container
echo "Restarting citrine (docker compose)"
# Try to restart using compose if available
if docker compose version >/dev/null 2>&1; then
  docker compose -f "${COMPOSE_FILES[0]}" -f "${COMPOSE_FILES[1]}" restart citrine
else
  # Fallback to docker restart the one container
  docker restart "$CONTAINER_NAME"
fi

# Small pause then tail logs for verification
sleep 5

# Show logs
echo "=== last citrine container logs (tail 200) ==="
docker logs --tail 200 "$CONTAINER_NAME"

# Done
echo "Citrine OCPP cert update complete. Please verify actual WSS connections and OCPP logs."

# cleanup is handled by trap
exit 0
