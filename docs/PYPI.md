# PyPI publishing

Agent Receipts is ready for PyPI trusted publishing. No API token should be stored in the repository.

One-time setup by the project owner:

1. Create or sign in to the PyPI account.
2. Add a pending trusted publisher for project `agent-receipts`, owner `ericknas85`, repository `agent-receipts`, workflow `publish.yml`, environment `pypi`.
3. Create the GitHub environment named `pypi`.
4. Publish a GitHub release. The workflow builds the package and publishes through OpenID Connect.

Until that one-time account setup is done, install from GitHub:

```bash
pipx install git+https://github.com/ericknas85/agent-receipts.git
```
