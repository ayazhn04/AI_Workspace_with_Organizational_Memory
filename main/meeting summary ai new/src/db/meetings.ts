import { getDb } from './database.js';
import type { Meeting, MeetingCreateInput, MeetingStatus } from '../types/index.js';

export function createMeeting(input: MeetingCreateInput): void {
  const db = getDb();
  const stmt = db.prepare(`
    INSERT INTO meetings (id, team_id, created_by, file_url, status)
    VALUES (@id, @team_id, @created_by, @file_url, @status)
  `);
  stmt.run({
    id: input.id,
    team_id: input.team_id ?? null,
    created_by: input.created_by ?? null,
    file_url: input.file_url,
    status: input.status,
  });
}

export function getMeetingById(id: string): Meeting | undefined {
  const db = getDb();
  const row = db.prepare('SELECT * FROM meetings WHERE id = ?').get(id) as Meeting | undefined;
  return row;
}

export function updateMeetingStatus(
  id: string,
  status: MeetingStatus,
  errorMessage?: string | null
): void {
  const db = getDb();
  const stmt = db.prepare(`
    UPDATE meetings SET status = ?, error_message = ? WHERE id = ?
  `);
  stmt.run(status, errorMessage ?? null, id);
}

export function updateMeetingTranscript(id: string, transcript_text: string): void {
  const db = getDb();
  const stmt = db.prepare(`
    UPDATE meetings SET transcript_text = ? WHERE id = ?
  `);
  stmt.run(transcript_text, id);
}

export function updateMeetingAiOutput(id: string, ai_output: string): void {
  const db = getDb();
  const stmt = db.prepare(`
    UPDATE meetings SET ai_output = ?, status = 'done' WHERE id = ?
  `);
  stmt.run(ai_output, id);
}
