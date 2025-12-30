"""Tests for fetch_page_body.py"""

import json
import pytest
from unittest.mock import patch, MagicMock
from urllib.error import HTTPError

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fetch_page_body import fetch_page_body


class TestFetchPageBody:
    """Tests for fetch_page_body function."""

    @patch('fetch_page_body.urllib.request.urlopen')
    def test_successful_fetch(self, mock_urlopen):
        """Test successful page fetch."""
        mock_response = MagicMock()
        mock_response.read.return_value = json.dumps({
            'id': '12345',
            'title': 'Test Page',
            'body': {
                'atlas_doc_format': {
                    'value': '{"type": "doc", "content": []}'
                }
            }
        }).encode('utf-8')
        mock_response.__enter__ = MagicMock(return_value=mock_response)
        mock_response.__exit__ = MagicMock(return_value=False)
        mock_urlopen.return_value = mock_response

        result = fetch_page_body('example.atlassian.net', '12345', 'user@example.com', 'token123')

        assert result['id'] == '12345'
        assert result['title'] == 'Test Page'

    @patch('fetch_page_body.urllib.request.urlopen')
    def test_constructs_correct_url(self, mock_urlopen):
        """Test that the correct API URL is constructed."""
        mock_response = MagicMock()
        mock_response.read.return_value = b'{}'
        mock_response.__enter__ = MagicMock(return_value=mock_response)
        mock_response.__exit__ = MagicMock(return_value=False)
        mock_urlopen.return_value = mock_response

        fetch_page_body('myinstance.atlassian.net', '999', 'user@test.com', 'mytoken')

        # Check the URL passed to urlopen
        call_args = mock_urlopen.call_args
        request = call_args[0][0]
        assert request.full_url == 'https://myinstance.atlassian.net/wiki/api/v2/pages/999?body-format=atlas_doc_format'

    @patch('fetch_page_body.urllib.request.urlopen')
    def test_sets_authorization_header(self, mock_urlopen):
        """Test that Basic Auth header is set correctly."""
        import base64

        mock_response = MagicMock()
        mock_response.read.return_value = b'{}'
        mock_response.__enter__ = MagicMock(return_value=mock_response)
        mock_response.__exit__ = MagicMock(return_value=False)
        mock_urlopen.return_value = mock_response

        fetch_page_body('example.atlassian.net', '123', 'user@example.com', 'secret_token')

        request = mock_urlopen.call_args[0][0]
        auth_header = request.get_header('Authorization')

        # Decode and verify credentials
        assert auth_header.startswith('Basic ')
        encoded = auth_header.split(' ')[1]
        decoded = base64.b64decode(encoded).decode('utf-8')
        assert decoded == 'user@example.com:secret_token'

    @patch('fetch_page_body.urllib.request.urlopen')
    def test_sets_accept_header(self, mock_urlopen):
        """Test that Accept header is set to application/json."""
        mock_response = MagicMock()
        mock_response.read.return_value = b'{}'
        mock_response.__enter__ = MagicMock(return_value=mock_response)
        mock_response.__exit__ = MagicMock(return_value=False)
        mock_urlopen.return_value = mock_response

        fetch_page_body('example.atlassian.net', '123', 'user@example.com', 'token')

        request = mock_urlopen.call_args[0][0]
        assert request.get_header('Accept') == 'application/json'

    @patch('fetch_page_body.urllib.request.urlopen')
    @patch('fetch_page_body.sys.exit')
    def test_handles_http_error(self, mock_exit, mock_urlopen):
        """Test HTTP error handling."""
        mock_urlopen.side_effect = HTTPError(
            url='https://example.atlassian.net/wiki/api/v2/pages/123',
            code=404,
            msg='Not Found',
            hdrs={},
            fp=None
        )

        fetch_page_body('example.atlassian.net', '123', 'user@example.com', 'token')

        mock_exit.assert_called_once_with(1)

    @patch('fetch_page_body.urllib.request.urlopen')
    @patch('fetch_page_body.sys.exit')
    def test_handles_unauthorized_error(self, mock_exit, mock_urlopen):
        """Test 401 Unauthorized error handling."""
        mock_urlopen.side_effect = HTTPError(
            url='https://example.atlassian.net/wiki/api/v2/pages/123',
            code=401,
            msg='Unauthorized',
            hdrs={},
            fp=None
        )

        fetch_page_body('example.atlassian.net', '123', 'user@example.com', 'bad_token')

        mock_exit.assert_called_once_with(1)
