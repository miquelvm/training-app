# AI workflow

- **Rules** (`CLAUDE.md`) always apply.
- **Docs** hold the facts.
- **Skills** hold methods. Specialist skills say how to work in an area; workflow skills say which steps to follow.
- **Agents** hold roles. They are optional: use one when a separate view or focused context helps. For small changes, one session with the right skill is enough.

## Workflows

Run by typing the command. Each one starts by reading the relevant docs.

| Activity | Command |
|---|---|
| Start a feature | `/new-feature` |
| Change existing behavior | `/change-feature` |
| Create or change a model | `/change-model` |
| Build a component or screen | `/build-component` |
| Review changes | `/review-changes` |
| Write and run tests | `/run-tests` |
| Fix a bug | `/fix-bug` |
| Refactor | `/refactor` |
| Update documentation | `/update-docs` |
| Check performance and the Pi | `/check-performance` |

Specialist skills: `django-backend`, `database-modeling`, `frontend`, `ui-ux`, `responsive-design`, `testing`, `performance`, `pi-deployment`.

## Agents

| Agent | Decides | Hands over |
|---|---|---|
| `architect` | Structure, fit with the data model and scope | Verdict and plan |
| `ui-ux` | Screen structure, wording, consistency | Screen description or findings |
| `backend` | Server implementation | View and context names |
| `frontend` | Browser implementation | Working screens and states checked |
| `qa` | Whether it is ready | Ready or not, with proof |
| `devops` | Runtime and deployment | Commands, checks, undo steps |

## Order for a full feature

1. `architect` checks the plan, if it crosses apps or changes the model
2. `ui-ux` describes new screens
3. **The user approves**
4. `backend`, then `frontend`
5. `ui-ux` reviews screens, `qa` tests
6. `devops`, if settings, packages or deployment changed
7. **The user accepts**

The main session coordinates and passes each result on. Agents do not run others. Two agents never edit the same files at once.

## Handoffs

Include the goal and requirement IDs, files changed, choices made, checks run with results, and open questions.

## Conflicts

1. Follow the priority order in `CLAUDE.md`.
2. If two agents disagree, the owner of the document decides: `architect` for structure and data, `ui-ux` for the interface, `devops` for runtime.
3. `qa` can declare work not ready. Only the user can accept a known problem.
4. If it changes scope, a decision, a dependency, the data model or the design system, stop and ask the user. Give options and a recommendation.
5. After agreement, update the owning document and `docs/decisions.md` before writing code.
