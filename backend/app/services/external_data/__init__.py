"""
external_data
-------------
Adapter layer for external market data providers.

This package standardizes Brent, FX, Freight, and Resin price ingestion so
downstream services (market_data_fetcher, DDP engine, forecast) don't depend
on concrete provider implementations.

Current adapters:
- FredYfinanceBrentAdapter
- ErApiYfinanceFxAdapter
- YfinanceFreightIndexAdapter
- DceResinAdapter

Placeholder stubs:
- PlattsResinAdapter
- IcisResinAdapter

Adding a new provider later only requires:
1) Adding a new adapter class implementing ExternalMarketDataAdapter
2) Registering it in the provider registry or swapping the default in config
"""
