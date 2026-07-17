/**
 * api.js — OOP class-based API service layer for Stavian.
 *
 * Architecture:
 *   ApiClient (base class, axios instance, interceptors)
 *     ├── DataService       → /api/data/*
 *     ├── ForecastService   → /api/forecast/*
 *     ├── DocumentService   → /api/document/*
 *     ├── ChatService       → /api/chat
 *     └── AlertService      → /api/alerts/*
 *
 * Usage: import { dataService, forecastService, ... } from './services/api'
 */
import axios from 'axios';

const API_BASE_URL = (() => {
  const envUrl = import.meta.env.VITE_API_BASE_URL;
  if (envUrl) return envUrl;

  if (typeof window !== 'undefined') {
    const hostname = window.location.hostname;
    if (hostname === 'localhost' || hostname === '127.0.0.1') {
      return 'http://localhost:8000/api';
    }
  }

  return '/api';
})();

// ─────────────────────────────────────────────
// Base class — shared Axios instance + helpers
// ─────────────────────────────────────────────
class ApiClient {
  constructor(baseURL = API_BASE_URL) {
    this.client = axios.create({
      baseURL,
      headers: { 'Content-Type': 'application/json' },
      timeout: 120000, // 120s — TimesFM inference can be slow
    });

    // Response interceptor: log errors globally
    this.client.interceptors.response.use(
      (res) => res,
      (err) => {
        const msg = err?.response?.data?.detail || err.message || 'Unknown API error';
        console.error(`[API Error] ${err?.config?.url}: ${msg}`);
        return Promise.reject(err);
      }
    );
  }

  /** GET helper — returns response.data */
  async get(path, params = {}) {
    const res = await this.client.get(path, { params });
    return res.data;
  }

  /** POST helper — returns response.data */
  async post(path, body = {}, config = {}) {
    const res = await this.client.post(path, body, config);
    return res.data;
  }

  /** DELETE helper */
  async delete(path) {
    const res = await this.client.delete(path);
    return res.data;
  }

  /** Download helper — returns blob URL for file downloads */
  async download(path, params = {}) {
    const res = await this.client.get(path, { params, responseType: 'blob' });
    return res;
  }
}

// ─────────────────────────────────────────────
// DataService — price data CRUD + export
// ─────────────────────────────────────────────
class DataService extends ApiClient {
  /**
   * Get historical prices for a specific commodity.
   * @param {string} commodity - 'pp' | 'pe' | 'pvc'
   */
  async getHistoricalPrices(commodity = 'pp') {
    return this.get('/data/prices', { commodity });
  }

  /**
   * Get most recent N rows — ALL commodities + macro columns.
   * Fixes the "Dữ liệu gần đây" bug (was hard-coded to PP only).
   */
  async getRecentPrices(limit = 20) {
    return this.get('/data/recent', { limit });
  }

  /** Upsert a price record (manual entry form) */
  async upsertPrice(payload) {
    return this.post('/data/prices', payload);
  }

  /**
   * Upload CSV or Excel file for bulk price import.
   * @param {File} file
   */
  async uploadFile(file) {
    const formData = new FormData();
    formData.append('file', file);
    return this.post('/data/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
  }

  /**
   * Download a styled Excel or PDF price report.
   * @param {'excel'|'pdf'} format
   * @param {string} commodity - 'pp' | 'pe' | 'pvc' | 'all'
   * @param {number} days
   * @returns blob URL string
   */
  async downloadExport(format = 'excel', commodity = 'all', days = 90) {
    const res = await this.download('/data/export', { format, commodity, days });
    const blob = new Blob([res.data], { type: res.headers['content-type'] });
    const url = URL.createObjectURL(blob);
    const ext = format === 'excel' ? 'xlsx' : 'pdf';
    const filename = `stavian_price_${commodity}_${days}d.${ext}`;
    // Trigger browser download
    const link = document.createElement('a');
    link.href = url;
    link.download = filename;
    link.click();
    URL.revokeObjectURL(url);
    return filename;
  }

  async getOverview() {
    return this.get('/data/overview');
  }

  async syncMarketData() {
    return this.post('/data/sync');
  }

  async getSyncStatus() {
    return this.get('/data/sync-status');
  }
}

// ─────────────────────────────────────────────
// ForecastService — AI forecast + scenarios
// ─────────────────────────────────────────────
class ForecastService extends ApiClient {
  /**
   * Get standard 3-scenario forecast for a commodity.
   * @returns {{ forecast: Array, reasoning: object }}
   */
  async getForecast(commodity = 'pp', lang = 'vi') {
    const data = await this.get('/forecast/predict', { commodity, lang });
    const forecastDict = data.forecast || {};
    const reasoningDict = data.reasoning || {};

    const baseList = Array.isArray(forecastDict.base) ? forecastDict.base : (forecastDict.base?.forecast || []);
    const bullList = Array.isArray(forecastDict.bull) ? forecastDict.bull : (forecastDict.bull?.forecast || []);
    const bearList = Array.isArray(forecastDict.bear) ? forecastDict.bear : (forecastDict.bear?.forecast || []);

    const formatted = baseList.map((pt, i) => ({
      date: pt.date,
      base: pt.price ?? null,
      bull: (bullList[i] || {}).price ?? null,
      bear: (bearList[i] || {}).price ?? null,
    }));
    return { forecast: formatted, reasoning: reasoningDict, scenarios: forecastDict };
  }

  /**
   * Run a custom scenario simulation.
   */
  async simulateScenario(
    commodity,
    brentChange,
    freightChange,
    geopoliticalChange,
    weatherChange = 0,
    lang = 'vi'
  ) {
    const data = await this.post('/forecast/simulate', {
      commodity,
      brent_change_pct: brentChange,
      freight_change_pct: freightChange,
      sentiment_shock: geopoliticalChange / 100.0,
      weather_shock: weatherChange,
      steps: 30,
      lang,
    });

    const forecastList = data.forecast || [];
    const reasoning = data.reasoning || '';
    const formatted = forecastList.map((pt) => ({
      date: pt.date,
      base: pt.price,
      bull: pt.upper_bound,
      bear: pt.lower_bound,
    }));
    return { forecast: formatted, reasoning };
  }

  /**
   * Get forecast accuracy metrics and ensemble weights (commodity-independent).
   */
  async getAccuracy() {
    return this.get('/forecast/accuracy');
  }
}

// ─────────────────────────────────────────────
// DocumentService — market event intelligence
// ─────────────────────────────────────────────
class DocumentService extends ApiClient {
  /**
   * Fetch all market events, normalized from EventRepository.to_dict() format.
   * Backend now returns pre-serialized dicts — no client-side normalization needed.
   */
  async getEvents() {
    const eventsList = await this.get('/document/events');
    return (eventsList || []).map((ev) => ({
      id: ev.id,
      date: ev.date,
      commodity: ev.commodity || '',
      region: ev.region,
      eventType: ev.eventType || ev.event_type,
      impact: ev.impact,
      severity: ev.severity,
      severityScore: ev.severity_score,
      summary: ev.summary,
      source: ev.source,
    }));
  }

  /**
   * Upload a PDF market report for AI-powered event extraction.
   * @param {File} file
   */
  async uploadPdf(file) {
    const formData = new FormData();
    formData.append('file', file);
    return this.post('/document/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
  }
}

// ─────────────────────────────────────────────
// ChatService — AI market Q&A
// ─────────────────────────────────────────────
class ChatService extends ApiClient {
  /**
   * Send a user message and receive an AI response with citations.
   * @param {string} message
   * @param {Array<{role, content}>} chatHistory
   */
  async sendQuery(message, chatHistory = [], commodity = null) {
    return this.post('/chat', { message, history: chatHistory, commodity });
  }

  async sendDdpQuery(message, history = [], lot = {}, rec = {}) {
    return this.post('/chat/ddp', { message, history, lot, rec });
  }

  async getInsights(commodity = 'overview') {
    return this.get('/chat/insights', { commodity });
  }

  async getSuggestions(commodity = 'overview', q = '') {
    return this.get('/chat/suggestions', { commodity, q });
  }

  async getContext(commodity = 'overview') {
    return this.get('/chat/context', { commodity });
  }

  async getEvents(commodity = 'overview', q = '') {
    return this.get('/chat/events', { commodity, q });
  }
}

// ─────────────────────────────────────────────
// AlertService — price alert management
// ─────────────────────────────────────────────
class AlertService extends ApiClient {
  async listAlerts() {
    return this.get('/alerts');
  }

  async createAlert(data) {
    return this.post('/alerts', data);
  }

  async deleteAlert(id) {
    return this.delete(`/alerts/${id}`);
  }

  async getEvents() {
    return this.get('/alerts/events');
  }

  async markAllRead() {
    return this.post('/alerts/mark-all-read');
  }

  async checkAlerts() {
    return this.post('/alerts/check');
  }
}

// ─────────────────────────────────────────────
// MarketIntelligenceService — Freight, DDP, Hot Market, Inventory recommendations
// ─────────────────────────────────────────────
class MarketIntelligenceService extends ApiClient {
  async getFreightRoutes(origin = '', country = '') {
    return this.get('/freight/routes', { origin_warehouse_code: origin, destination_country: country });
  }

  async getFreightRates(origin = '', country = '', start = '', end = '') {
    return this.get('/freight/rates', {
      origin_warehouse_code: origin,
      destination_country: country,
      start_date: start,
      end_date: end
    });
  }

  async calculateDdp(lotNumber, country) {
    return this.get('/ddp/calculate', { lot_number: lotNumber, destination_country: country });
  }

  async getDdpRecommendations(warehouse = '', sku = '') {
    return this.get('/ddp/recommendations', { warehouse_code: warehouse, sku_code: sku });
  }

  async getHotMarketRanking(commodity, weights = {}) {
    const w_margin = weights.w_margin ?? 0.30;
    const w_volatility = weights.w_volatility ?? 0.15;
    const w_demand = weights.w_demand ?? 0.20;
    const w_producer_cost = weights.w_producer_cost ?? 0.15;
    const w_spread = weights.w_spread ?? 0.20;
    const sum = w_margin + w_volatility + w_demand + w_producer_cost + w_spread;
    
    const normalizedWeights = sum > 0 ? {
      w_margin: Number((w_margin / sum).toFixed(4)),
      w_volatility: Number((w_volatility / sum).toFixed(4)),
      w_demand: Number((w_demand / sum).toFixed(4)),
      w_producer_cost: Number((w_producer_cost / sum).toFixed(4)),
      w_spread: Number((w_spread / sum).toFixed(4)),
    } : { w_margin, w_volatility, w_demand, w_producer_cost, w_spread };
    
    const newSum = normalizedWeights.w_margin + normalizedWeights.w_volatility + normalizedWeights.w_demand + normalizedWeights.w_producer_cost + normalizedWeights.w_spread;
    if (newSum !== 1.0 && newSum > 0) {
      normalizedWeights.w_margin = Number((1.0 - (normalizedWeights.w_volatility + normalizedWeights.w_demand + normalizedWeights.w_producer_cost + normalizedWeights.w_spread)).toFixed(4));
    }

    return this.get('/hot-market/ranking', { commodity, ...normalizedWeights });
  }

  async getInventoryRecommendations(warehouse = '', sku = '', safetyThreshold = 200.0) {
    return this.get('/inventory/recommendations', {
      warehouse_code: warehouse,
      sku_code: sku,
      safety_stock_threshold: safetyThreshold
    });
  }

  async getArbitrageRecommendations(commodity = '', sourceType = '') {
    return this.get('/arbitrage/recommendations', { commodity: commodity || undefined, source_type: sourceType || undefined });
  }

  async getMarketSnapshot() {
    return this.get('/data/market-snapshot');
  }
}

// ─────────────────────────────────────────────
// Singleton exports — one instance per service
// ─────────────────────────────────────────────
export const dataService = new DataService();
export const forecastService = new ForecastService();
export const documentService = new DocumentService();
export const chatService = new ChatService();
export const alertService = new AlertService();
export const marketIntelligenceService = new MarketIntelligenceService();

// Legacy aliases for backward compatibility with existing imports
export const dataEntryService = dataService;
export const overviewService = { getOverview: () => dataService.getOverview() };

// ─────────────────────────────────────────────
// DataLakeService — query price_unified directly
// ─────────────────────────────────────────────
class DataLakeService extends ApiClient {
  async getPrices(params = {}) {
    return this.get('/data-lake/prices', params);
  }

  async getSummary() {
    return this.get('/data-lake/summary');
  }

  async getLatest(commodity, basis) {
    return this.get('/data-lake/latest', { commodity, basis });
  }
}

export const dataLakeService = new DataLakeService();

// ─────────────────────────────────────────────
// IntelligenceService — Signals, Events, Hotspots, Briefs
// ─────────────────────────────────────────────
class IntelligenceService extends ApiClient {
  // Sources
  async getSources(params = {}) {
    return this.get('/intelligence/sources', params);
  }

  // Signals
  async getSignals(params = {}) {
    return this.get('/intelligence/signals', params);
  }

  async getSignal(signalId) {
    return this.get(`/intelligence/signals/${signalId}`);
  }

  // Events
  async getEvents(params = {}) {
    return this.get('/intelligence/events', params);
  }

  async getEvent(eventId) {
    return this.get(`/intelligence/events/${eventId}`);
  }

  async getEventSignals(eventId) {
    return this.get(`/intelligence/events/${eventId}/signals`);
  }

  // Hotspots
  async getHotspots(params = {}) {
    return this.get('/intelligence/hotspots', params);
  }

  async getHotspotsSummary() {
    return this.get('/intelligence/hotspots/summary');
  }

  async getHotspotAlerts() {
    return this.get('/intelligence/hotspots/alerts');
  }

  async getHotspot(name) {
    return this.get(`/intelligence/hotspots/${name}`);
  }

  async updateHotspot(name) {
    return this.post(`/intelligence/hotspots/${name}/update`);
  }

  // Briefs
  async getBrief(date, lang = 'vi') {
    return this.get('/intelligence/brief', { date, lang });
  }

  async getLatestBrief(lang = 'vi') {
    return this.get('/intelligence/brief/latest', { lang });
  }

  async getBriefHistory(days = 7, lang = 'vi') {
    return this.get('/intelligence/brief/history', { days, lang });
  }

  // Status & Pipeline
  async getIntelligenceStatus() {
    return this.get('/intelligence/status');
  }

  async runPipeline(action = 'all') {
    return this.post('/intelligence/pipeline/run', { action });
  }

  async initializeIntelligence() {
    return this.post('/intelligence/initialize');
  }

  async ingestNews() {
    return this.post('/intelligence/news/ingest');
  }

  async ingestNewsAsync() {
    return this.post('/intelligence/news/ingest-async');
  }
}

export const intelligenceService = new IntelligenceService();
