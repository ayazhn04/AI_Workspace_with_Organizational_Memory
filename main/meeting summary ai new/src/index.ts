import { existsSync, mkdirSync } from 'fs';
import path from 'path';
import express, { Request, Response, NextFunction } from 'express';
import multer from 'multer';
import { config } from './config/index.js';
import { getDb } from './db/database.js';
import meetingsRouter from './routes/meetings.js';

function ensureDirs(): void {
  const dirs = [path.resolve(config.uploadsDir), path.resolve(path.dirname(config.dbPath))];
  for (const dir of dirs) {
    if (!existsSync(dir)) {
      mkdirSync(dir, { recursive: true });
    }
  }
}

ensureDirs();
getDb();

const app = express();
app.use(express.json());
app.get("/", (_req, res) => res.send("Meeting Summary API is running"));
app.get("/health", (_req, res) => res.json({ ok: true }));
app.use('/api/meetings', meetingsRouter);

app.use((err: unknown, _req: Request, res: Response, _next: NextFunction) => {
  if (err instanceof multer.MulterError) {
    res.status(400).json({ error: err.message });
  } else if (err instanceof Error) {
    res.status(500).json({ error: err.message });
  } else {
    res.status(500).json({ error: 'Internal server error' });
  }
});

app.listen(config.port, () => {
  console.log(`Server running at http://localhost:${config.port}`);
});
