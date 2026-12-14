# stabiliserver: agent instructions

FastAPI service that ingests Dink (RuneLite plugin) webhooks and bot submissions for the Stability OSRS clan. It is one of four repos that run as one system: `stabilibot`, `stabiliserver`, `stabilisite-backend`, `stabilisite` (all under `github.com/Fuzznip`).

## Branch and PR flow

- `staging` is the default branch. `main` is the release branch.
- Flow: task branch → pull request into `staging` → release pull request `staging` → `main`.
- Cut task branches from `origin/staging`, and open every pull request against `staging`. Use `origin/main` as the base only for a production hotfix.
- Open a `staging` → `main` release pull request only when asked for a release.
- Never commit to or push `staging` or `main` directly.
- Merging to `staging` deploys the Railway `staging` environment, which posts to the Discord test server and forwards to the staging backend. Merging to `main` deploys production.

## What this repo owns

- Parsing Dink payloads, trigger matching, screenshot upload to S3, and forwarding normalized submissions to the backend (`API`, with `utils/backend.BACKEND_HEADERS`).
- It posts submission messages to Discord through webhook URLs only (`WEBHOOK_URL` and the other webhook env vars). It never uses the Discord SDK or a bot token; that belongs in `stabilibot`.
- It does not touch the database, and it does not hold scoring or event rules. Those belong in `stabilisite-backend`.
- Do not hardcode webhook URLs, channel IDs or thread IDs. They differ between staging and production and come from env vars.

## Cross-repo changes

- When a change alters a contract (endpoint path, payload shape, auth, env var), find every consumer in the other repos and change them in the same task: one branch and one pull request per repo, same task name, each description linking the others and stating the merge order.
- The provider merges and deploys before the consumer. Prefer additive changes so each pull request is safe to deploy alone.
- New env vars go in `example.env` and are called out in the pull request, because they are set in Railway by hand, once for staging and once for production.

## Verification

- There is no test suite. At minimum, import-check the modules you changed, and say in your report what you could not run.
- Never commit `.env` files or secrets.
