import { useState, useEffect, useCallback } from 'react';
import { Shield, Settings } from 'lucide-react';
import { api, type Log, type LogStats } from './services/api';
import { LogTable } from './components/LogTable';
import { Filters } from './components/Filters';
import { Stats } from './components/Stats';
import { subMinutes, subHours, subDays } from 'date-fns';

function App() {
  const [logs, setLogs] = useState<Log[]>([]);
  const [stats, setStats] = useState<LogStats | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Filters
  const [search, setSearch] = useState('');
  const [level, setLevel] = useState('');
  const [source, setSource] = useState('');
  const [timeRange, setTimeRange] = useState('');

  // API Key modal
  const [showSettings, setShowSettings] = useState(false);
  const [apiKey, setApiKey] = useState(api.getApiKey());

  const getTimeFilter = useCallback(() => {
    if (!timeRange) return undefined;
    const now = new Date();
    switch (timeRange) {
      case '15m':
        return subMinutes(now, 15).toISOString();
      case '1h':
        return subHours(now, 1).toISOString();
      case '24h':
        return subHours(now, 24).toISOString();
      case '7d':
        return subDays(now, 7).toISOString();
      default:
        return undefined;
    }
  }, [timeRange]);

  const fetchLogs = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const filters = {
        level: level || undefined,
        source: source || undefined,
        start_time: getTimeFilter(),
        limit: 100,
      };

      let data: Log[];
      if (search) {
        data = await api.searchLogs(search, filters);
      } else {
        data = await api.getLogs(filters);
      }
      setLogs(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch logs');
    } finally {
      setIsLoading(false);
    }
  }, [search, level, source, getTimeFilter]);

  const fetchStats = useCallback(async () => {
    try {
      const data = await api.getStats();
      setStats(data);
    } catch (err) {
      console.error('Failed to fetch stats:', err);
    }
  }, []);

  useEffect(() => {
    fetchLogs();
    fetchStats();
  }, [fetchLogs, fetchStats]);

  const handleSaveApiKey = () => {
    api.setApiKey(apiKey);
    setShowSettings(false);
    fetchLogs();
    fetchStats();
  };

  const sources = stats ? Object.keys(stats.by_source) : [];

  return (
    <div className="min-h-screen bg-gray-900">
      {/* Header */}
      <header className="bg-gray-800 border-b border-gray-700">
        <div className="max-w-7xl mx-auto px-4 py-4 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <Shield className="w-8 h-8 text-cyan-500" />
            <h1 className="text-xl font-bold text-gray-100">SIEM Log Manager</h1>
          </div>
          <button
            onClick={() => setShowSettings(true)}
            className="p-2 hover:bg-gray-700 rounded-lg transition-colors"
          >
            <Settings className="w-5 h-5 text-gray-400" />
          </button>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-4 py-6 space-y-6">
        {/* Stats */}
        <Stats stats={stats} />

        {/* Filters */}
        <Filters
          search={search}
          setSearch={setSearch}
          level={level}
          setLevel={setLevel}
          source={source}
          setSource={setSource}
          timeRange={timeRange}
          setTimeRange={setTimeRange}
          onRefresh={fetchLogs}
          isLoading={isLoading}
          sources={sources}
        />

        {/* Error */}
        {error && (
          <div className="bg-red-900/50 border border-red-700 text-red-200 px-4 py-3 rounded-lg">
            {error}
          </div>
        )}

        {/* Log Table */}
        <div className="bg-gray-800 rounded-lg overflow-hidden">
          <LogTable logs={logs} isLoading={isLoading} />
        </div>

        {/* Pagination info */}
        <div className="text-gray-500 text-sm">
          Showing {logs.length} logs
        </div>
      </main>

      {/* Settings Modal */}
      {showSettings && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50">
          <div className="bg-gray-800 rounded-lg p-6 w-full max-w-md">
            <h2 className="text-lg font-semibold text-gray-100 mb-4">Settings</h2>
            <div className="space-y-4">
              <div>
                <label className="block text-sm text-gray-400 mb-1">API Key</label>
                <input
                  type="text"
                  value={apiKey}
                  onChange={(e) => setApiKey(e.target.value)}
                  className="w-full px-4 py-2 bg-gray-700 border border-gray-600 rounded-lg text-gray-200 focus:outline-none focus:ring-2 focus:ring-cyan-500"
                />
              </div>
              <div className="flex justify-end gap-2">
                <button
                  onClick={() => setShowSettings(false)}
                  className="px-4 py-2 text-gray-400 hover:text-gray-200"
                >
                  Cancel
                </button>
                <button
                  onClick={handleSaveApiKey}
                  className="px-4 py-2 bg-cyan-600 hover:bg-cyan-700 rounded-lg text-white"
                >
                  Save
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default App;
