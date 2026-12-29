# Gradeually

A personal climbing training app: plan sessions, log what happened, see progress. Built with Django for one user and a Raspberry Pi.

**Status:** in development. See the [roadmap](docs/roadmap.md).

## Run it locally

Needs Python 3.13. With [uv](https://docs.astral.sh/uv/):

```
uv venv --python 3.13 --seed .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
export DEBUG=1
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Open <http://localhost:8000>. `DEBUG=1` is for development only.

## Documentation

| File | Answers |
|---|---|
| [Requirements](docs/requirements.md) | What does it do? |
| [Roadmap](docs/roadmap.md) | What comes first, and when is it finished? |
| [Architecture](docs/architecture.md) | How is it built? |
| [Data model](docs/data-model.md) | What is stored? |
| [Design system](docs/design-system.md) | How does it look and behave? |
| [Conventions](docs/conventions.md) | How is code written, tested and committed? |
| [Deployment](docs/deployment.md) | How does it run on the Pi? |
| [Decisions](docs/decisions.md) | Why is it this way? |
| [AI workflow](docs/ai-workflow.md) | Which skill or agent does what? |
| [Readiness checklist](docs/readiness-checklist.md) | What was agreed before coding? |

## Working with Claude Code

Open the repository in Claude Code. It loads `CLAUDE.md` automatically, which points to the rest.

1. Start with a workflow, such as `/new-feature roadmap step 1`.
2. Approve the plan.
3. Review the result against the roadmap checks.

To use an agent, ask for it by name: "Use the qa agent to test this change." If new skills or agents do not appear, restart the session.

With another AI tool, tell it to read `CLAUDE.md` first, then the relevant file in `.claude/skills/`.

## Changing the rules

Edit the file that owns the rule, record important changes in [decisions](docs/decisions.md), and keep personal data out: this repository is public.
