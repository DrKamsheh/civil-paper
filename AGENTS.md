## Main branch and production deployment

Work, commit, and push directly to `main`. Never create another branch or worktree. If a session starts on another branch, preserve existing work before switching to `main`.

Every push to `main`, including a merge, must trigger the configured production deployment through Celesto CI after its required checks pass. Verify the deployment for the pushed commit. When the production destination or publishable artifact is unknown, ask the owner before publishing.

## Single-commit history

`main` always holds exactly one commit with no parent. Every update replaces it, so the repository always looks like an initial commit. Amend and force-push, never stack commits:

```bash
git add -A && git commit --amend --reset-author && git push --force-with-lease origin main
```

`.github/workflows/single-commit.yml` collapses an ordinary push to `main` the same way. After it has run, resynchronise a local clone with `git fetch origin && git reset --hard origin/main` (this discards uncommitted local changes).

Replacing a commit does not erase it from GitHub: anyone with the old commit ID can still open it. Never commit private material, even briefly.
