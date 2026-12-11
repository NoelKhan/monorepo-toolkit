16 endpoints in 5 projects (express 3, fastapi 3, flask 3, graphql 3, openapi 2, readme 2)

| project | kind | method | path | where |
|---|---|---|---|---|
| apps/legacy-admin | readme | GET | /admin/users | apps/legacy-admin/README.md:4 |
| apps/legacy-admin | readme | POST | /admin/users/{id}/disable | apps/legacy-admin/README.md:6 |
| apps/web | openapi | POST | /api/checkout | apps/web/openapi.yaml |
| apps/web | openapi | GET | /api/session | apps/web/openapi.yaml |
| apps/web | express | GET | / | apps/web/server.js:6 |
| apps/web | express | GET | /api/session | apps/web/server.js:7 |
| apps/web | express | POST | /api/checkout | apps/web/server.js:8 |
| services/billing-api | fastapi | GET | /health | services/billing-api/billing_api/main.py:11 |
| services/billing-api | fastapi | GET | /invoices/{invoice_id} | services/billing-api/billing_api/main.py:17 |
| services/billing-api | fastapi | POST | /invoices | services/billing-api/billing_api/main.py:23 |
| services/graphql-gateway | graphql | QUERY | invoice | services/graphql-gateway/schema.graphql |
| services/graphql-gateway | graphql | QUERY | invoices | services/graphql-gateway/schema.graphql |
| services/graphql-gateway | graphql | MUTATION | payInvoice | services/graphql-gateway/schema.graphql |
| services/notify-worker | flask | GET | /jobs | services/notify-worker/notify_worker/app.py:8 |
| services/notify-worker | flask | POST | /jobs | services/notify-worker/notify_worker/app.py:8 |
| services/notify-worker | flask | DELETE | /jobs/<int:job_id> | services/notify-worker/notify_worker/app.py:14 |
