"""Test FNS API with individual (FL) INN."""
import asyncio
import aiohttp
import json

FNS_API_KEY = '0775208fa2bb3c5137cc92b8fb9fa59e17b540e3'

async def test_fl_inn(inn: str):
    async with aiohttp.ClientSession() as session:
        # Try egr endpoint
        print(f'=== Testing INN: {inn} ===')
        
        url = 'https://api-fns.ru/api/egr'
        params = {'req': inn, 'key': FNS_API_KEY}
        
        async with session.get(url, params=params) as resp:
            data = await resp.json()
            print('EGR Response:')
            print(json.dumps(data, ensure_ascii=False, indent=2))
        
        # Try search endpoint
        url2 = 'https://api-fns.ru/api/search'
        params2 = {'q': inn, 'key': FNS_API_KEY}
        
        async with session.get(url2, params=params2) as resp:
            data = await resp.json()
            print('\nSearch Response:')
            print(json.dumps(data, ensure_ascii=False, indent=2))

if __name__ == '__main__':
    import sys
    inn = sys.argv[1] if len(sys.argv) > 1 else '502986570070'
    asyncio.run(test_fl_inn(inn))
