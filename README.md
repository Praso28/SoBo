# Multi-Platform Content Publishing System

A production-grade agentic system for creating and publishing social media content across YouTube, Instagram, and LinkedIn with mandatory approval gates, PostgreSQL audit trails, and video rendering capabilities.

## Architecture

### 4-Layer Design

```
Command Layer    -> User intent (CLI, API)
Agent Layer      -> Planning, content creation, rendering, publishing
Approval Layer   -> Human oversight with PostgreSQL audit trail
Executor Layer   -> Platform APIs (YouTube, Instagram, LinkedIn)
```

**Design Principles:**
- Agents propose actions but never execute
- Executors perform side effects but never decide
- Approval gates enforce human oversight
- All decisions are permanently auditable

## Installation

### Prerequisites

- Python 3.9 or higher
- PostgreSQL 12 or higher
- Platform API credentials (YouTube, Instagram, LinkedIn)

### Setup

```bash
# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your database and API credentials

# Initialize database
python db_setup.py --password YOUR_PG_PASSWORD
```

## Usage

### Basic Commands

```bash
# Interactive mode with full approval gates
python main.py

# Auto-plan with approval for specific platform
python main.py --auto-plan --platform youtube --quote-file "quotes/1.txt"

# Dry run (simulation mode, no external API calls)
python main.py --dry-run --quote-file "quotes/1.txt"

# Bypass approval (use with caution)
python main.py --no-approval --platform youtube --quote-file "quotes/1.txt"
```

### Platform-Specific Usage

```bash
# YouTube video upload
python main.py --platform youtube --quote-file "quotes/1.txt"

# Instagram post
python main.py --platform instagram --quote-file "quotes/2.txt"

# LinkedIn post
python main.py --platform linkedin --quote-file "quotes/3.txt"
```

## Features

### Video Rendering
- Automatic background video selection
- Text overlay with brightness-based positioning
- Audio integration
- H.264 MP4 output (1080x1920)

### Multi-Platform Support
- **YouTube**: Full video upload with metadata
- **Instagram**: Reel posting via Graph API with media hosting
- **LinkedIn**: UGC Post API with video processing

### Approval System
- PostgreSQL-backed audit trail
- Interactive approval prompts
- Complete content preview before execution
- Permanent decision logging with timestamps

### Content Generation
- Quote-based content from text files
- LLM integration (OpenAI GPT-4, Anthropic Claude)
- Template-based fallback (no API key required)

## Project Structure

```
agents/         Agent implementations (planner, creator, renderer, publisher, observer)
core/           Orchestrator, approval system, command handler
executors/      Platform API integrations
identity/       OAuth2 providers and credential management
utils/          Media hosting, logging utilities
tests/          Test suite
legacy/         Original monolithic implementation
```

## Configuration

### Environment Variables

```bash
# Database
PG_HOST=localhost
PG_PORT=5432
PG_DATABASE=content_system
PG_USER=postgres
PG_PASSWORD=your_password

# YouTube (Google OAuth2)
# Credentials handled via credentials.json

# Instagram (Facebook Graph API)
INSTAGRAM_APP_ID=your_app_id
INSTAGRAM_APP_SECRET=your_app_secret

# LinkedIn API v2
LINKEDIN_CLIENT_ID=your_client_id
LINKEDIN_CLIENT_SECRET=your_client_secret

# Media Hosting (for Instagram)
S3_BUCKET_NAME=your_bucket  # AWS S3
# OR
CLOUDINARY_URL=cloudinary://api_key:api_secret@cloud_name  # Cloudinary
```

### Database Setup

The system requires PostgreSQL with the following schema:

```sql
CREATE TABLE approvals (
    id SERIAL PRIMARY KEY,
    run_id VARCHAR(255) NOT NULL,
    stage VARCHAR(50) NOT NULL,
    content JSONB NOT NULL,
    decision VARCHAR(20) NOT NULL,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

Run `python db_setup.py` to initialize automatically.

## Testing

```bash
# Run all tests
pytest

# Run specific test file
pytest tests/test_agents.py

# Run with coverage
pytest --cov=agents --cov=core --cov=executors
```

## Authentication

### YouTube
1. Create project in Google Cloud Console
2. Enable YouTube Data API v3
3. Download `credentials.json` to project root
4. Run authentication: system will prompt for OAuth flow

### Instagram
1. Create app at developers.facebook.com
2. Add Instagram Graph API product
3. Configure redirect URI
4. Set environment variables
5. Run: `python -m identity.providers.instagram`

### LinkedIn
1. Create app at linkedin.com/developers/apps
2. Add 'Share on LinkedIn' product
3. Configure redirect URI
4. Set environment variables
5. Run: `python -m identity.providers.linkedin_provider`

## License

See LICENSE file for details.

## Contributing

See CONTRIBUTING.md for contribution guidelines.
