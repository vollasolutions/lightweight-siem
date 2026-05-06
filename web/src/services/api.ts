const API_BASE = '/api/v1';

export interface Log {
  id: number;
  timestamp: string;
  received_at: string;
  source: string;
  level: string;
  message: string;
  metadata: Record<string, unknown>;
}

export interface LogStats {
  total_logs: number;
  by_level: Record<string, number>;
  by_source: Record<string, number>;
  time_range: {
    earliest: string | null;
    latest: string | null;
  };
}

export interface LogFilters {
  source?: string;
  level?: string;
  start_time?: string;
  end_time?: string;
  q?: string;
  limit?: number;
  offset?: number;
}

class ApiService {
  private apiKey: string;

  constructor() {
    this.apiKey = localStorage.getItem('apiKey') || 'dev-api-key-change-me';
  }

  setApiKey(key: string) {
    this.apiKey = key;
    localStorage.setItem('apiKey', key);
  }

  getApiKey(): string {
    return this.apiKey;
  }

  private async request<T>(endpoint: string, options: RequestInit = {}): Promise<T> {
    const response = await fetch(`${API_BASE}${endpoint}`, {
      ...options,
      headers: {
        'Content-Type': 'application/json',
        'X-API-Key': this.apiKey,
        ...options.headers,
      },
    });

    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'Unknown error' }));
      throw new Error(error.detail || `HTTP ${response.status}`);
    }

    return response.json();
  }

  async getLogs(filters: LogFilters = {}): Promise<Log[]> {
    const params = new URLSearchParams();
    if (filters.source) params.set('source', filters.source);
    if (filters.level) params.set('level', filters.level);
    if (filters.start_time) params.set('start_time', filters.start_time);
    if (filters.end_time) params.set('end_time', filters.end_time);
    if (filters.limit) params.set('limit', filters.limit.toString());
    if (filters.offset) params.set('offset', filters.offset.toString());

    const query = params.toString();
    return this.request<Log[]>(`/logs${query ? `?${query}` : ''}`);
  }

  async searchLogs(q: string, filters: Omit<LogFilters, 'q'> = {}): Promise<Log[]> {
    const params = new URLSearchParams({ q });
    if (filters.source) params.set('source', filters.source);
    if (filters.level) params.set('level', filters.level);
    if (filters.start_time) params.set('start_time', filters.start_time);
    if (filters.end_time) params.set('end_time', filters.end_time);
    if (filters.limit) params.set('limit', filters.limit.toString());
    if (filters.offset) params.set('offset', filters.offset.toString());

    return this.request<Log[]>(`/logs/search?${params.toString()}`);
  }

  async getStats(): Promise<LogStats> {
    return this.request<LogStats>('/stats');
  }

  async createLog(log: Omit<Log, 'id' | 'received_at'>): Promise<Log> {
    return this.request<Log>('/logs', {
      method: 'POST',
      body: JSON.stringify(log),
    });
  }
}

export const api = new ApiService();
