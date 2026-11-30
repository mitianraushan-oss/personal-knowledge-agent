export type Citation = {
  id?: string;
  title: string;
  document_id?: string;
  source?: string;
  snippet?: string;
  excerpt?: string;
  url?: string;
  uri?: string;
  score?: number;
};

export type ChatMessage = {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations?: Citation[];
  createdAt?: string;
};

export type DocumentItem = {
  id: string;
  name?: string;
  filename?: string;
  title?: string;
  status?: string;
  source?: string;
  mime_type?: string;
  size?: number;
  chunks?: number;
  created_at?: string;
  updated_at?: string;
};

export type SearchResult = Citation & { document_id?: string; type?: string; text?: string };

export type GraphNode = {
  id: string;
  label: string;
  type?: string;
  kind?: string;
  weight?: number;
};

export type GraphEdge = { id?: string; source: string; target: string; label?: string; kind?: string; weight?: number };
export type GraphData = { nodes: GraphNode[]; edges: GraphEdge[] };
export type TimelineEvent = {
  id: string;
  title: string;
  description?: string;
  preview?: string;
  timestamp?: string;
  date?: string;
  type?: string;
  kind?: string;
  document_id?: string;
};

export type DataSource = {
  id: string;
  name: string;
  type?: string;
  kind?: string;
  status?: string;
  enabled?: boolean;
  last_sync?: string;
  last_synced_at?: string;
  uri?: string;
  config?: Record<string, unknown>;
};

export type Analytics = {
  documents: number;
  chunks: number;
  questions: number;
  sources: number;
  citations: number;
  avg_response_time?: number;
  entities?: number;
  relations?: number;
  successful_ingests?: number;
  activity?: Array<{ date: string; queries?: number; value?: number }>;
  top_documents?: Array<{ name: string; queries: number }>;
  [key: string]: unknown;
};
