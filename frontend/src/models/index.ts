export type SourceType = 'youtube' | 'pdf' | 'text';
export type ExamMode = 'quick_revision' | 'exam_detailed';
export type ReviewRating = 'Again' | 'Hard' | 'Good' | 'Easy';

export interface QuotaInfo {
  used: number;
  limit: number;
  remaining: number;
  reset_at_utc: string;
  percentage_remaining: number;
}

export interface ApiMeta {
  request_id: string;
  cached: boolean;
  quota?: QuotaInfo | null;
}

export interface ApiResponse<T> {
  success: true;
  data: T;
  meta: ApiMeta;
}

export interface ApiErrorDetail {
  code: string;
  message: string;
  details: Record<string, unknown>;
  request_id: string;
}

export interface CachedUserProfile {
  user_key: string;
  display_label: string;
  is_guest: boolean;
  username: string | null;
  source_count: number;
  flashcard_due_count: number;
  from_cache: boolean;
}

export interface AuthTokenResponse {
  access_token: string;
  token_type: string;
  migrated_sources: number;
  profile: CachedUserProfile;
}

export interface SourceSummary {
  id: string;
  source_type: SourceType;
  title: string;
  subject: string;
  source_ref: string | null;
  duration_or_pages: string | null;
  was_truncated: boolean;
  chunk_count: number;
  created_at: string;
}

export interface SourceDetail extends SourceSummary {
  content_hash: string;
  deduplicated: boolean;
}

export interface SemanticSearchHit {
  source_id: string;
  source_title: string;
  source_type: SourceType;
  subject: string;
  citation_label: string;
  snippet: string;
  score: number;
  search_mode: 'hybrid' | 'lexical';
}

export interface NoteSection {
  topic_heading: string;
  time_ref: string;
  key_points: string[];
  highlighted_phrases: string[];
  definition_or_formula: string | null;
  exam_tip: string;
}

export interface StudyNotesPayload {
  subject: string;
  lecture_title: string;
  exam_mode: ExamMode;
  sections: NoteSection[];
}

export interface StudyNoteResponse {
  id: string;
  source_id: string;
  exam_mode: ExamMode;
  notes: StudyNotesPayload;
  created_at: string;
}

export interface ChatMessage {
  id: string;
  source_id: string;
  role: 'user' | 'assistant';
  content: string;
  citations: string[];
  is_grounded: boolean;
  guardrail_triggered: boolean;
  general_ai_mode: boolean;
  created_at: string;
}

export interface Flashcard {
  id: string;
  source_id: string;
  question: string;
  answer: string;
  citation_label: string | null;
  easiness_factor: number;
  interval_days: number;
  repetitions: number;
  next_review_at: string;
}

export interface WorkspaceBackupBundle {
  version: string;
  exported_at_utc: string;
  sources: Record<string, unknown>[];
  notes: Record<string, unknown>[];
  flashcards: Record<string, unknown>[];
}
