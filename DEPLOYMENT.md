# Deploy SignalDesk on Render

## What is ready and what is not live

The repository includes a Docker image definition, a Render Blueprint (`render.yaml`) and a password-protected web gateway. The gateway forwards requests to the unchanged Python application on its local address. The original model files and scoring policy remain the same. These files prepare a deployment; they do not establish that a cloud service is live.

## What the account owner needs to provide

1. A Render account connected to the private `harshaarul/signaldesk` repository.
2. Approval of the monthly compute and disk cost displayed by Render before creating the service. The Blueprint selects Standard compute and a 5 GB persistent disk. Verify the current price in Render; no purchase has been authorized by merely connecting the account.
3. A workspace password of at least 16 characters, entered directly into Render's secret field `SIGNALDESK_ACCESS_PASSWORD`. Default username: `analyst`. Do not commit or paste the password into GitHub/chat.

No model-provider API key, external database account or GPU is needed. Standard compute is selected for memory headroom over the recorded local full-process peak of about 1 GiB; cloud resource behavior still needs measurement.

## Create the service

1. In Render choose New → Blueprint and select the private project repository.
2. Review the proposed web service and persistent disk. Check the current price and approve only within the agreed budget.
3. Enter the workspace password when prompted. Render supplies `PORT` and `RENDER_EXTERNAL_HOSTNAME` automatically.
4. Deploy. The build extracts the compressed review corpus and verifies its checksum. Startup uses the mounted disk for SQLite, imports the bundled corpus on a fresh disk and schedules analysis.
5. Open the generated HTTPS URL. Enter username `analyst` and the workspace password. The first dataset analysis can take several minutes; wait for Ready.

The free web-service tier does not support the persistent disk this application needs. Without a persistent disk, saved feedback and actions can disappear on redeployment. Sources: [persistent disks](https://render.com/docs/disks), [free-service limits](https://render.com/docs/free), [Blueprint specification](https://render.com/docs/blueprint-spec), [pricing](https://render.com/pricing).

## Validation before calling it deployed

- The image builds and `/healthz` becomes healthy.
- An unauthenticated request to `/` or `/api/datasets` receives HTTP 401; no review data are returned.
- A signed-in user can see 100,500 reviews, search issues, open evidence, import a small fictional CSV and download a report.
- A cross-site POST is rejected. Requests from the configured Render origin work.
- A fictional investigation decision survives restarting the service.
- Measure memory during first import and analysis. If the process is killed or stalls, inspect logs and adjust the approved instance size.

The generated `onrender.com` hostname is the configured browser origin. A custom domain requires updating and testing the allowed origin configuration first. The unauthenticated `/healthz` endpoint only exposes service health; all application routes require a password.

## Operation and limits

Use one service instance and one disk. SQLite and local process locks are designed for one shared workspace. Shared password access is not individual user accounts or role-based authorization. For a multi-organization service, separate authentication, tenant isolation and a database/worker architecture would be additional work.

Stop the service before making a manual SQLite file backup; copy the database and any WAL/SHM companion files together. Keep backups private. Test restore separately. Never put the live database or workspace password into the repository.

GitHub contains source code, models, a compressed corpus, provenance and documentation. Deployment uses the same fixed model artifacts; training does not run during build or startup. Updating docs does not improve model accuracy. Use the release ZIP for a complete local copy, including the extracted corpus.
