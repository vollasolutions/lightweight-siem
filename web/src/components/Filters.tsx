import { Search, RefreshCw } from 'lucide-react';

interface FiltersProps {
  search: string;
  setSearch: (value: string) => void;
  level: string;
  setLevel: (value: string) => void;
  source: string;
  setSource: (value: string) => void;
  timeRange: string;
  setTimeRange: (value: string) => void;
  onRefresh: () => void;
  isLoading: boolean;
  sources: string[];
}

const LEVELS = ['', 'DEBUG', 'INFO', 'WARN', 'ERROR', 'CRITICAL'];
const TIME_RANGES = [
  { value: '', label: 'All time' },
  { value: '15m', label: 'Last 15 minutes' },
  { value: '1h', label: 'Last hour' },
  { value: '24h', label: 'Last 24 hours' },
  { value: '7d', label: 'Last 7 days' },
];

export function Filters({
  search,
  setSearch,
  level,
  setLevel,
  source,
  setSource,
  timeRange,
  setTimeRange,
  onRefresh,
  isLoading,
  sources,
}: FiltersProps) {
  return (
    <div className="flex flex-wrap gap-4 items-center">
      <div className="relative flex-1 min-w-64">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-500" />
        <input
          type="text"
          placeholder="Search logs..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="w-full pl-10 pr-4 py-2 bg-gray-800 border border-gray-700 rounded-lg text-gray-200 placeholder-gray-500 focus:outline-none focus:ring-2 focus:ring-cyan-500 focus:border-transparent"
        />
      </div>

      <select
        value={level}
        onChange={(e) => setLevel(e.target.value)}
        className="px-4 py-2 bg-gray-800 border border-gray-700 rounded-lg text-gray-200 focus:outline-none focus:ring-2 focus:ring-cyan-500"
      >
        <option value="">All Levels</option>
        {LEVELS.filter(Boolean).map((l) => (
          <option key={l} value={l}>
            {l}
          </option>
        ))}
      </select>

      <select
        value={source}
        onChange={(e) => setSource(e.target.value)}
        className="px-4 py-2 bg-gray-800 border border-gray-700 rounded-lg text-gray-200 focus:outline-none focus:ring-2 focus:ring-cyan-500"
      >
        <option value="">All Sources</option>
        {sources.map((s) => (
          <option key={s} value={s}>
            {s}
          </option>
        ))}
      </select>

      <select
        value={timeRange}
        onChange={(e) => setTimeRange(e.target.value)}
        className="px-4 py-2 bg-gray-800 border border-gray-700 rounded-lg text-gray-200 focus:outline-none focus:ring-2 focus:ring-cyan-500"
      >
        {TIME_RANGES.map((t) => (
          <option key={t.value} value={t.value}>
            {t.label}
          </option>
        ))}
      </select>

      <button
        onClick={onRefresh}
        disabled={isLoading}
        className="p-2 bg-cyan-600 hover:bg-cyan-700 disabled:bg-gray-700 rounded-lg transition-colors"
      >
        <RefreshCw className={`w-5 h-5 ${isLoading ? 'animate-spin' : ''}`} />
      </button>
    </div>
  );
}
