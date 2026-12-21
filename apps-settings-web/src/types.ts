export interface StorageConcernConfig {
  strategy: string;
  local?: { path?: string };
  postgres?: { url_env?: string };
  qdrant?: { url_env?: string; collection?: string };
  neo4j?: { bolt_url_env?: string; user_env?: string; password_env?: string };
  s3?: { bucket_env?: string; endpoint_env?: string; prefix?: string };
}

export interface LocalDbSourceConfig {
  enabled?: boolean;
}

export interface LocalFilesSourceConfig {
  enabled?: boolean;
  watch_dir?: string;
}

export interface IngestSettings {
  embedding?: {
    provider?: string;
    model?: string;
    dim?: number;
    device?: string;
  };
  sources?: {
    local_db?: LocalDbSourceConfig;
    local_files?: LocalFilesSourceConfig;
  };
}

export interface SettingsResponse {
  values?: Record<string, unknown>;
  storage?: {
    root?: string;
    data?: StorageConcernConfig;
    vector?: StorageConcernConfig;
    graph?: StorageConcernConfig;
    documents?: StorageConcernConfig;
  };
  survey?: Record<string, unknown>;
  rag?: Record<string, unknown>;
  ingest?: IngestSettings;
  auth_mode?: string;
  [key: string]: unknown;
}
