import aiosqlite

DATABASE = "serviceq.db"

async def get_db():
    db = await aiosqlite.connect(DATABASE)
    db.row_factory = aiosqlite.Row
    return db