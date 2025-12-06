"""Integration tests for the CLI."""

import json
import os
import tempfile
from datetime import date, timedelta

import pytest
from click.testing import CliRunner

from reserve_online.cli import main, EXIT_SUCCESS, EXIT_VALIDATION


class TestCLI:
    """Tests for the CLI interface."""
    
    @pytest.fixture
    def runner(self):
        """Create CLI test runner."""
        return CliRunner()
    
    def test_help(self, runner):
        """Test --help option."""
        result = runner.invoke(main, ['--help'])
        assert result.exit_code == 0
        assert 'reserve-online.net' in result.output
    
    def test_search_help(self, runner):
        """Test search --help."""
        result = runner.invoke(main, ['search', '--help'])
        assert result.exit_code == 0
        assert '--property' in result.output
        assert '--checkin' in result.output
        assert '--nights' in result.output
    
    def test_version(self, runner):
        """Test --version option."""
        result = runner.invoke(main, ['--version'])
        assert result.exit_code == 0
        assert '1.0.0' in result.output
    
    def test_search_validation_error_past_date(self, runner):
        """Test validation error for past date."""
        result = runner.invoke(main, [
            'search',
            '-p', 'grand-forest',
            '-c', '2020-01-01',
            '-n', '1',
        ])
        assert result.exit_code == EXIT_VALIDATION
        
        # Output should be valid JSON
        data = json.loads(result.output)
        assert data['success'] is False
        assert data['error_type'] == 'validation'
    
    def test_search_validation_error_zero_adults(self, runner):
        """Test validation error for zero adults."""
        checkin = (date.today() + timedelta(days=30)).isoformat()
        result = runner.invoke(main, [
            'search',
            '-p', 'grand-forest',
            '-c', checkin,
            '-n', '1',
            '-a', '0',
        ])
        assert result.exit_code == EXIT_VALIDATION
        
        data = json.loads(result.output)
        assert data['success'] is False
        assert data['error_type'] == 'validation'
    
    def test_search_output_is_valid_json(self, runner):
        """Test that search output is valid JSON."""
        checkin = (date.today() + timedelta(days=30)).isoformat()
        result = runner.invoke(main, [
            'search',
            '-p', 'grand-forest',
            '-c', checkin,
            '-n', '1',
        ])
        
        # Should be valid JSON regardless of success/error
        data = json.loads(result.output)
        assert 'success' in data
    
    def test_search_pretty_output(self, runner):
        """Test --pretty flag formats JSON."""
        checkin = (date.today() + timedelta(days=30)).isoformat()
        result = runner.invoke(main, [
            'search',
            '-p', 'grand-forest',
            '-c', checkin,
            '-n', '1',
            '--pretty',
        ])
        
        # Pretty output should have newlines and indentation
        assert '\n' in result.output
        # Should still be valid JSON
        data = json.loads(result.output)
        assert 'success' in data
    
    def test_search_output_to_file(self, runner):
        """Test --output flag writes to file."""
        checkin = (date.today() + timedelta(days=30)).isoformat()
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            output_path = f.name
        
        try:
            result = runner.invoke(main, [
                'search',
                '-p', 'grand-forest',
                '-c', checkin,
                '-n', '1',
                '-o', output_path,
            ])
            
            # File should exist and contain valid JSON
            assert os.path.exists(output_path)
            with open(output_path, 'r') as f:
                data = json.load(f)
            assert 'success' in data
        finally:
            if os.path.exists(output_path):
                os.unlink(output_path)
    
    def test_search_required_options(self, runner):
        """Test that required options are enforced."""
        # Missing --property
        result = runner.invoke(main, [
            'search',
            '-c', '2026-01-01',
            '-n', '1',
        ])
        assert result.exit_code != 0
        assert 'property' in result.output.lower() or 'required' in result.output.lower()
        
        # Missing --checkin
        result = runner.invoke(main, [
            'search',
            '-p', 'grand-forest',
            '-n', '1',
        ])
        assert result.exit_code != 0
        
        # Missing --nights
        result = runner.invoke(main, [
            'search',
            '-p', 'grand-forest',
            '-c', '2026-01-01',
        ])
        assert result.exit_code != 0


@pytest.mark.slow
class TestCLILive:
    """Live CLI tests that make real HTTP requests."""
    
    @pytest.fixture
    def runner(self):
        """Create CLI test runner."""
        return CliRunner()
    
    def test_live_search(self, runner):
        """Test live search via CLI."""
        checkin = (date.today() + timedelta(days=30)).isoformat()
        result = runner.invoke(main, [
            'search',
            '-p', 'portariahotel',
            '-c', checkin,
            '-n', '1',
            '-a', '2',
        ])
        
        # Should be valid JSON
        data = json.loads(result.output)
        assert 'success' in data
        
        if data['success']:
            assert result.exit_code == EXIT_SUCCESS
            assert 'rooms' in data
    
    def test_live_search_with_all_options(self, runner):
        """Test live search with all options."""
        checkin = (date.today() + timedelta(days=30)).isoformat()
        result = runner.invoke(main, [
            'search',
            '--property', 'portariahotel',
            '--checkin', checkin,
            '--nights', '2',
            '--rooms', '1',
            '--adults', '2',
            '--children', '1',
            '--language', 'en',
            '--pretty',
        ])
        
        data = json.loads(result.output)
        assert 'success' in data
