import { useState, Fragment } from 'react';
import {
  useReactTable,
  getCoreRowModel,
  getSortedRowModel,
  getExpandedRowModel,
  flexRender,
  createColumnHelper,
  SortingState,
  ExpandedState,
} from '@tanstack/react-table';
import { format } from 'date-fns';
import { ChevronDown, ChevronUp, ChevronRight } from 'lucide-react';
import type { Log } from '../services/api';

const columnHelper = createColumnHelper<Log>();

const levelColors: Record<string, string> = {
  DEBUG: 'bg-gray-600 text-gray-200',
  INFO: 'bg-blue-600 text-blue-100',
  WARN: 'bg-yellow-600 text-yellow-100',
  WARNING: 'bg-yellow-600 text-yellow-100',
  ERROR: 'bg-red-600 text-red-100',
  CRITICAL: 'bg-red-800 text-red-100',
  FATAL: 'bg-red-900 text-red-100',
};

const columns = [
  columnHelper.display({
    id: 'expand',
    cell: ({ row }) => (
      <button
        onClick={() => row.toggleExpanded()}
        className="p-1 hover:bg-gray-700 rounded"
      >
        {row.getIsExpanded() ? (
          <ChevronDown className="w-4 h-4" />
        ) : (
          <ChevronRight className="w-4 h-4" />
        )}
      </button>
    ),
  }),
  columnHelper.accessor('timestamp', {
    header: 'Timestamp',
    cell: (info) => (
      <span className="text-gray-300 font-mono text-sm">
        {format(new Date(info.getValue()), 'yyyy-MM-dd HH:mm:ss')}
      </span>
    ),
  }),
  columnHelper.accessor('level', {
    header: 'Level',
    cell: (info) => (
      <span
        className={`px-2 py-1 rounded text-xs font-semibold ${
          levelColors[info.getValue()] || 'bg-gray-600'
        }`}
      >
        {info.getValue()}
      </span>
    ),
  }),
  columnHelper.accessor('source', {
    header: 'Source',
    cell: (info) => (
      <span className="text-cyan-400 font-mono text-sm">{info.getValue()}</span>
    ),
  }),
  columnHelper.accessor('message', {
    header: 'Message',
    cell: (info) => (
      <span className="text-gray-200 truncate max-w-md block">
        {info.getValue()}
      </span>
    ),
  }),
];

interface LogTableProps {
  logs: Log[];
  isLoading: boolean;
}

export function LogTable({ logs, isLoading }: LogTableProps) {
  const [sorting, setSorting] = useState<SortingState>([]);
  const [expanded, setExpanded] = useState<ExpandedState>({});

  const table = useReactTable({
    data: logs,
    columns,
    state: { sorting, expanded },
    onSortingChange: setSorting,
    onExpandedChange: setExpanded,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
    getExpandedRowModel: getExpandedRowModel(),
    getRowCanExpand: () => true,
  });

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-cyan-500"></div>
      </div>
    );
  }

  if (logs.length === 0) {
    return (
      <div className="flex items-center justify-center h-64 text-gray-500">
        No logs found. Try adjusting your filters or ingesting some logs.
      </div>
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full">
        <thead>
          {table.getHeaderGroups().map((headerGroup) => (
            <tr key={headerGroup.id} className="border-b border-gray-700">
              {headerGroup.headers.map((header) => (
                <th
                  key={header.id}
                  className="px-4 py-3 text-left text-sm font-semibold text-gray-400 cursor-pointer hover:text-gray-200"
                  onClick={header.column.getToggleSortingHandler()}
                >
                  <div className="flex items-center gap-2">
                    {flexRender(
                      header.column.columnDef.header,
                      header.getContext()
                    )}
                    {header.column.getIsSorted() === 'asc' && (
                      <ChevronUp className="w-4 h-4" />
                    )}
                    {header.column.getIsSorted() === 'desc' && (
                      <ChevronDown className="w-4 h-4" />
                    )}
                  </div>
                </th>
              ))}
            </tr>
          ))}
        </thead>
        <tbody>
          {table.getRowModel().rows.map((row) => {
            const log = row.original;
            return (
              <Fragment key={row.id}>
                <tr className="border-b border-gray-800 hover:bg-gray-800/50">
                  {row.getVisibleCells().map((cell) => (
                    <td key={cell.id} className="px-4 py-3">
                      {flexRender(cell.column.columnDef.cell, cell.getContext())}
                    </td>
                  ))}
                </tr>
                {row.getIsExpanded() && (
                  <tr key={`${row.id}-expanded`} className="bg-gray-800/30">
                    <td colSpan={columns.length} className="px-4 py-4">
                      <div className="space-y-3">
                        <div>
                          <span className="text-gray-500 text-sm">Full Message:</span>
                          <p className="text-gray-200 mt-1 whitespace-pre-wrap break-all">
                            {log.message}
                          </p>
                        </div>
                        {log.metadata && Object.keys(log.metadata).length > 0 && (
                          <div>
                            <span className="text-gray-500 text-sm">Metadata:</span>
                            <pre className="mt-1 p-3 bg-gray-900 rounded text-sm text-cyan-300 overflow-x-auto">
                              {JSON.stringify(log.metadata, null, 2)}
                            </pre>
                          </div>
                        )}
                        <div className="flex gap-6 text-sm">
                          <div>
                            <span className="text-gray-500">ID:</span>{' '}
                            <span className="text-gray-300 font-mono">{log.id}</span>
                          </div>
                          <div>
                            <span className="text-gray-500">Received:</span>{' '}
                            <span className="text-gray-300 font-mono">
                              {log.received_at ? format(new Date(log.received_at), 'yyyy-MM-dd HH:mm:ss') : 'N/A'}
                            </span>
                          </div>
                        </div>
                      </div>
                    </td>
                  </tr>
                )}
              </Fragment>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
