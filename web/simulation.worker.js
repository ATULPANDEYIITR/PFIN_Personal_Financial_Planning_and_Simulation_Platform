import { runWorkerTask } from "./worker-runtime.js";

self.addEventListener("message", (event) => {
  const message = event.data;
  const id = message && Number.isSafeInteger(message.id) ? message.id : null;

  try {
    if (id === null) throw new Error("A valid calculation request ID is required.");
    const result = runWorkerTask(message.task);
    self.postMessage({ id, ok: true, result });
  } catch (error) {
    self.postMessage({
      id,
      ok: false,
      error: error instanceof Error ? error.message : "The calculation could not be completed.",
    });
  }
});
