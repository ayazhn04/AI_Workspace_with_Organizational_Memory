export type MeetingStatus =
  | 'uploaded'
  | 'transcribing'
  | 'summarizing'
  | 'done'
  | 'failed';

export interface Meeting {
  id: string;
  team_id: string | null;
  created_by: string | null;
  file_url: string;
  transcript_text: string | null;
  ai_output: string | null;
  status: MeetingStatus;
  error_message: string | null;
  created_at: string;
}

export interface MeetingCreateInput {
  id: string;
  team_id?: string | null;
  created_by?: string | null;
  file_url: string;
  status: MeetingStatus;
}
