# Aquarela

Paint, draw and label freely. Your data never leaves your machine.

Aquarela is an open source data labeling tool. It runs local first, syncs through a server you host yourself, and works with any AI model. No paid tiers, no locked features.

## Usage

```bash
aquarela ~/photos
```

This creates a project for the folder, or reopens it, and opens the labeling
tool at http://localhost:8080. Use `--port` to pick another port and
`--no-browser` to skip opening the browser. Data lives in
`~/.aquarela/aquarela.db`.

Early development. See the [roadmap](ROADMAP.md) for what comes next and
[CONTRIBUTING.md](CONTRIBUTING.md) to propose ideas or report bugs.
