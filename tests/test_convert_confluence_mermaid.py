"""Tests for convert_confluence_mermaid.py"""

import json
import pytest
from unittest.mock import patch

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from convert_confluence_mermaid import (
    generate_unique_ids,
    convert_codeblock_to_mermaid_extension,
    process_content,
    convert_page_body,
    extract_body_from_api_response,
)


class TestGenerateUniqueIds:
    """Tests for generate_unique_ids function."""

    def test_returns_dict_with_required_keys(self):
        ids = generate_unique_ids()
        assert 'fileName' in ids
        assert 'macroId' in ids
        assert 'localId' in ids

    def test_filename_starts_with_mermaid(self):
        ids = generate_unique_ids()
        assert ids['fileName'].startswith('mermaid_')

    def test_filename_contains_timestamp(self):
        ids = generate_unique_ids()
        # Extract the timestamp part after 'mermaid_'
        timestamp_str = ids['fileName'].split('_')[1]
        timestamp = int(timestamp_str)
        # Should be a reasonable timestamp (after year 2020)
        assert timestamp > 1577836800000  # Jan 1, 2020 in milliseconds

    def test_macro_id_is_uuid_format(self):
        ids = generate_unique_ids()
        # UUID format: xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx
        parts = ids['macroId'].split('-')
        assert len(parts) == 5
        assert len(parts[0]) == 8
        assert len(parts[1]) == 4
        assert len(parts[2]) == 4
        assert len(parts[3]) == 4
        assert len(parts[4]) == 12

    def test_local_id_is_uuid_format(self):
        ids = generate_unique_ids()
        parts = ids['localId'].split('-')
        assert len(parts) == 5

    def test_ids_are_unique_across_calls(self):
        ids1 = generate_unique_ids()
        ids2 = generate_unique_ids()
        assert ids1['macroId'] != ids2['macroId']
        assert ids1['localId'] != ids2['localId']


class TestConvertCodeblockToMermaidExtension:
    """Tests for convert_codeblock_to_mermaid_extension function."""

    def test_basic_conversion(self):
        codeblock = {
            'type': 'codeBlock',
            'attrs': {'language': 'mermaid'},
            'content': [{'type': 'text', 'text': 'graph TD\n    A-->B'}]
        }
        result = convert_codeblock_to_mermaid_extension(codeblock)

        assert result['type'] == 'extension'
        assert result['attrs']['extensionType'] == 'com.atlassian.confluence.macro.core'
        assert result['attrs']['extensionKey'] == 'mermaid'
        assert result['attrs']['layout'] == 'default'

    def test_extension_has_required_parameters(self):
        codeblock = {
            'type': 'codeBlock',
            'attrs': {'language': 'mermaid'},
            'content': [{'type': 'text', 'text': 'graph TD\n    A-->B'}]
        }
        result = convert_codeblock_to_mermaid_extension(codeblock)

        params = result['attrs']['parameters']
        assert 'macroParams' in params
        assert 'macroMetadata' in params

        macro_params = params['macroParams']
        assert 'fileName' in macro_params
        assert 'theme' in macro_params
        assert 'version' in macro_params
        assert '__bodyContent' in macro_params

    def test_body_content_contains_diagram_definition(self):
        mermaid_text = 'graph TD\n    A-->B'
        codeblock = {
            'type': 'codeBlock',
            'attrs': {'language': 'mermaid'},
            'content': [{'type': 'text', 'text': mermaid_text}]
        }
        result = convert_codeblock_to_mermaid_extension(codeblock)

        body_content = result['attrs']['parameters']['macroParams']['__bodyContent']['value']
        body_json = json.loads(body_content)
        assert body_json['diagramDefinition'] == mermaid_text

    def test_empty_codeblock(self):
        codeblock = {
            'type': 'codeBlock',
            'attrs': {'language': 'mermaid'},
            'content': []
        }
        result = convert_codeblock_to_mermaid_extension(codeblock)

        body_content = result['attrs']['parameters']['macroParams']['__bodyContent']['value']
        body_json = json.loads(body_content)
        assert body_json['diagramDefinition'] == ''

    def test_codeblock_without_content(self):
        codeblock = {
            'type': 'codeBlock',
            'attrs': {'language': 'mermaid'}
        }
        result = convert_codeblock_to_mermaid_extension(codeblock)

        body_content = result['attrs']['parameters']['macroParams']['__bodyContent']['value']
        body_json = json.loads(body_content)
        assert body_json['diagramDefinition'] == ''

    def test_macro_metadata_has_required_fields(self):
        codeblock = {
            'type': 'codeBlock',
            'attrs': {'language': 'mermaid'},
            'content': [{'type': 'text', 'text': 'graph TD'}]
        }
        result = convert_codeblock_to_mermaid_extension(codeblock)

        metadata = result['attrs']['parameters']['macroMetadata']
        assert 'macroId' in metadata
        assert 'schemaVersion' in metadata
        assert 'placeholder' in metadata
        assert 'title' in metadata
        assert metadata['title'] == 'Mermaid Integration for Confluence'


class TestProcessContent:
    """Tests for process_content function."""

    def test_empty_content(self):
        stats = {'converted': 0}
        result = process_content([], stats)
        assert result == []
        assert stats['converted'] == 0

    def test_non_list_content(self):
        stats = {'converted': 0}
        result = process_content("not a list", stats)
        assert result == "not a list"

    def test_preserves_non_mermaid_content(self):
        content = [
            {'type': 'paragraph', 'content': [{'type': 'text', 'text': 'Hello'}]},
            {'type': 'codeBlock', 'attrs': {'language': 'python'}, 'content': []}
        ]
        stats = {'converted': 0}
        result = process_content(content, stats)

        assert len(result) == 2
        assert result[0]['type'] == 'paragraph'
        assert result[1]['type'] == 'codeBlock'
        assert stats['converted'] == 0

    @patch('convert_confluence_mermaid.time.sleep')
    def test_converts_mermaid_codeblock(self, mock_sleep):
        content = [
            {'type': 'codeBlock', 'attrs': {'language': 'mermaid'}, 'content': [{'type': 'text', 'text': 'graph TD'}]}
        ]
        stats = {'converted': 0}
        result = process_content(content, stats)

        assert len(result) == 1
        assert result[0]['type'] == 'extension'
        assert stats['converted'] == 1
        mock_sleep.assert_called_once_with(0.005)

    @patch('convert_confluence_mermaid.time.sleep')
    def test_converts_multiple_mermaid_codeblocks(self, mock_sleep):
        content = [
            {'type': 'codeBlock', 'attrs': {'language': 'mermaid'}, 'content': [{'type': 'text', 'text': 'graph TD'}]},
            {'type': 'paragraph', 'content': []},
            {'type': 'codeBlock', 'attrs': {'language': 'mermaid'}, 'content': [{'type': 'text', 'text': 'sequenceDiagram'}]}
        ]
        stats = {'converted': 0}
        result = process_content(content, stats)

        assert len(result) == 3
        assert result[0]['type'] == 'extension'
        assert result[1]['type'] == 'paragraph'
        assert result[2]['type'] == 'extension'
        assert stats['converted'] == 2

    @patch('convert_confluence_mermaid.time.sleep')
    def test_processes_nested_content(self, mock_sleep):
        content = [
            {
                'type': 'panel',
                'content': [
                    {'type': 'codeBlock', 'attrs': {'language': 'mermaid'}, 'content': [{'type': 'text', 'text': 'graph TD'}]}
                ]
            }
        ]
        stats = {'converted': 0}
        result = process_content(content, stats)

        assert result[0]['type'] == 'panel'
        assert result[0]['content'][0]['type'] == 'extension'
        assert stats['converted'] == 1


class TestConvertPageBody:
    """Tests for convert_page_body function."""

    @patch('convert_confluence_mermaid.time.sleep')
    def test_converts_page_with_mermaid(self, mock_sleep):
        page_body = {
            'type': 'doc',
            'version': 1,
            'content': [
                {'type': 'codeBlock', 'attrs': {'language': 'mermaid'}, 'content': [{'type': 'text', 'text': 'graph TD'}]}
            ]
        }
        converted, stats = convert_page_body(page_body)

        assert converted['type'] == 'doc'
        assert converted['version'] == 1
        assert len(converted['content']) == 1
        assert converted['content'][0]['type'] == 'extension'
        assert stats['converted'] == 1

    def test_empty_page_body(self):
        page_body = {'type': 'doc', 'version': 1, 'content': []}
        converted, stats = convert_page_body(page_body)

        assert converted['type'] == 'doc'
        assert converted['content'] == []
        assert stats['converted'] == 0

    def test_page_without_content_key(self):
        page_body = {'type': 'doc', 'version': 1}
        converted, stats = convert_page_body(page_body)

        assert converted['content'] == []
        assert stats['converted'] == 0

    def test_preserves_doc_type_and_version(self):
        page_body = {'type': 'document', 'version': 2, 'content': []}
        converted, stats = convert_page_body(page_body)

        assert converted['type'] == 'document'
        assert converted['version'] == 2


class TestExtractBodyFromApiResponse:
    """Tests for extract_body_from_api_response function."""

    def test_extracts_from_api_v2_format(self):
        response = {
            'id': '12345',
            'title': 'Test Page',
            'body': {
                'atlas_doc_format': {
                    'value': '{"type": "doc", "version": 1, "content": []}'
                }
            }
        }
        result = extract_body_from_api_response(response)

        assert result['type'] == 'doc'
        assert result['version'] == 1
        assert result['content'] == []

    def test_extracts_direct_body_format(self):
        response = {
            'body': {
                'type': 'doc',
                'version': 1,
                'content': []
            }
        }
        result = extract_body_from_api_response(response)

        assert result['type'] == 'doc'
        assert result['version'] == 1

    def test_returns_input_if_no_body(self):
        response = {'type': 'doc', 'version': 1, 'content': []}
        result = extract_body_from_api_response(response)

        assert result == response

    def test_returns_input_if_body_is_not_dict(self):
        response = {'body': 'not a dict'}
        result = extract_body_from_api_response(response)

        assert result == response


class TestIntegration:
    """Integration tests for the full conversion flow."""

    @patch('convert_confluence_mermaid.time.sleep')
    def test_full_conversion_flow(self, mock_sleep):
        """Test a realistic page with multiple diagram types."""
        api_response = {
            'id': '12345',
            'title': 'Architecture Doc',
            'body': {
                'atlas_doc_format': {
                    'value': json.dumps({
                        'type': 'doc',
                        'version': 1,
                        'content': [
                            {'type': 'paragraph', 'content': [{'type': 'text', 'text': 'System overview:'}]},
                            {
                                'type': 'codeBlock',
                                'attrs': {'language': 'mermaid'},
                                'content': [{'type': 'text', 'text': 'graph TD\n    A[Client] --> B[Server]\n    B --> C[Database]'}]
                            },
                            {'type': 'paragraph', 'content': [{'type': 'text', 'text': 'Sequence:'}]},
                            {
                                'type': 'codeBlock',
                                'attrs': {'language': 'mermaid'},
                                'content': [{'type': 'text', 'text': 'sequenceDiagram\n    Alice->>Bob: Hello'}]
                            },
                            {
                                'type': 'codeBlock',
                                'attrs': {'language': 'python'},
                                'content': [{'type': 'text', 'text': 'print("hello")'}]
                            }
                        ]
                    })
                }
            }
        }

        # Extract and convert
        page_body = extract_body_from_api_response(api_response)
        converted, stats = convert_page_body(page_body)

        # Verify results
        assert stats['converted'] == 2
        assert len(converted['content']) == 5

        # First mermaid block converted
        assert converted['content'][1]['type'] == 'extension'
        assert converted['content'][1]['attrs']['extensionKey'] == 'mermaid'

        # Second mermaid block converted
        assert converted['content'][3]['type'] == 'extension'

        # Python code block preserved
        assert converted['content'][4]['type'] == 'codeBlock'
        assert converted['content'][4]['attrs']['language'] == 'python'

        # Paragraphs preserved
        assert converted['content'][0]['type'] == 'paragraph'
        assert converted['content'][2]['type'] == 'paragraph'
