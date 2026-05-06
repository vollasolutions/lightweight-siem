import type { LogStats } from '../services/api';

interface StatsProps {
  stats: LogStats | null;
}

const levelColors: Record<string, string> = {
  DEBUG: 'text-gray-400',
  INFO: 'text-blue-400',
  WARN: 'text-yellow-400',
  WARNING: 'text-yellow-400',
  ERROR: 'text-red-400',
  CRITICAL: 'text-red-500',
};

export function Stats({ stats }: StatsProps) {
  if (!stats) return null;

  return (
    <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
      <div className="bg-gray-800 rounded-lg p-4">
        <div className="text-gray-500 text-sm">Total Logs</div>
        <div className="text-2xl font-bold text-cyan-400">
          {stats.total_logs.toLocaleString()}
        </div>
      </div>

      <div className="bg-gray-800 rounded-lg p-4">
        <div className="text-gray-500 text-sm">By Level</div>
        <div className="space-y-1 mt-1">
          {Object.entries(stats.by_level).slice(0, 4).map(([level, count]) => (
            <div key={level} className="flex justify-between text-sm">
              <span className={levelColors[level] || 'text-gray-400'}>{level}</span>
              <span className="text-gray-300">{count.toLocaleString()}</span>
            </div>
          ))}
        </div>
      </div>

      <div className="bg-gray-800 rounded-lg p-4 col-span-2">
        <div className="text-gray-500 text-sm">Top Sources</div>
        <div className="flex flex-wrap gap-2 mt-2">
          {Object.entries(stats.by_source).slice(0, 5).map(([source, count]) => (
            <span
              key={source}
              className="px-2 py-1 bg-gray-700 rounded text-sm text-cyan-400"
            >
              {source}: {count.toLocaleString()}
            </span>
          ))}
        </div>
      </div>
    </div>
  );
}
