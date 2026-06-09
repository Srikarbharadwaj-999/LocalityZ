import asyncio
import os
import sys
from dotenv import load_dotenv
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy import text
import redis.asyncio as aioredis

# Load environment variables
load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")
REDIS_URL = os.getenv("REDIS_URL")

async def verify_postgres() -> bool:
    print(f"[*] Testing PostgreSQL connection: {DATABASE_URL} ...")
    if not DATABASE_URL:
        print("[!] DATABASE_URL is not set!")
        return False
    try:
        engine = create_async_engine(DATABASE_URL, echo=False)
        async with engine.connect() as conn:
            result = await conn.execute(text("SELECT 1;"))
            val = result.scalar()
            if val == 1:
                print("[+] PostgreSQL connection successful!")
                return True
            else:
                print(f"[!] PostgreSQL returned unexpected scalar: {val}")
                return False
    except Exception as e:
        print(f"[!] PostgreSQL connection failed: {str(e)}")
        return False

async def verify_redis() -> bool:
    print(f"[*] Testing Redis connection: {REDIS_URL} ...")
    if not REDIS_URL:
        print("[!] REDIS_URL is not set!")
        return False
    try:
        r = aioredis.from_url(REDIS_URL, decode_responses=True)
        ping_result = await r.ping()
        if ping_result:
            print("[+] Redis connection successful (PING -> PONG)!")
            return True
        else:
            print("[!] Redis ping did not return success status.")
            return False
    except Exception as e:
        print(f"[!] Redis connection failed: {str(e)}")
        return False

async def main():
    print("=" * 60)
    print("Localityz Setup Verification Service")
    print("=" * 60)
    
    postgres_ok = await verify_postgres()
    print("-" * 60)
    redis_ok = await verify_redis()
    print("=" * 60)
    
    if postgres_ok and redis_ok:
        print("[SUCCESS] All environment services are online and configured correctly!")
        sys.exit(0)
    else:
        print("[ERROR] One or more environment services are offline or misconfigured.")
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())
