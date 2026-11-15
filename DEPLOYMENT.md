# Deploy SignalDesk without a card

## Hosting provider

Render requested card verification on this account even with its Free plan selected. That prompt was cancelled; no card was entered and no service was created. Do not use that flow when card-free hosting is required. The deployment package is also compatible with Northflank Docker services. Northflank currently advertises a free Sandbox with no card needed; use only that plan, never a paid plan. [Official plan details](https://northflank.com/pricing). Account creation and provider verification remain subject to the provider.

For Northflank, connect the private project repository, select the repository-root Dockerfile, expose HTTP port10000 and set SIGNALDESK_MODE=free, PORT=10000, SIGNALDESK_ACCESS_PASSWORD and SIGNALDESK_PUBLIC_HOST (the exact generated service hostname, without https://). The default username is analyst. Set the readiness path to /healthz. The public hostname can be copied from the service port settings. The container refuses to start without a configured host and password.

## What the free online version provides

The free-host configuration uses a **free compute plan with no paid disk**. It opens the real, previously computed Amazon results: 100,500 reviews, 13,431 issue groups and 137,331 evidence links. These are stored analysis outputs from the original models, not invented or newly trained results.

The full laptop application and its model files remain unchanged. A separate deployment wrapper applies these online limits:

- New uploads: at most 5,000 rows and 5 MiB.
- Existing results, review search, evidence, reports and investigation notes remain available.
- Reanalysis of a dataset larger than 5,000 rows is explicitly rejected with instructions to use the laptop application. Smaller imported datasets can be analyzed.
- The free host has temporary storage. Changes may disappear when Render replaces or restarts the service. Download reports to keep your work. The laptop version has normal persistent local storage.
- The service can sleep when unused. The first visit after sleep can take longer.

A visible banner explains these limits in the hosted application. Free hosting is suitable for a small shared demonstration, not durable customer-data storage or a concurrent enterprise workload.

## Optional Render setup (blocked by card verification on this account)

Connect a Render account to the private project repository. Select Docker as the language/runtime, branch `main`, repository-root Dockerfile, and the Free plan ($0). Do not attach a disk or select a paid compute plan.

Set these environment variables directly in Render:

| Key | Value |
|---|---|
| `SIGNALDESK_MODE` | `free` |
| `SIGNALDESK_ACCESS_PASSWORD` | A privately saved password of at least 16 characters |

The username defaults to `analyst`. Render supplies `PORT` and `RENDER_EXTERNAL_HOSTNAME`. Do not send the password in chat or commit it to GitHub. Set the health check path to `/healthz`.

Use the included `render.yaml` through Render's Blueprint flow, or enter the same settings in the New Web Service form. Review the final price and ensure it is $0 before deploying.

## How startup works

1. The Docker build extracts and checksum-verifies the normalized corpus and a public-only database snapshot.
2. The snapshot contains only the Amazon dataset and its completed analysis. It excludes private uploads, workflow decisions, audit entries and old jobs.
3. On a fresh hosted filesystem, the snapshot is copied to the working database. The free server opens it without recomputing the large corpus.
4. A password-protected Nginx gateway accepts web requests and forwards them to the unchanged application on its local address.
5. The free wrapper limits imports and large reanalysis. The original engine and model artifacts are used for small imported datasets.

The snapshot manifest and split archive parts are in `deployment/snapshot/`. `scripts/build_public_snapshot.py` reproduces that package from a local workspace while removing all non-public datasets and all action history. Snapshot generation does not train models.

## Checks before calling it live

The local Docker test command is:

```sh
docker build -t signaldesk:handover .
.venv/bin/python scripts/verify_container.py --free
```

It runs with a 512 MiB memory cap, no extra swap and a 0.1 CPU quota. It checks anonymous/password rejection, cross-site POST rejection, access to the complete computed queue, explicit upload/reanalysis limits, a small import and persistence across a process restart. The same checks apply to compatible Northflank Docker hosting. A service replacement can still discard temporary data; persistence across one container restart does not establish durable cloud storage.

After deployment, check the generated HTTPS address, password login, full results, evidence and exports. Cloud build behavior and free-tier availability must be verified separately; local tests do not establish a live Render deployment.

## If permanent online storage is needed later

Render persistent disks require a paid plan. The earlier proposed paid setup was not authorized and is not the default. Consider it only after approving a new budget. The full application can use one instance and a persistent SQLite disk; multiple organizations, individual user accounts and role-based access would require additional work.

References: [Render free-service limits](https://render.com/docs/free), [compute plans](https://render.com/docs/compute-plans), [persistent disks](https://render.com/docs/disks), [Blueprint configuration](https://render.com/docs/blueprint-spec).
