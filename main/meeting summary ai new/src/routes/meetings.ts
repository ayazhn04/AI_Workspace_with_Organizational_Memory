import { Router, Request, Response } from 'express';
import multer from 'multer';
import { randomUUID } from 'crypto';
import path from 'path';
import { createMeeting, getMeetingById } from '../db/meetings.js';
import { processMeeting } from '../services/processor.js';
import { config } from '../config/index.js';

const router = Router();

const ALLOWED_MIMES = [
  'video/mp4',
  'audio/mp4',
  'audio/mpeg',
  'audio/mp3',
  'audio/wav',
  'audio/webm',
  'video/webm',
];
const ALLOWED_EXT = ['.mp4', '.m4a', '.mp3', '.wav', '.webm'];

const storage = multer.diskStorage({
  destination: config.uploadsDir,
  filename(_req, file, cb) {
    const ext = path.extname(file.originalname) || '.mp4';
    cb(null, `${randomUUID()}${ext}`);
  },
});

const upload = multer({
  storage,
  limits: { fileSize: 500 * 1024 * 1024 },
  fileFilter(_req, file, cb) {
    const ext = path.extname(file.originalname).toLowerCase();
    const ok = ALLOWED_EXT.includes(ext) || ALLOWED_MIMES.includes(file.mimetype);
    if (ok) cb(null, true);
    else cb(new Error('Invalid file type. Allowed: mp4, m4a, mp3, wav, webm'));
  },
});

router.post('/upload', upload.single('file'), (req: Request, res: Response) => {
  if (!req.file) {
    res.status(400).json({ error: 'No file uploaded' });
    return;
  }

  const meetingId = randomUUID();
  const fileUrl = path.join(config.uploadsDir, req.file.filename);

  createMeeting({
    id: meetingId,
    team_id: req.body.team_id ?? null,
    created_by: req.body.created_by ?? null,
    file_url: fileUrl,
    status: 'uploaded',
  });

  processMeeting(meetingId, req.file.path).catch((err) => {
    console.error('Background processing error:', err);
  });

  res.status(201).json({ meeting_id: meetingId, status: 'processing' });
});

router.get('/:meeting_id', (req: Request, res: Response) => {
  const meeting = getMeetingById(req.params.meeting_id);
  if (!meeting) {
    res.status(404).json({ error: 'Meeting not found' });
    return;
  }

  const payload: Record<string, unknown> = {
    meeting_id: meeting.id,
    status: meeting.status,
  };

  if (meeting.status === 'done') {
    payload.transcript_text = meeting.transcript_text;
    try {
      payload.ai_output = meeting.ai_output ? JSON.parse(meeting.ai_output) : null;
    } catch {
      payload.ai_output = meeting.ai_output;
    }
  }

  if (meeting.status === 'failed' && meeting.error_message) {
    payload.error_message = meeting.error_message;
  }

  res.json(payload);
});

export default router;
