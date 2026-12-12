import "dotenv/config";
import { Worker } from "bullmq";
import { Queue } from "bullmq";
import IORedis from "ioredis";
import axios from "axios";
import { createServer } from "node:http";

const redisUrl = process.env.REDIS_URL;
if (!redisUrl) {
  console.error("REDIS_URL is not set. Configure managed Redis to run the BullMQ worker; FastAPI local background processing remains available.");
  process.exit(1);
}

const connection = new IORedis(redisUrl, { maxRetriesPerRequest: null, enableReadyCheck: true });
const queue = new Queue("document-processing", { connection });
const apiUrl = (process.env.FASTAPI_INTERNAL_URL || "http://127.0.0.1:8000").replace(/\/$/, "");
const worker = new Worker("document-processing", async (job) => {
  if (!job.data?.document_id) throw new Error("Job is missing document_id");
  await job.updateProgress(10);
  const response = await axios.post(
    `${apiUrl}/internal/documents/${encodeURIComponent(job.data.document_id)}/process`,
    {},
    { headers: { "X-Worker-Token": process.env.WORKER_TOKEN || "" }, timeout: 1000 * 60 * 10 }
  );
  await job.updateProgress(100);
  return response.data;
}, { connection, concurrency: Number(process.env.WORKER_CONCURRENCY || 2) });

worker.on("completed", (job) => console.log(`Job ${job.id} completed`));
worker.on("failed", (job, error) => console.error(`Job ${job?.id} failed: ${error.message}`));
worker.on("error", (error) => console.error("BullMQ worker error:", error.message));
console.log("Document Worker is ready.");

const server = createServer(async (request, response) => {
  if (request.method !== "POST" || request.url !== "/enqueue") {
    response.writeHead(404).end();
    return;
  }
  if (!process.env.WORKER_TOKEN || request.headers["x-worker-token"] !== process.env.WORKER_TOKEN) {
    response.writeHead(401, { "content-type": "application/json" }).end(JSON.stringify({ error: "unauthorized" }));
    return;
  }
  try {
    let body = "";
    for await (const chunk of request) body += chunk;
    const { document_id: documentId } = JSON.parse(body);
    if (typeof documentId !== "string" || !documentId) throw new Error("document_id is required");
    const job = await queue.add("process-document", { document_id: documentId }, {
      jobId: documentId, attempts: 3, backoff: { type: "exponential", delay: 2000 },
      removeOnComplete: 1000, removeOnFail: 2000,
    });
    response.writeHead(202, { "content-type": "application/json" }).end(JSON.stringify({ queued: true, job_id: job.id }));
  } catch (error) {
    response.writeHead(400, { "content-type": "application/json" }).end(JSON.stringify({ error: error.message }));
  }
});
server.listen(Number(process.env.WORKER_QUEUE_PORT || 8001), "127.0.0.1", () => console.log("Queue producer listening on localhost"));

async function shutdown() {
  server.close();
  await worker.close();
  await queue.close();
  await connection.quit();
  process.exit(0);
}
process.on("SIGINT", shutdown);
process.on("SIGTERM", shutdown);
