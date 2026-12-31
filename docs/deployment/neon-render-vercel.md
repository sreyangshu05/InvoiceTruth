# Neon + Render + Vercel (free demo setup)

This setup keeps the frontend on Vercel, runs the API on a Render Free Web
Service, and uses Neon for PostgreSQL and private document objects. It is for a
small demo with synthetic data. Neon Free currently has hard limits: 1 GB of
Postgres per project, 5 GB of Object Storage, and 5 GB/month of public network
transfer shared by database and object requests. At the storage limit, writes
that grow the database fail; at the transfer limit, Neon suspends project
compute until the allowance resets.

## 1. Create the Neon project

1. Create a Neon Free project in **AWS Asia Pacific (Singapore)**. Neon Object
   Storage is currently available there; use the same project for the database
   and file bucket.
2. Create a private Object Storage bucket, for example `invoicetruth-files`.
3. Create a storage credential with both `storage:read` and `storage:write`
   scopes. Keep the credential values private.
4. Copy the PostgreSQL connection string and S3-compatible storage endpoint,
   bucket, region, access key, and secret key into Render environment variables
   using the mapping below. Never commit these values.

## 2. Configure Render

Create a **Web Service** from this GitHub repository, use the API Dockerfile at
`infrastructure/docker/api.Dockerfile`, and choose the Free instance for a
demo. The free service sleeps after inactivity, can restart, and has 512 MB of
memory. Render has no free Background Worker service; this setup does not make
the queued document worker reliable or continuously available.

Set these variables in the Render dashboard:

| Render variable | Value |
|---|---|
| `INVOICETRUTH_ENVIRONMENT` | `production` only after all production requirements below are configured |
| `INVOICETRUTH_DATABASE_URL` | Neon URL, changed from `postgresql://` to `postgresql+psycopg://`; preserve its `sslmode=require` query parameters |
| `INVOICETRUTH_OBJECT_STORAGE_BACKEND` | `s3` |
| `INVOICETRUTH_OBJECT_STORAGE_ENDPOINT` | Neon branch's S3 endpoint URL |
| `INVOICETRUTH_OBJECT_STORAGE_BUCKET` | Exact private Neon bucket name |
| `INVOICETRUTH_OBJECT_STORAGE_REGION` | `aws-ap-southeast-1` for Singapore |
| `INVOICETRUTH_OBJECT_STORAGE_ACCESS_KEY` | Neon storage credential access key ID |
| `INVOICETRUTH_OBJECT_STORAGE_SECRET_KEY` | Neon storage credential secret key |
| `INVOICETRUTH_OBJECT_STORAGE_USE_SSL` | `true` |
| `INVOICETRUTH_API_PUBLIC_BASE_URL` | Render API HTTPS URL |
| `INVOICETRUTH_WEB_ORIGIN` | Vercel site HTTPS origin, with no path |
| `INVOICETRUTH_SESSION_SECRET` | Unique random value, at least 32 characters |

The S3 adapter is configured for path-style requests, which Neon requires. The
API image now binds to Render's `PORT` value and defaults to 8000 locally.

Run database migrations against Neon before the API uses the schema. Do this
from a trusted local checkout with the Neon URL in the ignored local `.env` or
the current shell environment; do not put it in a migration command committed
to the repo. Do not run the sample data seed against a real user database.

## 3. Configure Vercel

Import the same repository as a static site with:

- Root directory: `apps/web`
- Build command: `npm run build`
- Output directory: `dist`
- Environment variable: `VITE_API_BASE_URL=<Render API HTTPS URL>`

The Vercel origin must exactly match `INVOICETRUTH_WEB_ORIGIN` on Render.

## 4. Auth, email, and worker requirements

This repository's production configuration also requires tenant OIDC, a
separate platform-admin OIDC client, and SMTP/security-alert settings. Render
Free blocks outbound SMTP on ports 25, 465, and 587. Do not mark this setup
production-ready until those requirements have a working solution. Render
Free also has no background-worker service; keep this deployment to a demo
unless a reliable worker design is added.

Keep the IntegrationHub provider flags off and use synthetic documents only.
Neon Free is quota-limited and this deployment has no production backup or
availability guarantee.
