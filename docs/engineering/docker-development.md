# Local and self-hosted runtime

InvoiceTruth's default setup runs on a computer the project owner controls. It
does not provision Render, Vercel, AWS, a hosted database, or paid storage.

## Open-source runtime pieces

| Piece | Default |
|---|---|
| Web app | Node.js and Vite development server |
| API and worker | Python processes started on the local machine |
| Database | PostgreSQL, native install or the root `compose.yaml` service |
| Document storage | Local filesystem under `.local-data/objects` |
| Queue | PostgreSQL-backed jobs |
| OCR | Embedded PDF text and rule-based extraction; Tesseract can be installed locally for scanned pages |
| Email | Disabled; development verification links are shown in the account page |
| External connectors | Disabled until explicitly configured; sandbox use is for development only |

All default service addresses bind to loopback. Keep `.env` private and use a
unique session secret even on a shared local network.

## Start PostgreSQL with Compose

The root `compose.yaml` starts only PostgreSQL and persists its data in a local
named volume:

```powershell
docker compose up -d postgres
```

Docker Engine is open source. Docker Desktop has separate licensing terms, so
install native PostgreSQL instead if those terms do not fit your use.

Then follow [Getting Started](./getting-started.md) to install the application
dependencies, apply migrations, seed local data, and run the API, worker, and
web app. To stop PostgreSQL, run `docker compose down`; its named volume stays
on the local machine. `docker compose down -v` deletes that database volume.

## No hosted deployment manifest

The Render, Vercel, and production Compose deployment manifests were removed so
this repository does not default to paid or ephemeral hosted resources. A
public always-on deployment with durable storage and a database cannot be
promised at zero cost. Keep the API and database on hardware you control unless
you later choose a provider and verify its current limits and billing rules.
