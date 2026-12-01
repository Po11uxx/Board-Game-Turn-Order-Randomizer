# AI Coder — Board Game Turn Order Randomizer

AI Coder turns a software description and explicit requirements into a small **Python/Gradio application and executable pytest tests**. Three Gemini-powered agent roles communicate through real Model Context Protocol (MCP) servers. The platform runs verification in Docker, reports results and model usage, and permits up to two application repair rounds.

## What the platform does

- Accepts an editable description and numbered requirements through an English Gradio UI.
- Generates application source, tests, a README and fixed dependency instructions.
- Validates contracts and test mappings, executes tests, and checks application startup.
- Displays source, tests, verification evidence, live MCP activity and Gemini usage.
- Provides a local container preview for passed runs and a downloadable artifact ZIP.
- Preserves failure diagnostics and supports bounded recovery without changing the model automatically.

## Architecture

```text
Gradio UI: description + requirements
                  |
        Deterministic host / MCP client
                  |
     Planner → Developer → Tester
       (separate stdio MCP servers)
                  |
       Docker tests + startup check
                  |
       Passed → Preview / Download
       Failed → Developer repair (up to 2 rounds)
       Error  → Diagnostics and recovery guidance
```

| Component | Responsibility |
| --- | --- |
| Planner | `plan_requirements`: preserve requirements, define interfaces and acceptance criteria |
| Developer | `generate_application` and `repair_application`: produce or repair application files |
| Tester | `generate_tests`: create tests from the original request and agreed specification |
| Host | Route MCP calls, validate outputs, manage artifacts, lock tests and control repair limits |
| Docker runner | Execute generated code in a restricted container and return verification evidence |

The host chooses the sequence. Agent instructions come from `agents/COMMON.md` and each role's `AGENT.md`. The Tester does not receive the Developer's source as its test-design input.

## Quick Start

Commands below use macOS/Linux shell syntax. Run project commands from the repository root.

### 1. Prerequisites

- Python **3.14+** and Git.
- Docker installed and its engine running; on macOS, start Docker Desktop.
- A Gemini API key with access to the configured model.
- Network access for initial installation, image building and Gemini requests.

```sh
python3 --version
docker --version
docker info --format '{{.ServerVersion}}'
```

`docker --version` checks the CLI only. `docker info` must succeed before generation.

### 2. Get the project and install dependencies

```sh
git clone https://github.com/Po11uxx/Board-Game-Turn-Order-Randomizer.git
cd Board-Game-Turn-Order-Randomizer
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.lock.txt
```

If you already have a checkout and working virtual environment, use those rather than recreating them. After pulling changes, reinstall dependencies if the lock file changed.

### 3. Configure Gemini

Create the local configuration without overwriting an existing key:

```sh
if [ ! -f .env ]; then
  cp .env.example .env
fi
```

Edit `.env` locally:

```dotenv
GEMINI_API_KEY=your_api_key_here
GEMINI_MODEL=gemini-3.5-flash-lite
```

The model ID is configurable; availability and quota depend on your account. The platform never chooses a fallback model automatically. Do not commit or share your actual key. `.env` is ignored by Git.

Existing exported environment variables take precedence over `.env`. Restart the platform after changing configuration.

### 4. Build the runner and launch

```sh
docker build -t ai-coder-runner:1 runtime
python -m ai_coder.ui
```

Open the URL printed by Gradio, normally **http://127.0.0.1:7860**. Keep the terminal running. The generated application's preview uses a different localhost port.

Rebuild the runner whenever `runtime/` changes. In particular, the coverage verification update requires a rebuilt image that returns executed test names; an older image cannot establish that coverage.

### 5. Generate and inspect an application

1. Edit **Software description** and **Requirements**. Use one unique ID per line, such as `R1: Accept 2 to 20 players.` Keep the supplied defaults for the full randomizer task.
2. Click **Generate application**. Follow **Run status** and **MCP activity** while the roles work.
3. Review **Overview** for test counts, startup verification, repair rounds and manual checks.
4. Inspect **Application** and **Tests**; expand the code viewer as needed. Review execution evidence and requirement mappings.
5. Open **Usage** for per-agent, per-run and cumulative API/token statistics. Graphical and JSON views are available.
6. For a passed run, click **Open isolated preview** and manually exercise the generated application. Check player-count warnings, duplicate/blank names, reshuffling, editing and reset.
7. Download the project ZIP. For failed runs, use the diagnostic download to inspect available artifacts and reports.
8. Click **Stop preview** when finished. Use **Generate again** to start a new run with additional API usage.

`PASSED` means the executed tests, mapped automated test presence and startup check passed. It does not prove every natural-language requirement or browser interaction. Test assertions and model-authored coverage explanations still require review.

### Daily startup and shutdown

After first-time setup, start Docker, open a terminal in the repository and run:

```sh
source .venv/bin/activate
python -m ai_coder.ui
```

Stop the preview, then press `Ctrl+C` in the platform terminal. Restart after Python/configuration changes. Avoid running multiple platform instances against the same workspace.

## Failure handling and troubleshooting

| Symptom / state | Meaning and next step |
| --- | --- |
| `NOT RUN` | Docker or the runner image is unavailable. Start Docker or build `ai-coder-runner:1`, then generate again. |
| Gemini HTTP 503 / temporary service error | The adapter retries within a four-attempt budget, with approximately 5/10/20-second backoff plus jitter. If exhausted, wait and generate again. |
| Model/key access error | Check your local configuration and account access to the exact model. No fallback is used. |
| `FAILED` | Application verification failed after bounded repair. Inspect Run details and Tests; do not treat the diagnostic ZIP as a verified application. |
| `ERROR` | A model, test-preparation, coverage or infrastructure error stopped the run. Read the specific details before restarting. |
| Coverage tests were not executed | Check the mapping and tests; if the runner predates the coverage update, rebuild the image. |
| Preview fails | Check Docker and the displayed startup error. Preview failure does not change the saved generation result. |
| Address already in use | Stop the earlier platform process, or use the actual URL printed by the current launch. |

Specific invalid test-preparation outputs may be regenerated once **before execution**. Executed tests are then locked. Application repair is limited to two rounds; API retry is a separate mechanism. Generation and preview operations share a queue to prevent overlapping state changes.

## Usage tracking

Every Gemini attempt is recorded before the request. Returned `usage_metadata` is saved before output parsing, including responses whose generated JSON is invalid.

- Input: `prompt_token_count`.
- Output: `candidates_token_count`.
- Reasoning, when supplied: `thoughts_token_count`.
- Total: `total_token_count`, taken directly from the provider without adding reasoning again.

Missing metadata is marked **unknown**, not assumed to be zero. Failed requests still count as API attempts. One MCP tool invocation may make multiple API attempts; MCP calls, API calls and test executions are separate metrics.

## Files and generated outputs

| Path | Purpose |
| --- | --- |
| `ai_coder/` | UI, orchestration, MCP client/server, model adapter, usage, artifacts and Docker control |
| `agents/` | Shared and role-specific model instructions |
| `runtime/` | Docker image and trusted container verification entrypoint |
| `tests/` | Regression tests for the platform itself |
| `docs/` | Design, development, operation and attribution documents |
| `runs/<run_id>/` | Local request/specification, generated files, reports, trace, usage and ZIP |
| `runs/usage.jsonl` | Persistent cumulative API ledger; deleting it removes cumulative evidence |

A generated application contains `app.py`, `logic.py`, `README.md`, host-supplied `requirements.txt`, and `tests/test_*.py`. Available evidence is included in its `project.zip`. Failed runs may have incomplete artifacts.

**Course submission:** the UI's generated application ZIP is not the AI Coder repository ZIP. Submit the repository ZIP from GitHub as required by the assignment. Local run data, `.env`, and private preparation documents are not part of that repository package.

## Execution boundaries

Generated code executes in Docker, not the host Python process. Test containers use a non-root user, read-only source/root filesystem, disabled networking, dropped capabilities, and bounded resources and time. Backend Gemini credentials are not passed to these containers.

Preview containers publish only to localhost but use ordinary bridge networking and **can access the internet**. This is a local course-demo environment, not a public multi-user execution service or an absolute security guarantee.

## Verification

```sh
.venv/bin/python -m pytest tests -q
```

Local verification on **November 30, 2026**:

- 58 platform regression tests passed, with one dependency deprecation warning.
- The rebuilt Docker runner verified an existing saved application: 8 tests passed, startup succeeded, and all eight executed test names were reported.
- This check did not make new Gemini requests or establish complete browser-level requirement coverage.

Some platform tests use deterministic fake model/runner responses; MCP discovery uses real stdio processes. Keep those checks distinct from live Gemini generation and generated-application validation.

## Further reading and attribution

- [Detailed run guide](docs/RUN_GUIDE_EN.md)
- [Platform overview](docs/PLATFORM_OVERVIEW.md)
- [Recovery state machine](docs/RECOVERY_STATE_MACHINE.md)
- [Development record](docs/DEVELOPMENT.md)
- [System design](docs/FINAL_PROJECT_DESIGN.md)
- [OpenHands reference and attribution](docs/OPENHANDS_REFERENCE.md)

OpenHands is a conceptual reference; the current attribution record identifies no copied OpenHands implementation code. MCP, Google GenAI, Gradio and other dependencies retain their respective authorship and licenses. The usage-ledger approach builds on the group's Assignment 2 work.
