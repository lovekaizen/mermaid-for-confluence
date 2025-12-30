#!/bin/bash
#
# Update Confluence Page with Converted Mermaid Diagrams
#
# This script fetches a Confluence page, converts mermaid codeBlocks to
# Mermaid for Confluence plugin format, and updates the page.
#
# Prerequisites:
# - curl
# - python3
# - jq (optional, for pretty printing)
#
# Usage:
#   ./update_confluence_page.sh <instance> <page_id> <email> <api_token>
#
# Example:
#   ./update_confluence_page.sh id-ware.atlassian.net 1413480449 user@example.com ATATT3xxx
#

set -e

# Check arguments
if [ "$#" -lt 4 ]; then
    echo "Usage: $0 <instance> <page_id> <email> <api_token>"
    echo ""
    echo "Arguments:"
    echo "  instance   - Atlassian instance (e.g., id-ware.atlassian.net)"
    echo "  page_id    - Confluence page ID"
    echo "  email      - Your Atlassian account email"
    echo "  api_token  - Atlassian API token (create at https://id.atlassian.com/manage-profile/security/api-tokens)"
    echo ""
    echo "Example:"
    echo "  $0 id-ware.atlassian.net 1413480449 user@example.com ATATT3xxxxxxxxxxx"
    exit 1
fi

INSTANCE="$1"
PAGE_ID="$2"
EMAIL="$3"
API_TOKEN="$4"

# Create Base64 credentials
AUTH=$(echo -n "${EMAIL}:${API_TOKEN}" | base64)

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONVERTER="${SCRIPT_DIR}/convert_confluence_mermaid.py"

# Temp files
ORIGINAL_BODY=$(mktemp)
CONVERTED_BODY=$(mktemp)
UPDATE_PAYLOAD=$(mktemp)

cleanup() {
    rm -f "$ORIGINAL_BODY" "$CONVERTED_BODY" "$UPDATE_PAYLOAD"
}
trap cleanup EXIT

echo "=== Confluence Mermaid Converter ==="
echo ""
echo "Instance: ${INSTANCE}"
echo "Page ID:  ${PAGE_ID}"
echo ""

# Step 1: Fetch the current page
echo "Step 1: Fetching page..."
RESPONSE=$(curl -s -w "\n%{http_code}" \
    "https://${INSTANCE}/wiki/api/v2/pages/${PAGE_ID}?body-format=atlas_doc_format" \
    -H "Authorization: Basic ${AUTH}" \
    -H "Accept: application/json")

HTTP_CODE=$(echo "$RESPONSE" | tail -n1)
BODY=$(echo "$RESPONSE" | sed '$d')

if [ "$HTTP_CODE" != "200" ]; then
    echo "Error: Failed to fetch page (HTTP $HTTP_CODE)"
    echo "$BODY"
    exit 1
fi

# Extract current version number
CURRENT_VERSION=$(echo "$BODY" | python3 -c "import sys,json; print(json.load(sys.stdin)['version']['number'])")
NEW_VERSION=$((CURRENT_VERSION + 1))
echo "  Current version: ${CURRENT_VERSION}"
echo "  New version:     ${NEW_VERSION}"

# Extract page title
PAGE_TITLE=$(echo "$BODY" | python3 -c "import sys,json; print(json.load(sys.stdin)['title'])")
echo "  Page title:      ${PAGE_TITLE}"

# Extract the ADF body
echo "$BODY" | python3 -c "
import sys, json
data = json.load(sys.stdin)
body = data['body']['atlas_doc_format']['value']
print(body)
" > "$ORIGINAL_BODY"

echo "  Body extracted:  $(wc -c < "$ORIGINAL_BODY") bytes"

# Step 2: Convert mermaid blocks
echo ""
echo "Step 2: Converting mermaid diagrams..."
python3 "$CONVERTER" "$ORIGINAL_BODY" "$CONVERTED_BODY"

echo "  Converted body:  $(wc -c < "$CONVERTED_BODY") bytes"

# Step 3: Create update payload
echo ""
echo "Step 3: Creating update payload..."

# Read the converted body and escape it for JSON
CONVERTED_BODY_ESCAPED=$(python3 -c "
import sys, json
with open('$CONVERTED_BODY', 'r') as f:
    content = f.read()
print(json.dumps(content))
")

cat > "$UPDATE_PAYLOAD" << EOF
{
  "id": "${PAGE_ID}",
  "status": "current",
  "title": "${PAGE_TITLE}",
  "body": {
    "representation": "atlas_doc_format",
    "value": ${CONVERTED_BODY_ESCAPED}
  },
  "version": {
    "number": ${NEW_VERSION},
    "message": "Convert mermaid codeBlocks to Mermaid for Confluence plugin format"
  }
}
EOF

echo "  Payload size:    $(wc -c < "$UPDATE_PAYLOAD") bytes"

# Step 4: Update the page
echo ""
echo "Step 4: Updating page..."
UPDATE_RESPONSE=$(curl -s -w "\n%{http_code}" \
    "https://${INSTANCE}/wiki/api/v2/pages/${PAGE_ID}" \
    -X PUT \
    -H "Authorization: Basic ${AUTH}" \
    -H "Content-Type: application/json" \
    -d @"$UPDATE_PAYLOAD")

UPDATE_HTTP_CODE=$(echo "$UPDATE_RESPONSE" | tail -n1)
UPDATE_BODY=$(echo "$UPDATE_RESPONSE" | sed '$d')

if [ "$UPDATE_HTTP_CODE" = "200" ]; then
    echo ""
    echo "=== SUCCESS ==="
    echo "Page updated successfully!"
    echo "View at: https://${INSTANCE}/wiki/spaces/SR/pages/${PAGE_ID}"
else
    echo ""
    echo "=== ERROR ==="
    echo "Failed to update page (HTTP $UPDATE_HTTP_CODE)"
    echo "$UPDATE_BODY" | python3 -m json.tool 2>/dev/null || echo "$UPDATE_BODY"
    exit 1
fi
