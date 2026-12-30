# Skill Atlas Local Connector

This folder contains only generic connector source code. It contains no Skill catalog, Skill file, local path, credential, or scan result.

Run it on the computer whose local Skill catalog should appear in the dashboard:

```bash
cd connector
./run_connector.sh
```

The connector binds to `127.0.0.1:4178`. The public dashboard checks the loopback health endpoint and requests sanitized metadata from the local process. The connector discovers common Codex, Agents, workspace, and plugin-cache roots, plus optional roots from `~/.config/skill-atlas/roots.txt` or `SKILL_ATLAS_ROOTS`.

If Chrome has not granted the public GitHub Pages site Loopback access, open `http://127.0.0.1:4178/panel` instead. This serves the same blank dashboard from the local Connector, so the page and Connector share the loopback origin and no browser site permission is needed. The online URL remains available for browsers that have already granted the permission.

The connector has no upload endpoint and makes no outbound network calls. It returns Skill names and short descriptions after redaction. It skips symlinked roots and directories, does not return Skill bodies or absolute paths, and only accepts the dashboard origin or localhost development origins.
