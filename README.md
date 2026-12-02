# moe-skills

harukizmoe's reusable Agent Skills. One skill per directory under `skills/`,
`SKILL.md` as the entry point — every skill is self-contained and independently
installable.

## Skills

| Skill | Description | Version |
|---|---|---|
| [ai-workflow-bootstrap](skills/ai-workflow-bootstrap/) | Initialise a repository-level AI coding workflow with a gate that refuses agent self-reports: evidence bound to a content hash, reviews that name the commit they judged, handoffs and reviews that name their author, and architect/developer/reviewer roles. | 0.3.1 |
| [anime-into-photo](skills/anime-into-photo/) | Composite a 2D anime character into a photographed real-world scene: read the scene's light and camera, place and ground the figure, match colour, bridge the silhouette, unify texture. | 0.1.0 |
| [herdr-collab](skills/herdr-collab/) | Herdr layout and pane commands plus agent lifecycle: create panes, start agents, discover, verify, prompt, and read coding-agent results. | 0.1.2 |
| [portrait-retouch](skills/portrait-retouch/) | Retouch a portrait, and when explicitly asked, subtly reshape face, nose or body within an identity-preserving budget: diagnose light, exposure, colour, skin and silhouette; heal temporary defects; separate tone from texture; shape light; grade for skin continuity; verify at three scales with a measured gate and a geometry audit. Editor-agnostic. | 0.1.0 |

## Installation

Install a single skill with the [skills CLI](https://github.com/vercel-labs/skills):

```bash
# list available skills
npx skills add harukizmoe/moe-skills --list

# install one skill
npx skills add harukizmoe/moe-skills --skill herdr-collab

# install globally (across projects)
npx skills add harukizmoe/moe-skills --skill herdr-collab --global
```

The repo is the canonical source; installed copies are deployment targets.
Update with `npx skills update`.

## Development

- Layout: `skills/<name>/SKILL.md` (+ optional `references/`, `scripts/`, `tests/`).
- Skill name must equal its directory name and be unique repo-wide.
- Skills are self-contained: no inter-skill dependencies.
- Version each skill independently (SemVer); tag `herdr-collab/vX.Y.Z`;
  changelog per skill (`CHANGELOG.md`).
- `main` must always be installable. Behavior changes go through PRs.
- Local structure check: `python3 scripts/validate_skills.py` — the same script
  CI runs (`.github/workflows/validate.yml`). Standard library only; it needs no
  install. Tests for the validator: `python3 -m unittest discover -s tests -t .`.
- Portrait-retouch gate and geometry tests:
  `python3 -m unittest discover -s skills/portrait-retouch/tests` (needs Pillow
  and NumPy; CI installs both).

## License

MIT
