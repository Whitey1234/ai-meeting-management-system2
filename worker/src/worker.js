
import "dotenv/config";
import { Worker } from "bullmq";
import IORedis from "ioredis";

const connection = new IORedis(
  process.env.REDIS_URL,
  {
    maxRetriesPerRequest: null,
  }
);

const documentWorker = new Worker(
  "document-processing",
  async (job) => {
    console.log("Processing job:", job.id);
    console.log("Document data:", job.data);

    // Next step: Python FastAPI integration
    return {
      status: "completed",
      message: "Worker is running",
    };
  },
  { connection }
);

documentWorker.on("completed", (job) => {
  console.log(`Job ${job.id} completed`);
});

documentWorker.on("failed", (job, error) => {
  console.error(`Job ${job?.id} failed:`, error.message);
});

console.log("Document Worker is ready.");
