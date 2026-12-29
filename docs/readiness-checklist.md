# Readiness checklist

Application code starts only when every item is ticked.

## User review
- [ ] [Requirements](requirements.md) describe the right app
- [ ] [Roadmap](roadmap.md) has the right MVP and order
- [ ] [Architecture](architecture.md) and [data model](data-model.md) are accepted
- [ ] [Design system](design-system.md) has the right look and wording
- [x] Proposed decisions D-16 to D-26 in [decisions](decisions.md) are accepted or changed
- [x] A real training week has been checked against the data model, without saving it in the repository

## Environment
- [ ] Development computer has Python 3.13 and Git
- [x] The Pi has a fixed home network address
- [ ] Tailscale works between the Pi and the phone
- [ ] The Pi has at least 2 GB of free storage and port 8000 is free

## Repository
- [x] No personal training data, addresses or secrets
- [x] Documentation is committed and pushed

## Approval
- [ ] The user has explicitly approved starting roadmap step 1

After approval: update the status in `CLAUDE.md` and the current step in `docs/roadmap.md`, mark the accepted decisions as Agreed, then run `/new-feature` for step 1.
