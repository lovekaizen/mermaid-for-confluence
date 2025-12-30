#!/usr/bin/env python3
"""
Fetch Confluence page body in ADF format.

Usage:
    python3 fetch_page_body.py <instance> <page_id> <email> <api_token> [output_file]

Example:
    python3 fetch_page_body.py id-ware.atlassian.net 1413480449 user@example.com ATATT3xxx page_body.json
"""

import sys
import json
import base64
import urllib.request
import urllib.error

def fetch_page_body(instance: str, page_id: str, email: str, api_token: str) -> dict:
    """Fetch page body from Confluence API."""
    url = f"https://{instance}/wiki/api/v2/pages/{page_id}?body-format=atlas_doc_format"
    
    # Create auth header
    credentials = f"{email}:{api_token}"
    auth_bytes = base64.b64encode(credentials.encode('utf-8')).decode('utf-8')
    
    request = urllib.request.Request(url)
    request.add_header('Authorization', f'Basic {auth_bytes}')
    request.add_header('Accept', 'application/json')
    
    try:
        with urllib.request.urlopen(request) as response:
            data = json.loads(response.read().decode('utf-8'))
            return data
    except urllib.error.HTTPError as e:
        print(f"HTTP Error {e.code}: {e.reason}", file=sys.stderr)
        sys.exit(1)

def main():
    if len(sys.argv) < 5:
        print(__doc__)
        sys.exit(1)
    
    instance = sys.argv[1]
    page_id = sys.argv[2]
    email = sys.argv[3]
    api_token = sys.argv[4]
    output_file = sys.argv[5] if len(sys.argv) > 5 else None
    
    print(f"Fetching page {page_id} from {instance}...", file=sys.stderr)
    
    data = fetch_page_body(instance, page_id, email, api_token)
    
    # Extract just the body
    body_value = data['body']['atlas_doc_format']['value']
    body = json.loads(body_value)
    
    output = json.dumps(body, indent=2, ensure_ascii=False)
    
    if output_file:
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(output)
        print(f"Saved to {output_file}", file=sys.stderr)
    else:
        print(output)

if __name__ == "__main__":
    main()
