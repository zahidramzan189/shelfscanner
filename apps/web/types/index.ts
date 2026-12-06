export type ReadingStatus = "want_to_read" | "reading" | "completed" | "abandoned";

export interface User {
  id: string;
  email: string;
  username: string;
  full_name: string;
  bio: string | null;
  avatar_url: string | null;
  timezone: string;
  roles: string[];
  permissions: string[];
  email_verified: boolean;
  onboarding_completed: boolean;
  created_at: string;
}

export interface BookCard {
  id: string;
  title: string;
  subtitle: string | null;
  authors: { id: string; name: string }[];
  genres: string[];
  publication_year: number | null;
  language: string;
  isbn_13: string | null;
  cover_url: string | null;
  thumbnail_url: string | null;
}

export interface BookDetail extends BookCard {
  description: string | null;
  page_count: number | null;
  published_date: string | null;
  publisher: string | null;
  isbn_10: string | null;
  average_rating: number | null;
  ratings_count: number | null;
  metadata_source: string;
  attribution: string | null;
  editions: { id: string; isbn_10: string | null; isbn_13: string | null; edition_name: string | null; format: string | null }[];
  community_rating: { average: number | null; count: number };
  my?: {
    status: ReadingStatus | null;
    current_page: number | null;
    progress_percent: number | null;
    notes: string | null;
    started_at: string | null;
    finished_at: string | null;
    rating: number | null;
    favorite: boolean;
  };
}

export interface Paged<T> {
  items: T[];
  total: number;
  page?: number;
  size?: number;
}

export interface LibraryEntry {
  id: string;
  book: BookCard;
  status: ReadingStatus;
  current_page: number | null;
  page_count: number | null;
  progress_percent: number | null;
  notes: string | null;
  started_at: string | null;
  finished_at: string | null;
  rating: number | null;
  favorite: boolean;
  source: string;
  added_at: string;
  updated_at: string;
}

export interface ScanCandidate {
  rank: number;
  confidence: number;
  visual_similarity: number | null;
  text_score: number | null;
  geometric_inliers: number | null;
  isbn_match: boolean;
  evidence: string[];
  book: BookCard;
}

export interface Scan {
  id: string;
  created_at: string;
  processing_status: "uploaded" | "processing" | "completed" | "failed";
  recognition_status: "confident" | "possible" | "uncertain" | null;
  confidence: number | null;
  confirmation_status: "pending" | "confirmed" | "corrected" | "rejected";
  error: string | null;
  image_url: string | null;
  thumbnail_url: string | null;
  image_available: boolean;
  best_book: BookCard | null;
  confirmed_book: BookCard | null;
  ocr_text: string | null;
  processing_ms: number | null;
  pipeline_version: string | null;
  details: {
    stages?: { stage: string; ms: number; [k: string]: unknown }[];
    ocr?: { engine: string; available: boolean; isbns: string[]; mean_confidence: number };
    image_model?: string;
    cover_detected?: boolean;
  } | null;
  candidates: ScanCandidate[];
}

export interface Recommendation {
  book: BookCard;
  score: number;
  reasons: string[];
  components?: Record<string, number>;
}

export interface Notification {
  id: string;
  type: string;
  title: string;
  body: string;
  link: string | null;
  read: boolean;
  created_at: string;
}

export interface UserStats {
  totals: Record<"scanned" | "library" | "want_to_read" | "reading" | "completed" | "abandoned" | "favorites", number>;
  scans_per_day: { date: string; value: number }[];
  pages_per_day: { date: string; value: number }[];
  favorite_genres: { genre: string; count: number }[];
  monthly_completed: { month: number; completed: number; goal: number | null }[];
  yearly_goal: { year: number; target: number | null; completed: number; percent: number | null };
}

export interface Preferences {
  favorite_genres: string[];
  favorite_authors: string[];
  reading_interests: string[];
  preferred_languages: string[];
  yearly_goal: number | null;
  onboarding_completed: boolean;
}
