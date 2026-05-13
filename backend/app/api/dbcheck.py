import asyncio
from app.core.database import engine, Base, init_db


async def reset_database():
    async with engine.begin() as conn:
        print("⚠️ Dropping all tables...")
        await conn.run_sync(Base.metadata.drop_all)

        print("📦 Recreating tables...")
        await conn.run_sync(Base.metadata.create_all)

    print("👤 Creating superadmin...")
    await init_db()

    print("✅ Database fully reset!")


if __name__ == "__main__":
    asyncio.run(reset_database())