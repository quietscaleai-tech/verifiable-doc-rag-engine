import { execFile } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import express from 'express';
import { createServer as createViteServer } from 'vite';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const PORT = Number(process.env.PORT ?? 3000);

function resolvePythonBin(): string {
  const venvPy = path.join(__dirname, '.venv', 'bin', 'python');
  return fs.existsSync(venvPy) ? venvPy : 'python3';
}

function runPythonBridge(subcommand: string, stdinJson?: unknown): Promise<unknown> {
  return new Promise((resolve, reject) => {
    const pythonBin = resolvePythonBin();
    const bridgePath = path.join(__dirname, 'src', 'cli_bridge.py');
    const child = execFile(
      pythonBin,
      [bridgePath, subcommand],
      {
        cwd: __dirname,
        maxBuffer: 8 * 1024 * 1024,
        timeout: 30000,
      },
      (error, stdout, stderr) => {
        if (error) {
          reject(new Error(stderr?.trim() || error.message));
          return;
        }
        try {
          resolve(JSON.parse(stdout));
        } catch (parseErr) {
          reject(new Error(`Failed to parse Python bridge output: ${(parseErr as Error).message}`));
        }
      },
    );

    if (stdinJson !== undefined && child.stdin) {
      child.stdin.write(JSON.stringify(stdinJson));
      child.stdin.end();
    }
  });
}

async function startServer(): Promise<void> {
  const app = express();
  app.use(express.json({ limit: '1mb' }));

  app.get('/api/samples', async (_req, res) => {
    try {
      const data = await runPythonBridge('list-samples');
      res.json(data);
    } catch (err) {
      res.status(500).json({ error: (err as Error).message });
    }
  });

  app.post('/api/validate', async (req, res) => {
    try {
      const { payload, confidence_threshold } = req.body ?? {};
      const data = await runPythonBridge('validate', { payload, confidence_threshold });
      res.json(data);
    } catch (err) {
      res.status(400).json({ error: (err as Error).message });
    }
  });

  app.post('/api/verify-rag', async (req, res) => {
    try {
      const { markdown, query, answer, doc_id, max_chars, top_k } = req.body ?? {};
      const data = await runPythonBridge('verify-rag', {
        markdown,
        query,
        answer,
        doc_id,
        max_chars,
        top_k,
      });
      res.json(data);
    } catch (err) {
      res.status(400).json({ error: (err as Error).message });
    }
  });

  app.post('/api/benchmark', async (_req, res) => {
    try {
      const data = await runPythonBridge('benchmark');
      res.json(data);
    } catch (err) {
      res.status(500).json({ error: (err as Error).message });
    }
  });

  app.post('/api/tests', async (_req, res) => {
    try {
      const data = await runPythonBridge('run-tests');
      res.json(data);
    } catch (err) {
      res.status(500).json({ error: (err as Error).message });
    }
  });

  if (process.env.NODE_ENV !== 'production') {
    const vite = await createViteServer({
      server: { middlewareMode: true },
      appType: 'spa',
    });
    app.use(vite.middlewares);
  } else {
    const distDir = path.join(__dirname, 'dist');
    app.use(express.static(distDir));
    app.get('*', (_req, res) => {
      res.sendFile(path.join(distDir, 'index.html'));
    });
  }

  app.listen(PORT, '0.0.0.0', () => {
    console.log(`verifiable-doc-rag-engine console listening on http://localhost:${PORT}`);
  });
}

startServer().catch((err) => {
  console.error('Failed to start server:', err);
  process.exit(1);
});
