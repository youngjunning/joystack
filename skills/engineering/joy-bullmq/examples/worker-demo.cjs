// Run against a disposable Redis instance on loopback.
// The maps below observe test progress. They do not provide production idempotency.
const assert = require('node:assert/strict');
const { randomUUID } = require('node:crypto');
const { setTimeout: delay } = require('node:timers/promises');
const { Queue, QueueEvents, Worker, UnrecoverableError } = require('bullmq');

async function main() {
  const port = Number(process.argv[2]);
  assert.ok(Number.isInteger(port) && port > 0 && port <= 65535, 'Supply a disposable Redis port');
  const name = 'bullmq-dev-demo-' + randomUUID();
  const target = {
    host: '127.0.0.1',
    port,
    connectTimeout: 2000,
    // The disposable fixture must fail promptly. Production workers normally keep reconnecting.
    retryStrategy: times => times <= 2 ? 100 : null,
  };
  const queue = new Queue(name, {
    connection: { ...target, maxRetriesPerRequest: 1, enableOfflineQueue: false, commandTimeout: 3000 },
    defaultJobOptions: {
      attempts: 2,
      backoff: { type: 'exponential', delay: 50 },
      removeOnComplete: { count: 20 },
      removeOnFail: { count: 20 },
    },
  });
  const workerConnection = { ...target, maxRetriesPerRequest: null };
  const events = new QueueEvents(name, { connection: workerConnection });
  const workers = [];
  const errors = [];
  const attempts = new Map();
  let active = 0;
  let maxActive = 0;
  queue.on('error', error => errors.push(error.name));
  events.on('error', error => errors.push(error.name));

  async function processTask(job) {
    if (job.name !== 'check-task' || !['task-a', 'task-b'].includes(job.data.taskId)) {
      throw new UnrecoverableError('Invalid demo task reference');
    }
    const id = job.data.taskId;
    attempts.set(id, (attempts.get(id) ?? 0) + 1);
    active++;
    maxActive = Math.max(maxActive, active);
    try {
      await delay(60);
      if (id === 'task-b' && attempts.get(id) === 1) throw new Error('Transient fixture failure');
      return { taskId: id };
    } finally {
      active--;
    }
  }

  try {
    await queue.waitUntilReady();
    await events.waitUntilReady();
    await queue.setGlobalConcurrency(1);
    const jobA = await queue.add('check-task', { taskId: 'task-a' }, { jobId: 'task-a' });
    await queue.add('check-task', { taskId: 'task-a' }, { jobId: 'task-a' });
    const jobB = await queue.add('check-task', { taskId: 'task-b' }, { jobId: 'task-b' });
    const invalidJob = await queue.add('check-task', { taskId: 'invalid' }, { jobId: 'invalid' });
    assert.equal(await queue.getWaitingCount(), 3);

    for (let index = 0; index < 2; index++) {
      const worker = new Worker(name, processTask, { connection: workerConnection, concurrency: 2 });
      worker.on('error', error => errors.push(error.name));
      workers.push(worker);
    }
    const [resultA, resultB] = await Promise.all([
      jobA.waitUntilFinished(events, 8000),
      jobB.waitUntilFinished(events, 8000),
      assert.rejects(invalidJob.waitUntilFinished(events, 8000), /Invalid demo task reference/),
    ]);
    assert.deepEqual([resultA, resultB], [{ taskId: 'task-a' }, { taskId: 'task-b' }]);
    assert.equal((await queue.getJob('invalid')).attemptsMade, 1);
    assert.deepEqual(Object.fromEntries(attempts), { 'task-a': 1, 'task-b': 2 });
    assert.equal(maxActive, 1);
    assert.deepEqual(errors, []);
    console.log('PASS two workers · concurrency cap 1 · fixed jobId dedup · transient and permanent failures');
  } finally {
    try {
      await Promise.all(workers.map(worker => worker.close()));
    } finally {
      await Promise.all([events.close(), queue.close()]);
    }
  }
}

main().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
