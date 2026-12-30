# Skill Atlas

A privacy-safe static dashboard shell for browsing a Skill catalog.

## Run locally

Open `index.html` directly in a browser. No Node.js, Python, package manager, server, API key, database, or external service is required.

For a local HTTP server, use any static file server, for example:

```bash
python3 -m http.server 8000
```

Then open <http://localhost:8000>.

## Included

- Search by Skill name, category, and description
- Category and source filters
- Grid and list views
- Favorites stored in browser `localStorage`
- Light and dark themes
- Skill detail dialogs with copyable invocation examples
- Responsive desktop and mobile layouts

The public repository contains the dashboard UI with an empty catalog. When a separately installed local Connector is running, the page can request sanitized metadata from `127.0.0.1`. The Connector keeps that data on the current computer. The repository does not contain personal Skill names, descriptions, invocation names, installation sources, local paths, installed Skills, plugin packages, account data, credentials, or API keys.

For a browser that has not granted the GitHub Pages site Loopback access, run `connector/run_connector.sh` and open `http://127.0.0.1:4178/panel`. This is the same blank shell served locally by the Connector, so it can read the current computer without a public-site permission prompt.

## Refreshing the catalog

This repository is intentionally a blank public dashboard. A local Connector can discover and read allowlisted Skill roots on the current computer, then return metadata directly to the browser over loopback. No generated personal catalog is committed or published.

## License

The dashboard source is provided for personal use. The included font license is in [`src/OFL.txt`](src/OFL.txt).
