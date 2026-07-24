import asyncio
from app.services.trend_engine import TrendEngine

async def main():
    engine = TrendEngine()
    print("Sources:", engine.get_source_names())
    res = await engine.discover("US", limit=5, min_opportunity_score=10)
    print(f"Results from TrendEngine: {len(res)}")
    for r in res:
        print(f"[{r['source']}] {r['title']} - Score: {r['opportunity_score']}")

asyncio.run(main())
