import React from 'react';

const NewsTab = React.lazy(() => import('./NewsTab'));
const DdpTab = React.lazy(() => import('./DdpTab'));
const ArbitrageTab = React.lazy(() => import('./ArbitrageTab'));
const HotMarketTab = React.lazy(() => import('./HotMarketTab'));
const InventoryTab = React.lazy(() => import('./InventoryTab'));
const FreightTab = React.lazy(() => import('./FreightTab'));
const ChatTab = React.lazy(() => import('./ChatTab'));
const DataLakeTab = React.lazy(() => import('./DataLakeTab'));
const SignalsTab = React.lazy(() => import('./SignalsTab'));
const HotspotsTab = React.lazy(() => import('./HotspotsTab'));
const BriefTab = React.lazy(() => import('./BriefTab'));

export const INTEL_TABS = {
  news: NewsTab,
  ddp: DdpTab,
  arbitrage: ArbitrageTab,
  'hot-market': HotMarketTab,
  inventory: InventoryTab,
  freight: FreightTab,
  chat: ChatTab,
  'data-lake': DataLakeTab,
  signals: SignalsTab,
  hotspots: HotspotsTab,
  brief: BriefTab,
};

export const TAB_COMPONENTS = INTEL_TABS;
