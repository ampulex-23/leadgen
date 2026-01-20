"""Test FNS API client."""
import asyncio
import json
from leadgen.enrichment.fns_client import FNSClient


async def test():
    client = FNSClient()
    try:
        # Test search first
        search_result = await client.search_company('Рокет Лаунч')
        print('=== SEARCH RESULT ===')
        print(json.dumps(search_result, ensure_ascii=False, indent=2, default=str))
        
        # Test by INN directly
        print('\n=== BY INN ===')
        egr_result = await client.get_company_by_inn('9723124572')
        if egr_result:
            parsed = client.parse_company_data(egr_result)
            print(json.dumps(parsed, ensure_ascii=False, indent=2, default=str))
    finally:
        await client.close()


if __name__ == '__main__':
    asyncio.run(test())
