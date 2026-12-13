# Public cloud demo

The cloud demo runs the Next.js frontend and the existing FastAPI eligibility and weighted ranking engine. Reviewers can enter their own sample shipment details. The demo exposes the public catalogue, provider evidence, search, comparison, and sample tracking.

It uses a separate PostgreSQL database with pgvector and loads the versioned public catalogue on startup. Explanations use the existing system summary and keyword-based document retrieval. Google sign-in, contact requests, admin and driver functions, and live Neo4j corroboration are outside this profile.

## Deploy on the free plans

1. In Neon, create a new project on the **Free** plan for the demo. Use a direct PostgreSQL connection string with TLS and a database role that can create tables and enable pgvector.
2. Connect the CargoMatch GitHub repository to Render. Create a Blueprint from `deploy/render-demo.yaml` using the branch that contains these files. Review the plan and confirm the web service is **Free**.
3. Enter the new Neon connection string as `CLOUD_DEMO_DATABASE_URL` in Render’s secret settings. Render supplies the public origin through `RENDER_EXTERNAL_URL`.
4. Verify the Render URL by opening the provider directory, entering a custom sample shipment, and viewing the ranked or unconfirmed results. Open the tracking demo to see the sample route.

Render’s free web service can take about a minute to wake after idle time. Neon also suspends idle compute and enforces its free plan quotas. [Render free services](https://render.com/docs/free) · [Neon plans](https://neon.com/docs/introduction/plans)
