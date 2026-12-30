#!/usr/bin/env bash
# Run this yourself, once, before the first `terraform init` in this
# directory. Nothing in this repo runs it for you (build brief rule 2:
# nothing is created in Azure without the owner).
#
# Creates the one piece of infrastructure Terraform can't create itself:
# the Azure Storage container that holds its own state. Entra login only
# (no storage account key is read, printed, or stored - build brief rule 1).
#
# Usage:
#   STATE_STORAGE_ACCOUNT=healthassistanttfstate ./bootstrap-state.sh

set -euo pipefail

RESOURCE_GROUP="${RESOURCE_GROUP:-rg-health-assistant}"
LOCATION="${LOCATION:-japaneast}"
STATE_STORAGE_ACCOUNT="${STATE_STORAGE_ACCOUNT:?set STATE_STORAGE_ACCOUNT - must be globally unique, lowercase, 3-24 chars}"
CONTAINER_NAME="tfstate"

echo "Creating storage account '$STATE_STORAGE_ACCOUNT' in '$RESOURCE_GROUP' ($LOCATION)..."
az storage account create \
  --name "$STATE_STORAGE_ACCOUNT" \
  --resource-group "$RESOURCE_GROUP" \
  --location "$LOCATION" \
  --sku Standard_LRS \
  --kind StorageV2 \
  --min-tls-version TLS1_2 \
  --allow-blob-public-access false

echo "Granting yourself Storage Blob Data Owner (needed for Entra-only access)..."
ACCOUNT_ID=$(az storage account show --name "$STATE_STORAGE_ACCOUNT" --resource-group "$RESOURCE_GROUP" --query id -o tsv)
OWNER_OBJECT_ID=$(az ad signed-in-user show --query id -o tsv)
az role assignment create \
  --assignee-object-id "$OWNER_OBJECT_ID" \
  --assignee-principal-type User \
  --role "Storage Blob Data Owner" \
  --scope "$ACCOUNT_ID"

echo "Waiting for the role assignment to propagate..."
sleep 30

echo "Creating container '$CONTAINER_NAME' (Entra login, no account key)..."
az storage container create \
  --name "$CONTAINER_NAME" \
  --account-name "$STATE_STORAGE_ACCOUNT" \
  --auth-mode login

cat <<EOF

Done. Initialize Terraform with:

  cd infra
  terraform init \\
    -backend-config="resource_group_name=$RESOURCE_GROUP" \\
    -backend-config="storage_account_name=$STATE_STORAGE_ACCOUNT"
EOF
