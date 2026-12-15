// Encyclopia's Railway services, as code (Railway Infrastructure as Code).
// It owns only the services built from this repo: the database, the domains and every variable
// stay in the Railway dashboard. Taking a service out of this file deletes it on the next apply.
//
// Nothing applies on a push. After changing this file:
//   railway link --project 1e9dd5da-db31-413a-a5d6-6924ce1d04f7 --environment staging
//   railway config plan     # what would change
//   railway config apply
// Production: make promote plans it before moving main and applies it after (learnfromdata
// shared/deploy README, "Railway services").
import { defineRailway, github, project, service } from "railway/iac";

export const partial = "encyclopia";

export default defineRailway((ctx) => {
  const staging = ctx.isEnvironment("staging");
  // Staging deploys development, production deploys main (make promote).
  const encyclopia = github("dezwier/encyclopia", {
    branch: staging ? "development" : "main",
    checkSuites: false,
    rootDirectory: "/backend",
  });
  const region = "europe-west4-drams3a";
  const dockerfile = { buildEnvironment: "V3", builder: "DOCKERFILE", dockerfilePath: "Dockerfile" } as const;

  // It sleeps when idle.
  const api = service("api", {
    source: encyclopia,
    build: dockerfile,
    start: 'sh -c "uvicorn app.main:app --host 0.0.0.0 --port $PORT"',
    healthcheck: "/health",
    preDeploy: "alembic upgrade head",
    replicas: { [region]: 1 },
    deploy: { limitOverride: { containers: { cpu: 24, memoryBytes: 2000000000 } }, sleepApplication: true },
  });
  const worker = service("worker", {
    source: encyclopia,
    build: dockerfile,
    start: "python -m app.workers",
    replicas: { [region]: 1 },
    deploy: { limitOverride: { containers: { cpu: 24, memoryBytes: 1000000000 } } },
  });
  const cron = service("cron", {
    source: encyclopia,
    build: dockerfile,
    start: "python -m app.cron",
    replicas: { [region]: 1 },
    deploy: { cronSchedule: "*/15 * * * *", restartPolicyType: "NEVER" },
  });

  // The project id pins the file to this project (deploy promote reads it too).
  return project("encyclopia", {
    id: "1e9dd5da-db31-413a-a5d6-6924ce1d04f7",
    variables: { managed: false },
    resources: [api, worker, cron],
  });
});
