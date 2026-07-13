/**
 * LoadingSkeleton — animated skeleton placeholders for loading states.
 * Provides card-level and row-level skeleton variants.
 */
import React from 'react';

/** Single skeleton line with optional width */
export function SkeletonLine({ className = '' }) {
  return (
    <div className={`h-4 bg-gray-100 rounded animate-pulse ${className}`} />
  );
}

/** Full stat card skeleton */
export function StatCardSkeleton() {
  return (
    <div className="glass-effect p-6 rounded-2xl space-y-3 animate-pulse">
      <div className="h-3 w-24 bg-gray-100 rounded" />
      <div className="h-9 w-36 bg-gray-100 rounded mt-2" />
      <div className="h-4 w-28 bg-gray-100 rounded" />
    </div>
  );
}

/** Chart area skeleton */
export function ChartSkeleton({ height = 'h-64' }) {
  return (
    <div className={`${height} w-full bg-gray-50 rounded-xl animate-pulse flex items-end justify-around px-4 pb-4 gap-1`}>
      {Array.from({ length: 20 }).map((_, i) => (
        <div
          key={i}
          className="bg-gray-200 rounded-t w-full"
          style={{ height: `${20 + Math.random() * 60}%` }}
        />
      ))}
    </div>
  );
}

/** Table row skeleton */
export function TableRowSkeleton({ cols = 5 }) {
  return (
    <tr>
      {Array.from({ length: cols }).map((_, i) => (
        <td key={i} className="px-4 py-3">
          <div className="h-3 bg-gray-100 rounded animate-pulse" />
        </td>
      ))}
    </tr>
  );
}

/** Page-level full loading overlay */
export function PageLoadingSkeleton() {
  return (
    <div className="space-y-6 animate-fade-in">
      <div className="flex justify-between items-center">
        <div className="h-8 w-64 bg-gray-100 rounded animate-pulse" />
        <div className="h-10 w-48 bg-gray-100 rounded-xl animate-pulse" />
      </div>
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <StatCardSkeleton />
        <StatCardSkeleton />
        <StatCardSkeleton />
      </div>
      <div className="glass-effect p-6 rounded-2xl">
        <div className="h-5 w-48 bg-gray-100 rounded animate-pulse mb-4" />
        <ChartSkeleton height="h-72" />
      </div>
    </div>
  );
}

export default PageLoadingSkeleton;
