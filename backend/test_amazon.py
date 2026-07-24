import asyncio
from app.services.trend_engine import AmazonRSSSource

async def main():
    source = AmazonRSSSource()
    res = await source.fetch("US")
    print(f"Results from Amazon RSS: {len(res)}")
    for r in res[:2]:
        print(r)

asyncio.run(main())
