#!/usr/bin/env python3
"""
Confluence Mermaid Converter

Converts mermaid codeBlocks in Confluence pages to Mermaid for Confluence
plugin extension macros. Supports multiple chunking strategies for reliable
incremental updates.

Usage:
  # Basic conversion
  python3 convert_confluence_mermaid.py input.json output.json

  # With analysis
  python3 convert_confluence_mermaid.py input.json output.json --analyze

  # Singleton chunks (most reliable)
  python3 convert_confluence_mermaid.py input.json output.json \
    --chunk-strategy singleton --output-dir ./chunks

  # Small batch chunks (recommended)
  python3 convert_confluence_mermaid.py input.json output.json \
    --chunk-strategy batch --batch-size 3 --output-dir ./chunks
"""

import json
import uuid
import time
import sys
import os
import argparse
from typing import Dict, List, Any, Tuple

# Constants
MAX_CHUNK_SIZE = 40000  # 40KB safe limit
DEFAULT_BATCH_SIZE = 3


def generate_unique_ids() -> Dict[str, str]:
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

    # Create the diagram definition JSON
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


def convert_page_body(page_body: Dict) -> Tuple[Dict, Dict]:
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


# =============================================================================
# Chunking Strategies
# =============================================================================

def chunk_singleton(content: List) -> List[List]:
    """
    Create a chunk for each diagram with its preceding context.
    Most reliable strategy - one diagram per update.

    Args:
        content: List of ADF content nodes

    Returns:
        List of chunks, each containing content up to and including one diagram
    """
    chunks = []
    current_chunk = []

    for item in content:
        current_chunk.append(item)
        if item.get('type') == 'extension':
            chunks.append(current_chunk)
            current_chunk = []

    # Don't forget remaining content after last diagram
    if current_chunk:
        chunks.append(current_chunk)

    return chunks


def chunk_batch(content: List, batch_size: int = DEFAULT_BATCH_SIZE) -> List[List]:
    """
    Create chunks with up to batch_size diagrams each.
    Good balance of reliability and efficiency.

    Args:
        content: List of ADF content nodes
        batch_size: Maximum diagrams per chunk (default: 3)

    Returns:
        List of chunks
    """
    chunks = []
    current_chunk = []
    diagram_count = 0

    for item in content:
        current_chunk.append(item)
        if item.get('type') == 'extension':
            diagram_count += 1
            if diagram_count >= batch_size:
                chunks.append(current_chunk)
                current_chunk = []
                diagram_count = 0

    if current_chunk:
        chunks.append(current_chunk)

    return chunks


def chunk_section(content: List) -> List[List]:
    """
    Split at major section headings (level 2).
    Good for well-structured documents.

    Args:
        content: List of ADF content nodes

    Returns:
        List of chunks, split at level-2 headings
    """
    chunks = []
    current_chunk = []

    for item in content:
        # Check if this is a level-2 heading (start of new section)
        is_section_start = (
            item.get('type') == 'heading' and
            item.get('attrs', {}).get('level') == 2
        )

        if is_section_start and current_chunk:
            chunks.append(current_chunk)
            current_chunk = []

        current_chunk.append(item)

    if current_chunk:
        chunks.append(current_chunk)

    return chunks


def chunk_by_size(content: List, max_size: int = MAX_CHUNK_SIZE) -> List[List]:
    """
    Split when accumulated JSON size exceeds threshold.
    Fallback strategy for size control.

    Args:
        content: List of ADF content nodes
        max_size: Maximum chunk size in bytes (default: 40KB)

    Returns:
        List of chunks
    """
    chunks = []
    current_chunk = []
    current_size = 0

    for item in content:
        item_size = len(json.dumps(item, separators=(',', ':')))

        if current_size + item_size > max_size and current_chunk:
            chunks.append(current_chunk)
            current_chunk = []
            current_size = 0

        current_chunk.append(item)
        current_size += item_size

    if current_chunk:
        chunks.append(current_chunk)

    return chunks


def create_chunks(content: List, strategy: str, **kwargs) -> List[List]:
    """
    Create chunks using the specified strategy.

    Args:
        content: List of ADF content nodes
        strategy: One of 'singleton', 'batch', 'section', 'size'
        **kwargs: Strategy-specific options (batch_size, max_size)

    Returns:
        List of chunks
    """
    if strategy == 'singleton':
        return chunk_singleton(content)
    elif strategy == 'batch':
        batch_size = kwargs.get('batch_size', DEFAULT_BATCH_SIZE)
        return chunk_batch(content, batch_size)
    elif strategy == 'section':
        return chunk_section(content)
    elif strategy == 'size':
        max_size = kwargs.get('max_size', MAX_CHUNK_SIZE)
        return chunk_by_size(content, max_size)
    else:
        raise ValueError(f"Unknown chunking strategy: {strategy}")


def analyze_content(content: List, converted_body: Dict) -> Dict:
    """
    Analyze content and provide recommendations.

    Args:
        content: List of ADF content nodes
        converted_body: Full converted body

    Returns:
        Analysis dictionary with stats and recommendations
    """
    # Count diagrams and estimate sizes
    diagram_count = 0
    diagram_sizes = []
    total_size = len(json.dumps(converted_body, separators=(',', ':')))

    for item in content:
        if item.get('type') == 'extension':
            diagram_count += 1
            diagram_sizes.append(len(json.dumps(item, separators=(',', ':'))))

    avg_diagram_size = sum(diagram_sizes) / len(diagram_sizes) if diagram_sizes else 0

    # Determine recommendation
    if total_size < 40000 and diagram_count <= 5:
        recommendation = "single"
        reason = "Small page with few diagrams - safe for single update"
    elif diagram_count <= 15:
        recommendation = "batch"
        reason = "Medium page - use small batches of 3-5 diagrams"
    else:
        recommendation = "singleton"
        reason = "Large page - use singleton updates for reliability"

    # Check for complex diagrams (C4, sequence tend to be larger)
    has_complex = any(size > 3000 for size in diagram_sizes)
    if has_complex:
        recommendation = "singleton"
        reason = "Complex diagrams detected - singleton updates recommended"

    return {
        'total_size': total_size,
        'diagram_count': diagram_count,
        'avg_diagram_size': int(avg_diagram_size),
        'max_diagram_size': max(diagram_sizes) if diagram_sizes else 0,
        'recommendation': recommendation,
        'reason': reason
    }


def save_chunks(chunks: List[List], output_dir: str, base_name: str = "chunk") -> List[str]:
    """
    Save chunks to individual files.

    Args:
        chunks: List of content chunks
        output_dir: Directory to save chunks
        base_name: Base name for chunk files

    Returns:
        List of saved file paths
    """
    os.makedirs(output_dir, exist_ok=True)
    saved_files = []

    for i, chunk in enumerate(chunks):
        # Wrap chunk in valid ADF document structure
        chunk_body = {
            "type": "doc",
            "version": 1,
            "content": chunk
        }

        filename = f"{base_name}_{i+1:03d}.json"
        filepath = os.path.join(output_dir, filename)

        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(chunk_body, f, ensure_ascii=False, indent=2)

        saved_files.append(filepath)

    return saved_files


def main():
    parser = argparse.ArgumentParser(
        description='Convert Confluence mermaid codeBlocks to Mermaid plugin extension macros',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
Chunking Strategies:
  singleton   One diagram per chunk (most reliable)
  batch       Group N diagrams per chunk (recommended: 3)
  section     Split at level-2 headings
  size        Split by JSON size (fallback)

Examples:
  # Basic conversion
  python3 convert_confluence_mermaid.py page_body.json converted.json

  # With analysis and recommendation
  python3 convert_confluence_mermaid.py page_body.json converted.json --analyze

  # Singleton chunks (most reliable)
  python3 convert_confluence_mermaid.py input.json output.json \\
    --chunk-strategy singleton --output-dir ./chunks

  # Small batch chunks
  python3 convert_confluence_mermaid.py input.json output.json \\
    --chunk-strategy batch --batch-size 3 --output-dir ./chunks
        '''
    )
    parser.add_argument('input', help='Input JSON file (use - for stdin)')
    parser.add_argument('output', help='Output JSON file (use - for stdout)')
    parser.add_argument('--pretty', action='store_true', help='Pretty-print output JSON')
    parser.add_argument('--quiet', action='store_true', help='Suppress status messages')
    parser.add_argument('--analyze', action='store_true', help='Analyze content and show recommendations')

    # Chunking options
    parser.add_argument('--chunk-strategy', choices=['singleton', 'batch', 'section', 'size'],
                        help='Chunking strategy for multi-update workflows')
    parser.add_argument('--batch-size', type=int, default=DEFAULT_BATCH_SIZE,
                        help=f'Diagrams per batch for "batch" strategy (default: {DEFAULT_BATCH_SIZE})')
    parser.add_argument('--max-chunk-size', type=int, default=MAX_CHUNK_SIZE,
                        help=f'Max chunk size in bytes for "size" strategy (default: {MAX_CHUNK_SIZE})')
    parser.add_argument('--output-dir', help='Directory to save chunk files')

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

    # Analyze if requested
    if args.analyze:
        analysis = analyze_content(converted_body.get('content', []), converted_body)
        print("\n=== Content Analysis ===", file=sys.stderr)
        print(f"Total size:        {analysis['total_size']:,} bytes", file=sys.stderr)
        print(f"Diagram count:     {analysis['diagram_count']}", file=sys.stderr)
        print(f"Avg diagram size:  {analysis['avg_diagram_size']:,} bytes", file=sys.stderr)
        print(f"Max diagram size:  {analysis['max_diagram_size']:,} bytes", file=sys.stderr)
        print(f"\nRecommendation:    {analysis['recommendation']}", file=sys.stderr)
        print(f"Reason:            {analysis['reason']}", file=sys.stderr)

        if analysis['total_size'] < 40000:
            print("\n✓ Safe for single update", file=sys.stderr)
        else:
            print(f"\n⚠ Large payload - use chunked updates", file=sys.stderr)

    # Handle chunking if requested
    if args.chunk_strategy:
        content = converted_body.get('content', [])

        # Create chunks based on strategy
        chunks = create_chunks(
            content,
            args.chunk_strategy,
            batch_size=args.batch_size,
            max_size=args.max_chunk_size
        )

        if not args.quiet:
            print(f"\n=== Chunking ({args.chunk_strategy}) ===", file=sys.stderr)
            print(f"Created {len(chunks)} chunk(s)", file=sys.stderr)

            for i, chunk in enumerate(chunks):
                chunk_size = len(json.dumps({"type": "doc", "version": 1, "content": chunk}, separators=(',', ':')))
                diagram_count = sum(1 for item in chunk if item.get('type') == 'extension')
                print(f"  Chunk {i+1}: {chunk_size:,} bytes, {diagram_count} diagram(s)", file=sys.stderr)

        # Save chunks to files if output directory specified
        if args.output_dir:
            saved_files = save_chunks(chunks, args.output_dir)
            if not args.quiet:
                print(f"\nSaved {len(saved_files)} chunk files to {args.output_dir}/", file=sys.stderr)
                for f in saved_files:
                    print(f"  {f}", file=sys.stderr)

    # Output full converted body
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
        print(f"\nConverted {stats['converted']} mermaid diagram(s)", file=sys.stderr)
        if args.output != '-':
            print(f"Output saved to: {args.output}", file=sys.stderr)


if __name__ == "__main__":
    main()
