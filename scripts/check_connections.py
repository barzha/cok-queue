import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from core.config import settings
from core.database import engine
from core.redis_client import get_redis
from sqlalchemy import text


async def check_postgres():
    print("Checking PostgreSQL...", end=" ")
    try:
        async with engine.connect() as conn:
            result = await conn.execute(text("SELECT version()"))
            version = result.scalar()
            print(f"OK\n   {version}")
    except Exception as e:
        print(f"ERROR: {e}")
        return False
    return True


async def check_redis():
    print("Checking Redis...", end=" ")
    try:
        redis = get_redis()
        await redis.ping()
        print("OK")
        await redis.aclose()
    except Exception as e:
        print(f"ERROR: {e}")
        return False
    return True


async def main():
    print("\n=== Connection check ===\n")
    pg_ok = await check_postgres()
    rd_ok = await check_redis()
    print()
    if pg_ok and rd_ok:
        print("All connections OK!")
        sys.exit(0)
    else:
        print("Connection problems found")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())