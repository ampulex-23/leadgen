"""Test DaData response structure."""
import asyncio
import json
from leadgen.enrichment.dadata_client import DaDataClient


async def test():
    client = DaDataClient()
    try:
        result = await client.get_by_inn('3808214665')
        if result:
            data = result.get('data', {})
            print('=== RAW DATA KEYS ===')
            print(list(data.keys()))
            print('\n=== FOUNDERS ===')
            print(json.dumps(data.get('founders'), ensure_ascii=False, indent=2))
            print('\n=== MANAGERS ===')
            print(json.dumps(data.get('managers'), ensure_ascii=False, indent=2))
            print('\n=== OKVEDS ===')
            print(json.dumps(data.get('okveds'), ensure_ascii=False, indent=2))
            print('\n=== OKVED ===')
            print(data.get('okved'))
    finally:
        await client.close()


if __name__ == '__main__':
    asyncio.run(test())
