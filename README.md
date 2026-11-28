# CargoMatch

GraphRAG-enabled specialised logistics provider recommendation — Chennai academic prototype.

## Status
Phase 0 planning baseline; no runnable application yet. Start with [roadmap](docs/IMPLEMENTATION_ROADMAP.md), [architecture](docs/ARCHITECTURE.md), [traceability](docs/REQUIREMENTS_TRACEABILITY.md), [data strategy](docs/DATA_STRATEGY.md) and [testing strategy](docs/TESTING_STRATEGY.md). Original SRS, PRD and UI reference are in `docs/reference/`. Review proposed decisions D-01–D-08 in the roadmap. Academic approval is pending.

## Windows / VS Code setup
Install Git, VS Code, Docker Desktop with WSL 2, Python 3.12 and Node.js 22 LTS (proposed development versions; compatibility to be verified in Phase 1). Restart the terminal after installation. Start Docker Desktop in Linux container mode. In PowerShell run:

```powershell
git --version
code --version
wsl --status
docker version
docker compose version
py -3.12 --version
node --version
npm --version
```

From the extracted CargoMatch folder:

```powershell
code .
git init -b main
git add .
git commit -m "docs: establish CargoMatch Phase 0 baseline"
```

Review staged files before committing. Create an empty private GitHub repository if desired, then use its actual URL with `git remote add origin` and `git push -u origin main`. No remote is configured by this package. Keep academic reference documents private unless authorized to publish.

## Next
Phase 1 adds actual application scaffolding, dependency manifests, environment template, Docker Compose and smoke tests. No Gemini key is needed for Phase 0. Never share or commit credentials.
