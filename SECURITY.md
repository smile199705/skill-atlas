# Security

Do not commit API keys, access tokens, passwords, private local paths, installed Skill contents, plugin caches, or account data.

This repository is a public static dashboard shell and should not require credentials to run.

The public build is intentionally empty. Keep personal Skill names, descriptions, command names, installation sources, local paths, and Skill file contents in a private local copy.

The public page may connect to a separately installed local Connector on `127.0.0.1`. The Connector uses an origin allowlist and a client header, returns sanitized metadata only, and has no upload endpoint.
