# Confluence Mermaid Converter

Convert mermaid code blocks in Confluence pages to use the **Mermaid for Confluence** plugin format.

## Problem

When you have mermaid diagrams in Confluence stored as code blocks:
\`\`\`
{type: "codeBlock", attrs: {language: "mermaid"}, content: [...]}
\`\`\`

They display as raw code instead of rendered diagrams. This toolkit converts them to the Mermaid for Confluence plugin format:
\`\`\`
{type: "extension", attrs: {extensionKey: "mermaid", ...}}
\`\`\`

## Files

| File | Description |
|------|-------------|
| \`convert_confluence_mermaid.py\` | Core conversion script |
| \`update_confluence_page.sh\` | Complete workflow script (fetch → convert → update) |
| \`fetch_page_body.py\` | Utility to fetch page body as JSON |

## Prerequisites

- Python 3.6+
- curl (for shell script)
- Atlassian API token ([create one here](https://id.atlassian.com/manage-profile/security/api-tokens))

## Usage

### Option 1: Full Automated Workflow

```bash
./update_confluence_page.sh <instance> <page_id> <email> <api_token>

# Example:
./update_confluence_page.sh id-ware.atlassian.net 1413480449 user@example.com ATATT3xxxxxxxxxxx
```

### Option 2: Step-by-Step

1. **Fetch the page body:**
   ```bash
   python3 fetch_page_body.py id-ware.atlassian.net 1413480449 user@example.com ATATT3xxx > original.json
   ```

2. **Convert mermaid blocks:**
   ```bash
   python3 convert_confluence_mermaid.py original.json converted.json
   ```

3. **Update the page manually** using Confluence REST API or copy the converted.json content.

### Option 3: Pipe from stdin

```bash
cat page_body.json | python3 convert_confluence_mermaid.py - converted.json
```

## How It Works

The script:
1. Parses the ADF (Atlassian Document Format) JSON
2. Finds all \`codeBlock\` nodes with \`language: "mermaid"\`
3. Converts each to an \`extension\` node with:
   - \`extensionType: "com.atlassian.confluence.macro.core"\`
   - \`extensionKey: "mermaid"\`
   - \`__bodyContent\` containing the diagram definition
   - Unique IDs for \`fileName\`, \`macroId\`, and \`localId\`
4. Outputs the converted ADF JSON

## Extension Format

The Mermaid for Confluence plugin expects this structure:

```json
{
  "type": "extension",
  "attrs": {
    "layout": "default",
    "extensionType": "com.atlassian.confluence.macro.core",
    "extensionKey": "mermaid",
    "parameters": {
      "macroParams": {
        "fileName": {"value": "mermaid_1735496100001"},
        "theme": {"value": "default"},
        "version": {"value": "2"},
        "__bodyContent": {"value": "{\"diagramDefinition\":\"graph TD\\n    A-->B\"}"}
      },
      "macroMetadata": {
        "macroId": {"value": "uuid-here"},
        "schemaVersion": {"value": "1"},
        "placeholder": [{"type": "icon", "data": {"url": "..."}}],
        "title": "Mermaid Integration for Confluence"
      }
    },
    "localId": "uuid-here"
  }
}
```

## API Reference

### Confluence REST API v2

**Get page with ADF body:**
```
GET /wiki/api/v2/pages/{page_id}?body-format=atlas_doc_format
```

**Update page:**
```
PUT /wiki/api/v2/pages/{page_id}
Content-Type: application/json

{
  "id": "page_id",
  "status": "current", 
  "title": "Page Title",
  "body": {
    "representation": "atlas_doc_format",
    "value": "escaped-json-string"
  },
  "version": {
    "number": current_version + 1,
    "message": "Update message"
  }
}
```

## Troubleshooting

### "Invalid JSON input"
Ensure you're passing the ADF body JSON, not the full API response.

### "Permission denied"
Check your API token has write access to the page.

### Diagrams not rendering
Ensure the Mermaid for Confluence plugin is installed and enabled in your Confluence instance.

## License

MIT
