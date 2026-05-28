// ── Entry point — Express server with security & observability ───────
import express from "express";
import helmet from "helmet";
import cors from "cors";
import rateLimit from "express-rate-limit";
import config from "./config.js";
import logger from "./logger.js";
import routes from "./routes.js";

const app = express();

// ── Security headers ─────────────────────────────────────────────────
app.use(helmet());
app.use(cors());

// ── Rate limiting ────────────────────────────────────────────────────
app.use(
  rateLimit({
    windowMs: config.rateLimitWindowMs,
    max: config.rateLimitMax,
    standardHeaders: true,
    legacyHeaders: false,
    message: { error: "Too many requests, please try again later." },
  })
);

// ── Body parsing ─────────────────────────────────────────────────────
app.use(express.json({ limit: "1mb" }));

// ── Request logging ──────────────────────────────────────────────────
app.use((req, _res, next) => {
  logger.info(`${req.method} ${req.url}`);
  next();
});

// ── Routes ───────────────────────────────────────────────────────────
app.use(routes);

// ── Global error handler ─────────────────────────────────────────────
app.use((err, _req, res, _next) => {
  logger.error(err);
  const status = err.status ?? 500;
  res.status(status).json({
    error: config.nodeEnv === "production" ? "Internal server error" : err.message,
  });
});

// ── Start ────────────────────────────────────────────────────────────
app.listen(config.port, () => {
  logger.info(`🚀  AI Platform listening on http://localhost:${config.port}`);
  logger.info(`    Environment : ${config.nodeEnv}`);
  logger.info(`    Default model: ${config.defaultModel}`);
});
