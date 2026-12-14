# Public cloud demo

The cloud demo runs the Next.js frontend and the existing FastAPI eligibility and weighted ranking engine. Reviewers can enter their own sample shipment details. The demo exposes the public catalogue, provider evidence, search, comparison, and sample tracking.

It uses a separate PostgreSQL database with pgvector and loads the versioned public catalogue on startup. Optional Google sign-in saves searches to a private dashboard. Guest search is available with or without the Google settings. Explanations use keyword-based document retrieval and validate generated claims against the evidence package. When the model is unavailable, the app displays an evidence summary. The administrator workspace operates on the separate cloud database. Guest contact submissions, driver check-in, and live Neo4j corroboration are outside this profile.

## Deploy on the free plans

1. In Neon, create a new project on the **Free** plan for the demo. Use a direct PostgreSQL connection string with TLS and a database role that can create tables and enable pgvector.
2. Connect the CargoMatch GitHub repository to Render. Create a Blueprint from `deploy/render-demo.yaml` using the branch that contains these files. Review the plan and confirm the web service is **Free**.
3. Enter the new Neon connection string as `CLOUD_DEMO_DATABASE_URL` in Render’s secret settings. Render supplies the public origin through `RENDER_EXTERNAL_URL`.
4. To enable generated explanations, set `GEMINI_API_KEY` and `GEMINI_MODEL` in the Render service environment using a Gemini project on the free tier.
5. To enable Google sign-in, create a dedicated **Web application** OAuth client. Set the authorized redirect URI to the public origin followed by `/api/v1/auth/google/callback`. Store its `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` in the Render service environment. For a Google project in Testing, add the sign-in test accounts under Audience.
6. For admin sign-in, generate an independent token with `python -c "import secrets; print(secrets.token_urlsafe(32))"` and save it as `ADMIN_TOKEN` in the Render service environment. Store it privately. Rotating the token revokes existing admin sessions.
7. Verify the Render URL by opening the provider directory, entering a custom sample shipment, and viewing the ranked or unconfirmed results. Open an evidence explanation from the results and check its citations. Test guest search and, if configured, dashboard history and admin sign-in. Open the tracking demo to see the sample route.

Render’s free web service can take about a minute to wake after idle time. Neon also suspends idle compute and enforces its free plan quotas. [Render free services](https://render.com/docs/free) · [Neon plans](https://neon.com/docs/introduction/plans)
