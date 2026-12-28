# Tournament landing page

Landing page with an email waitlist stored in Postgres (table `waitlist`).

    docker compose up -d
    npm install
    DATABASE_URL=postgres://postgres:postgres@127.0.0.1:5432/postgres npm start

To deploy: a Railway service with root directory `landing`, `DATABASE_URL` referencing a Postgres service, healthcheck `/health`.

Read signups with `SELECT email, created_at FROM waitlist ORDER BY created_at;`

Prices in the pricing table are placeholders.
