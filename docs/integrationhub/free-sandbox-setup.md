# IntegrationHub free sandbox setup

The local **InvoiceTruth Local Demo** connector works without an external account. The entries below are optional provider test environments. Create test credentials only; do not place live secrets in the browser, source files, or chat. Keep provider app credentials in the ignored root `.env` file, and enter payment test keys only in the authenticated IntegrationHub connection form.

| Provider | Free development option | Official setup |
| --- | --- | --- |
| Plaid | Plaid Sandbox provides mock data and sandbox credentials. | [Plaid Sandbox](https://plaid.com/docs/sandbox/) |
| QuickBooks Online | An Intuit developer profile receives a sandbox company with sample data. Use Development credentials. | [Manage QuickBooks sandboxes](https://developer.intuit.com/app/developer/qbo/docs/develop/sandboxes/manage-your-sandboxes.html) |
| Xero | Free developer account and demo company. | [Xero development accounts](https://developer.xero.com/documentation/development-accounts/) |
| Stripe | Sandbox/test API keys and isolated test objects. | [Stripe sandboxes](https://docs.stripe.com/sandboxes) |
| Razorpay | Test Mode keys simulate payment activity. | [Razorpay Test Mode](https://razorpay.com/docs/x/dashboard/test-mode/) |

## Local configuration

In the root `.env`, enable only the provider you plan to use. Plaid, QuickBooks, and Xero need their provider app client credentials in `.env`. Stripe and Razorpay only need their enable flags; enter each connection's test key in IntegrationHub, where the API validates and encrypts it. Restart the API and worker after changing provider enable flags:

```powershell
# Terminal 1: backend API (from backend/)
python -m uvicorn invoicetruth.api.app:app --reload --app-dir src --host 127.0.0.1 --port 8000

# Terminal 2: IntegrationHub sync worker (from backend/)
python -m invoicetruth.workers.integrationhub
```

Stripe accepts only secret keys beginning with `sk_test_`. For Razorpay, enter `rzp_test_key_id:secret` and keep `INVOICETRUTH_RAZORPAY_ENVIRONMENT=test`. Plaid and QuickBooks are restricted to their sandbox environments. Credentials are encrypted at rest; API responses never return stored keys.

## Connection steps

1. Create a connection using the provider definition in IntegrationHub.
2. For QuickBooks or Xero, press **Authorize**. Add `http://localhost:5173/integrations/oauth/callback` (or the matching HTTPS deployment URI) to the provider app's redirect URI allowlist. Xero's localhost callback does not accept `127.0.0.1`, so open InvoiceTruth at `http://localhost:5173` and sign in there before authorizing Xero. QuickBooks returns its company realm ID through the callback; Xero resolves the demo tenant during token exchange.
3. For Plaid, press **Connect with Plaid Link** and select a Sandbox institution. The backend exchanges Plaid's short-lived public token for a connection access token.
4. For Stripe or Razorpay, enter the test key on that connection and choose **Verify and save**. The API validates the key before storing it encrypted.
5. Configure a sync job and run the worker. It decrypts only the credentials for the connection being synchronized. Xero's old broad accounting scopes are translated to the granular scopes assigned to current developer apps.

The InvoiceTruth Local Demo continues to work without an external account or credentials. External connect and sync calls require the corresponding enabled adapter and provider credentials; this repository cannot create provider accounts or issue credentials on your behalf.


## Keeping this no-cost

Use only test or sandbox credentials. Do not activate production keys, paid subscriptions, or real-data trials for local development. Plaid's Sandbox stays on mock data; its separate real-data Trial plan has regional/account eligibility and usage limits, so this project does not enable it. QuickBooks sandbox companies are for non-commercial development; if one expires, create a new sandbox instead of entering billing information. Xero demo company data resets periodically, so expect to reconnect after reset. Stripe sandboxes and Razorpay Test Mode are isolated from live transactions.

Square also publishes a free isolated Sandbox, but InvoiceTruth does not currently ship a Square adapter, so it is not listed as a connectable provider here. See [Square Sandbox](https://developer.squareup.com/docs/devtools/sandbox/overview) if a Square adapter is added later.
