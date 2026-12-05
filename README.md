# SoBo

[![CI](https://github.com/Praso28/SoBo/actions/workflows/ci.yml/badge.svg)](https://github.com/Praso28/SoBo/actions/workflows/ci.yml)

**Live demo: [praso28.github.io/SoBo](https://praso28.github.io/SoBo/)**, one real run with the rendered video and its result.

An agentic pipeline that turns a quote into a short vertical video and publishes it to YouTube, Instagram or LinkedIn, with a human approval gate before anything goes out.

```
CLI → PlannerAgent → CreatorAgent → [approval] → RendererAgent → PublisherAgent → Executor → ObserverAgent
       Plan           Content                    RenderResult     PublishResult              Observation
```

Every stage returns a typed dataclass from `core/schemas.py`, and the `Orchestrator` collects them into one `PipelineResult` audit record.

## What it does

- **Plans** whether to post (daily limit) and what type of content.
- **Creates** the post text from a quote file. Uses Anthropic or OpenAI when an API key is set, otherwise a deterministic template.
- **Renders** a 1080×1920 H.264 video with MoviePy: picks a background clip, places the text by brightness, adds audio.
- **Asks for approval** in the terminal, and logs every decision to PostgreSQL.
- **Publishes** through a platform executor. YouTube uses the Data API v3 resumable upload. Instagram (Graph API reels, via S3 or Cloudinary media hosting) and LinkedIn (UGC posts) executors are implemented; their tests need real credentials and are skipped in CI.
- **Dry-run mode** runs every stage except rendering and the platform call, so you can see the full result without credentials.

## Quick start (no credentials needed)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

printf 'Discipline is choosing between what you want now and what you want most.\nAbraham Lincoln\n' > quote.txt
python main.py --dry-run --no-approval --quote-file quote.txt --output-json result.json
```

The run prints the full `PipelineResult` and exits with status `simulated`.

## Real runs

1. **PostgreSQL** for the approval log: copy `.env.example` to `.env`, fill in `PG_*`, then run `python db_setup.py`.
2. **Assets** in the working directory: `bg_videos/*.mp4` (background clips), `font.ttf`, and `audio.mp3`.
3. **Platform credentials**
   - YouTube: create an OAuth client in Google Cloud with the YouTube Data API v3 enabled, save it as `credentials.json`, then run `python auth.py`.
   - Instagram: set `INSTAGRAM_APP_ID` / `INSTAGRAM_APP_SECRET`, run `python -m identity.providers.instagram`, and set `S3_BUCKET_NAME` or `CLOUDINARY_URL` for media hosting.
   - LinkedIn: set `LINKEDIN_CLIENT_ID` / `LINKEDIN_CLIENT_SECRET`, then run `python -m identity.providers.linkedin_provider`.
4. Run with approval gates (the default):

```bash
python main.py --platform youtube --quote-file quote.txt --style bold
```

Options: `--platform {youtube,instagram,linkedin}`, `--style {minimal,bold,elegant,dynamic}`, `--daily-limit N`, `--run-id ID`, `--dry-run`, `--no-approval`, `--output-json FILE`, `-v`. Run `python main.py` with no options for interactive mode.

Optional LLM settings: `ANTHROPIC_API_KEY` (+ `ANTHROPIC_MODEL`) or `OPENAI_API_KEY` (+ `OPENAI_MODEL`). Without either, the template generator is used.

## Project layout

```
main.py        CLI entry point
core/          schemas (typed contracts), orchestrator, approval gate + Postgres store
agents/        planner, creator, renderer (selector / compositor / encoder / validator), publisher, observer
executors/     YouTube, Instagram, LinkedIn API clients + factory
identity/      OAuth providers and credential lookup
utils/         media hosting (S3, Cloudinary, local)
tests/         unit, CLI smoke and Postgres integration tests
```

Design rules: agents decide but never cause side effects; executors cause side effects but never decide; nothing publishes without passing the approval gate unless `--no-approval` is given.

## Development

```bash
pip install -r requirements-dev.txt
ruff check .
pytest                                   # Postgres tests skip unless PG_HOST is set
PG_HOST=localhost PG_PASSWORD=... pytest # include them
```

CI runs lint plus the test suite on Python 3.10–3.12 against a PostgreSQL 16 service.

## License

Apache 2.0. See [LICENSE](LICENSE). Contribution notes are in [CONTRIBUTING.md](CONTRIBUTING.md).
