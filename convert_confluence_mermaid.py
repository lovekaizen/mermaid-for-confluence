#!/usr/bin/env python3
"""
Confluence Mermaid Converter

This script converts mermaid codeBlocks in a Confluence page to 
Mermaid for Confluence plugin extension macros.

Usage:
1. Export page body as ADF JSON from Confluence API
2. Run: python3 convert_confluence_mermaid.py input.json output.json
3. Use output.json with Confluence REST API to update the page

Or pipe directly:
curl -s "https://your-instance.atlassian.net/wiki/api/v2/pages/PAGE_ID?body-format=atlas_doc_format" \
  -H "Authorization: Basic BASE64_CREDENTIALS" | \
  python3 convert_confluence_mermaid.py - output.json
"""

import json
import uuid
import time
import sys
import argparse
from typing import Dict, List, Any

def generate_unique_ids():
    """Generate unique identifiers for the mermaid macro."""
    return {
        'fileName': f"mermaid_{int(time.time() * 1000)}",
        'macroId': str(uuid.uuid4()),
        'localId': str(uuid.uuid4())
    }

def convert_codeblock_to_mermaid_extension(codeblock: Dict) -> Dict:
    """
    Convert a mermaid codeBlock to mermaid extension macro.
    
    Args:
        codeblock: ADF codeBlock node with language="mermaid"
        
    Returns:
        ADF extension node compatible with Mermaid for Confluence plugin
    """
    # Extract mermaid diagram text
    mermaid_text = ''
    if 'content' in codeblock and codeblock['content']:
        mermaid_text = codeblock['content'][0].get('text', '')
    
    # Generate unique IDs
    ids = generate_unique_ids()
    
    # Create the diagram definition JSON (this is how the plugin stores the diagram)
    diagram_definition = json.dumps({"diagramDefinition": mermaid_text})
    
    # Build the extension macro structure
    extension = {
        "type": "extension",
        "attrs": {
            "layout": "default",
            "extensionType": "com.atlassian.confluence.macro.core",
            "extensionKey": "mermaid",
            "parameters": {
                "macroParams": {
                    "fileName": {"value": ids['fileName']},
                    "theme": {"value": "default"},
                    "version": {"value": "2"},
                    "__bodyContent": {"value": diagram_definition}
                },
                "macroMetadata": {
                    "macroId": {"value": ids['macroId']},
                    "schemaVersion": {"value": "1"},
                    "placeholder": [
                        {
                            "type": "icon",
                            "data": {
                                "url": "https://mermaidchart.herokuapp.com/images/mermaid_82.png"
                            }
                        }
                    ],
                    "title": "Mermaid Integration for Confluence"
                }
            },
            "localId": ids['localId']
        }
    }
    
    return extension

def process_content(content: List, stats: Dict) -> List:
    """
    Recursively process ADF content to convert mermaid codeBlocks.
    
    Args:
        content: List of ADF content nodes
        stats: Dictionary to track conversion statistics
        
    Returns:
        Processed content list with mermaid blocks converted
    """
    if not isinstance(content, list):
        return content
    
    new_content = []
    for item in content:
        if isinstance(item, dict):
            # Check if this is a mermaid codeBlock
            if (item.get('type') == 'codeBlock' and 
                item.get('attrs', {}).get('language') == 'mermaid'):
                # Convert to extension macro
                converted = convert_codeblock_to_mermaid_extension(item)
                new_content.append(converted)
                stats['converted'] += 1
                # Small delay to ensure unique timestamps
                time.sleep(0.005)
            else:
                # Recursively process nested content
                new_item = {}
                for key, value in item.items():
                    if key == 'content' and isinstance(value, list):
                        new_item[key] = process_content(value, stats)
                    else:
                        new_item[key] = value
                new_content.append(new_item)
        else:
            new_content.append(item)
    
    return new_content

def convert_page_body(page_body: Dict) -> tuple:
    """
    Convert all mermaid codeBlocks in a page body to extension macros.
    
    Args:
        page_body: ADF document (the 'body' field from Confluence API)
        
    Returns:
        Tuple of (converted_body, stats)
    """
    stats = {'converted': 0, 'total_nodes': 0}
    
    # Process the content
    new_content = process_content(page_body.get('content', []), stats)
    
    # Build the converted document
    converted_body = {
        "type": page_body.get("type", "doc"),
        "version": page_body.get("version", 1),
        "content": new_content
    }
    
    return converted_body, stats

def extract_body_from_api_response(response: Dict) -> Dict:
    """
    Extract the ADF body from a Confluence API response.
    
    The API can return the body in different locations depending on the endpoint:
    - GET /wiki/api/v2/pages/{id}?body-format=atlas_doc_format -> response['body']['atlas_doc_format']['value']
    - Or directly as the body field
    """
    if 'body' in response:
        body = response['body']
        # Check if it's nested (API v2 format)
        if isinstance(body, dict):
            if 'atlas_doc_format' in body:
                return json.loads(body['atlas_doc_format']['value'])
            elif 'type' in body and body.get('type') == 'doc':
                return body
    return response

def main():
    parser = argparse.ArgumentParser(
        description='Convert Confluence mermaid codeBlocks to Mermaid plugin extension macros',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
Examples:
  # Convert a JSON file
  python3 convert_confluence_mermaid.py page_body.json converted.json
  
  # Read from stdin, write to file
  cat page_body.json | python3 convert_confluence_mermaid.py - converted.json
  
  # Read from stdin, write to stdout
  cat page_body.json | python3 convert_confluence_mermaid.py - -

The input should be the ADF body JSON from the Confluence API.
The output will be the converted ADF body ready for updating the page.
        '''
    )
    parser.add_argument('input', help='Input JSON file (use - for stdin)')
    parser.add_argument('output', help='Output JSON file (use - for stdout)')
    parser.add_argument('--pretty', action='store_true', help='Pretty-print output JSON')
    parser.add_argument('--quiet', action='store_true', help='Suppress status messages')
    
    args = parser.parse_args()
    
    # Read input
    if args.input == '-':
        input_data = sys.stdin.read()
    else:
        with open(args.input, 'r', encoding='utf-8') as f:
            input_data = f.read()
    
    # Parse JSON
    try:
        page_data = json.loads(input_data)
    except json.JSONDecodeError as e:
        print(f"Error: Invalid JSON input: {e}", file=sys.stderr)
        sys.exit(1)
    
    # Extract body if this is a full API response
    page_body = extract_body_from_api_response(page_data)
    
    # Convert
    converted_body, stats = convert_page_body(page_body)
    
    # Output
    if args.pretty:
        output_json = json.dumps(converted_body, indent=2, ensure_ascii=False)
    else:
        output_json = json.dumps(converted_body, ensure_ascii=False)
    
    if args.output == '-':
        print(output_json)
    else:
        with open(args.output, 'w', encoding='utf-8') as f:
            f.write(output_json)
    
    # Status message
    if not args.quiet:
        print(f"Converted {stats['converted']} mermaid diagram(s)", file=sys.stderr)
        if args.output != '-':
            print(f"Output saved to: {args.output}", file=sys.stderr)

if __name__ == "__main__":
    main()
