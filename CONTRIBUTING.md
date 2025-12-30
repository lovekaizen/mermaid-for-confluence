# Contributing to Confluence Mermaid Converter

Thank you for your interest in contributing! This document provides guidelines for contributing to the project.

## Getting Started

1. Fork the repository
2. Clone your fork locally
3. Create a virtual environment:
   ```bash
   python3 -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```
4. Install development dependencies:
   ```bash
   pip install -e ".[dev]"
   ```

## Development Workflow

### Running Tests

```bash
pytest
```

With coverage:
```bash
pytest --cov=. --cov-report=term-missing
```

### Code Style

This project follows PEP 8 style guidelines. Please ensure your code:
- Uses 4 spaces for indentation
- Has meaningful variable and function names
- Includes docstrings for functions and classes
- Keeps line length under 100 characters

### Making Changes

1. Create a new branch for your feature or bugfix:
   ```bash
   git checkout -b feature/your-feature-name
   ```

2. Make your changes and add tests

3. Ensure all tests pass:
   ```bash
   pytest
   ```

4. Commit your changes with a descriptive message:
   ```bash
   git commit -m "Add feature: description of your changes"
   ```

5. Push to your fork and submit a pull request

## Pull Request Guidelines

- Provide a clear description of the changes
- Include any relevant issue numbers
- Ensure all tests pass
- Update documentation if needed
- Keep pull requests focused on a single change

## Reporting Issues

When reporting issues, please include:
- A clear description of the problem
- Steps to reproduce the issue
- Expected vs actual behavior
- Python version and OS
- Any relevant error messages or logs

## Questions?

Feel free to open an issue for any questions about contributing.
