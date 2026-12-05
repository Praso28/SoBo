# Contributing Guidelines

Thank you for your interest in contributing to the Multi-Platform Content Publishing System. This document provides guidelines for contributing to the project.

## Getting Started

### Prerequisites

- Python 3.10 or higher
- PostgreSQL 12 or higher
- Git
- Basic understanding of agentic architectures

### Development Setup

1. Fork the repository
2. Clone your fork:
   ```bash
   git clone https://github.com/yourusername/content-publishing-system.git
   cd content-publishing-system
   ```
3. Create a virtual environment:
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # On Windows: .venv\Scripts\activate
   ```
4. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
5. Set up the database:
   ```bash
   python db_setup.py --password your_password
   ```

## Code Standards

### Architecture Principles

The system follows a strict 4-layer architecture:

1. **Command Layer**: User intent entry point
2. **Agent Layer**: Decision-making and planning
3. **Approval Layer**: Human oversight gate
4. **Executor Layer**: External API interactions

**Critical Rules:**
- Agents NEVER make API calls directly
- Executors NEVER contain business logic
- ALL actions must flow through the approval layer
- NO shortcuts around the architecture

### Python Style

- Follow PEP 8 guidelines
- Use type hints where applicable
- Maximum line length: 100 characters
- Use descriptive variable names
- Add docstrings to all public functions and classes

### Testing

- Write tests for all new features
- Maintain or improve code coverage
- Run the test suite before submitting:
  ```bash
  pytest
  ```
- Test files should mirror the source structure in `tests/`

### Commit Messages

Follow conventional commit format:

```
type(scope): brief description

Detailed explanation if needed

Fixes #issue_number
```

Types:
- `feat`: New feature
- `fix`: Bug fix
- `docs`: Documentation changes
- `test`: Test additions or modifications
- `refactor`: Code restructuring without behavior change
- `perf`: Performance improvements
- `chore`: Build process or auxiliary tool changes

## Pull Request Process

1. Create a feature branch:
   ```bash
   git checkout -b feature/your-feature-name
   ```

2. Make your changes following the code standards

3. Add or update tests as needed

4. Run the test suite:
   ```bash
   pytest
   ```

5. Update documentation if you've changed functionality

6. Commit your changes with clear messages

7. Push to your fork:
   ```bash
   git push origin feature/your-feature-name
   ```

8. Open a Pull Request against the main repository

### Pull Request Requirements

- Clear description of changes
- Reference related issues
- All tests passing
- No merge conflicts
- Updated documentation if applicable
- Code follows project style guidelines

## Areas for Contribution

### High Priority

- Additional platform integrations (Twitter, TikTok, etc.)
- Enhanced video rendering capabilities
- Improved LLM prompt engineering
- Performance optimizations
- Documentation improvements

### Medium Priority

- Additional content templates
- Analytics and metrics tracking
- Scheduled posting functionality
- Batch processing capabilities
- Enhanced error handling

### Low Priority

- UI/Web interface
- Mobile app integration
- Advanced workflow customization
- Plugin system

## Platform-Specific Guidelines

### Adding New Platforms

When adding support for a new platform:

1. Create executor in `executors/[platform].py`
2. Implement OAuth provider in `identity/providers/[platform].py`
3. Add platform-specific tests
4. Update documentation
5. Follow the existing executor pattern

Example structure:
```python
class PlatformExecutor:
    def execute(self, content: dict) -> dict:
        # Validate content
        # Make API calls
        # Return result with status
        pass
```

### Identity Providers

OAuth2 implementations should:
- Store tokens securely in `identity/store/`
- Handle token refresh automatically
- Provide clear authentication instructions
- Include error handling for common issues

## Testing Guidelines

### Test Structure

```python
def test_feature_name():
    # Arrange
    setup_test_data()
    
    # Act
    result = function_under_test()
    
    # Assert
    assert result == expected_value
```

### Test Coverage

Aim for:
- 80%+ overall coverage
- 100% coverage for critical paths (approval system, executors)
- Integration tests for end-to-end workflows
- Unit tests for individual components

## Documentation

### Code Documentation

- Add docstrings to all public APIs
- Include parameter descriptions
- Provide usage examples
- Document exceptions that may be raised

### User Documentation

- Update README.md for user-facing changes
- Add examples for new features
- Document new configuration options
- Include troubleshooting tips

## Questions or Issues?

- Check existing issues before creating new ones
- Use issue templates when available
- Provide detailed reproduction steps for bugs
- Include environment details (OS, Python version, etc.)

## License

By contributing, you agree that your contributions will be licensed under the same license as the project (see LICENSE file).
