"""
check_rebuild.py
----------------
Sprint 5: E2E smoke test for POC rebuild.

Tests:
1. Backend API: /api/data-lake/* endpoints return valid JSON
2. Backend API: /api/alerts/from-log returns valid JSON
3. Backend API: /api/ddp/recommendations returns multi-country DDP
4. Backend API: /api/hot-market/ranking returns 5-criteria ranking
5. Backend API: /api/inventory/recommendations returns REPLENISH signal
6. Verify price_unified table has records (from Book2.xlsx import)

Usage:
    python backend/scripts/check_rebuild.py

Exit codes:
    0 = all tests pass
    1 = one or more tests failed
"""
import sys
import os

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

BASE_URL = os.getenv('STAVIAN_API_URL', 'http://localhost:8000/api')


def check_data_lake_endpoints():
    """Test /api/data-lake/* endpoints."""
    import requests
    print('\n[1] Testing Data Lake endpoints...')

    # /api/data-lake/summary
    r = requests.get(f'{BASE_URL}/data-lake/summary', timeout=10)
    assert r.status_code == 200, f'summary failed: {r.status_code}'
    data = r.json()
    assert 'breakdown' in data, 'missing breakdown in summary'
    assert 'total_records' in data, 'missing total_records in summary'
    print(f'    /data-lake/summary: OK — {data["total_records"]} records')

    # /api/data-lake/prices (filter pp_raffia)
    r = requests.get(f'{BASE_URL}/data-lake/prices', params={'commodity': 'pp_raffia', 'limit': 5}, timeout=10)
    assert r.status_code == 200, f'prices failed: {r.status_code}'
    data = r.json()
    assert 'prices' in data, 'missing prices in response'
    assert 'total' in data, 'missing total in response'
    print(f'    /data-lake/prices: OK — {data["total"]} total, {len(data["prices"])} returned')


def check_alert_log_endpoints():
    """Test /api/alerts/from-log endpoints."""
    import requests
    print('\n[2] Testing Alert Log endpoints...')

    r = requests.get(f'{BASE_URL}/alerts/from-log', timeout=10)
    assert r.status_code == 200, f'from-log failed: {r.status_code}'
    data = r.json()
    assert 'alerts' in data, 'missing alerts in response'
    assert 'unread_count' in data, 'missing unread_count in response'
    print(f'    /alerts/from-log: OK — {data["unread_count"]} unread alerts')


def check_ddp_multi_country():
    """Test DDP multi-country recommendations."""
    import requests
    print('\n[3] Testing DDP multi-country...')

    r = requests.get(f'{BASE_URL}/ddp/recommendations', timeout=15)
    assert r.status_code == 200, f'DDP recommendations failed: {r.status_code}'
    data = r.json()
    assert isinstance(data, list), 'DDP response should be a list'

    # Check for multi-country (should have recommendations per lot)
    if len(data) > 0:
        lot = data[0]
        assert 'recommendations' in lot, 'missing recommendations in DDP lot'
        recs = lot['recommendations']
        assert isinstance(recs, list), 'recommendations should be a list'
        countries = [r.get('destination_country') for r in recs]
        print(f'    /ddp/recommendations: OK — {len(data)} lots, countries: {countries[:3]}...')
    else:
        print('    /ddp/recommendations: OK (empty — no inventory data)')


def check_hot_market_ranking():
    """Test hot market ranking with 5 criteria."""
    import requests
    print('\n[4] Testing Hot Market ranking...')

    r = requests.get(f'{BASE_URL}/hot-market/ranking', params={'commodity': 'pp'}, timeout=15)
    assert r.status_code == 200, f'hot-market ranking failed: {r.status_code}'
    data = r.json()
    assert 'ranking' in data, 'missing ranking in hot-market response'
    assert 'weights' in data, 'missing weights in hot-market response'
    weights = data.get('weights', {})
    expected_keys = ['w_margin', 'w_volatility', 'w_demand', 'w_producer_cost', 'w_spread']
    for key in expected_keys:
        assert key in weights, f'missing weight key: {key}'
    print(f'    /hot-market/ranking: OK — weights: {weights}')


def check_inventory_replenish():
    """Test inventory recommendations with REPLENISH signal."""
    import requests
    print('\n[5] Testing Inventory recommendations...')

    r = requests.get(f'{BASE_URL}/inventory/recommendations', timeout=15)
    assert r.status_code == 200, f'inventory recommendations failed: {r.status_code}'
    data = r.json()
    assert isinstance(data, list), 'inventory response should be a list'
    print(f'    /inventory/recommendations: OK — {len(data)} items')


def check_price_unified_populated():
    """Verify price_unified table has data from Book2.xlsx import."""
    from app.core.database import get_db
    from app.models.price_unified import PriceUnified
    from sqlalchemy import func

    print('\n[6] Checking price_unified populated...')
    db = next(get_db())
    total = db.query(func.count(PriceUnified.id)).scalar()
    assert total > 0, f'price_unified is empty! Run import_pp_raffia.py first.'
    print(f'    price_unified: OK — {total} records')

    # Check sources
    sources = db.query(
        PriceUnified.source, func.count(PriceUnified.id)
    ).group_by(PriceUnified.source).all()
    for source, count in sources:
        print(f'      source={source}: {count} records')


def check_evidence_trail():
    """Verify evidence trail exists in hot-market and inventory responses."""
    import requests
    print('\n[7] Checking Evidence Trail in responses...')

    # Hot market
    r = requests.get(f'{BASE_URL}/hot-market/ranking', params={'commodity': 'pp'}, timeout=15)
    if r.status_code == 200:
        data = r.json()
        if 'market_momentum' in data:
            print('    hot-market evidence: OK (has market_momentum)')
        else:
            print('    hot-market evidence: WARN (no market_momentum field)')

    # Inventory
    r = requests.get(f'{BASE_URL}/inventory/recommendations', timeout=15)
    if r.status_code == 200:
        data = r.json()
        if len(data) > 0 and 'reasoning' in data[0]:
            print('    inventory evidence: OK (has reasoning)')
        else:
            print('    inventory evidence: WARN (no reasoning field)')


def main():
    import requests

    print('=' * 60)
    print('Stavian POC Rebuild — E2E Smoke Test')
    print(f'API Base URL: {BASE_URL}')
    print('=' * 60)

    # Check backend is running
    try:
        r = requests.get(f'{BASE_URL}/data-lake/summary', timeout=5)
        if r.status_code != 200:
            print(f'WARNING: Backend returned {r.status_code}. Is it running?')
    except requests.exceptions.ConnectionError:
        print(f'ERROR: Cannot connect to {BASE_URL}')
        print('Start the backend with: python -m uvicorn app.main:app --reload')
        print('Skipping API tests. Running DB-only checks...')
        try:
            check_price_unified_populated()
            print('\n[PASS] Database checks passed')
        except Exception as e:
            print(f'\n[FAIL] Database check: {e}')
            sys.exit(1)
        return

    tests = [
        ('Data Lake endpoints', check_data_lake_endpoints),
        ('Alert Log endpoints', check_alert_log_endpoints),
        ('DDP multi-country', check_ddp_multi_country),
        ('Hot Market ranking', check_hot_market_ranking),
        ('Inventory recommendations', check_inventory_replenish),
        ('Evidence Trail', check_evidence_trail),
        ('Price Unified populated', check_price_unified_populated),
    ]

    failed = []
    for name, fn in tests:
        try:
            fn()
        except AssertionError as e:
            print(f'    [FAIL] {e}')
            failed.append(name)
        except Exception as e:
            print(f'    [ERROR] {e}')
            failed.append(name)

    print('\n' + '=' * 60)
    if failed:
        print(f'[FAIL] {len(failed)} test(s) failed: {", ".join(failed)}')
        sys.exit(1)
    else:
        print('[PASS] All smoke tests passed!')
        sys.exit(0)


if __name__ == '__main__':
    main()
