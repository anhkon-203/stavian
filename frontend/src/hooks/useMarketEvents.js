/**
 * useMarketEvents — custom hook for fetching and filtering qualitative market events.
 * Supports 45-day window filtering and commodity matching.
 */
import { useState, useEffect, useCallback } from 'react';
import { documentService } from '../services/api';

const CUTOFF_DAYS = 45;

function isWithinDays(dateStr, days) {
  const evDate = new Date(dateStr);
  const cutoff = new Date();
  cutoff.setDate(cutoff.getDate() - days);
  return evDate >= cutoff && evDate <= new Date();
}

export function useMarketEvents(commodity = 'overview', limit = 3) {
  const [events, setEvents] = useState([]);
  const [allEvents, setAllEvents] = useState([]);
  const [isLoading, setIsLoading] = useState(true);

  const fetchEvents = useCallback(async () => {
    setIsLoading(true);
    try {
      const data = await documentService.getEvents();
      setAllEvents(data);
    } catch (err) {
      console.error('[useMarketEvents] Failed to fetch events:', err);
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchEvents();
  }, [fetchEvents]);

  useEffect(() => {
    if (!allEvents.length) return;

    const filtered = allEvents.filter((ev) => {
      if (!ev.date || !isWithinDays(ev.date, CUTOFF_DAYS)) return false;

      if (commodity === 'overview') return true; // overview shows all recent events

      const evComms = (ev.commodity || '')
        .toLowerCase()
        .split(',')
        .map((c) => c.trim());
      return evComms.includes(commodity.toLowerCase()) || evComms.includes('all');
    });

    setEvents(filtered.slice(0, limit));
  }, [allEvents, commodity, limit]);

  return { events, allEvents, isLoading, refetch: fetchEvents };
}
