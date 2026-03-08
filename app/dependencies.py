import logging
from fastapi import Header, HTTPException
from auth_utils import decode_token
from db import get_db

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("ServiceQ API")


async def get_current_user(authorization: str = Header(None)):
    logger.info(f"Auth request received - Authorization header present: {authorization is not None}")
    
    if not authorization:
        logger.warning("Missing Authorization header")
        raise HTTPException(401, "Missing Authorization header")

    token = authorization.replace("Bearer ", "")
    logger.info(f"Extracted token: {token[:20]}...")
    
    # Decode token
    payload = decode_token(token)
    logger.info(f"Token decode result: {payload}")

    if not payload:
        logger.warning("Invalid token - decode returned None")
        raise HTTPException(401, "Invalid token")

    user_id = int(payload["sub"])
    logger.info(f"Decoded user_id from token: {user_id}")
    
    # Fetch user details from database including company and team info
    db = await get_db()
    logger.info(f"Executing DB query: SELECT company_id, team_name, username, name, role FROM users WHERE id={user_id}")
    cursor = await db.execute(
        "SELECT company_id, team_name, username, name, role FROM users WHERE id=?",
        (user_id,)
    )
    user = await cursor.fetchone()
    logger.info(f"DB query result: {user}")
    
    if not user:
        logger.warning(f"User not found for user_id: {user_id}")
        raise HTTPException(401, "User not found")
    
    company_id = user[0]
    team_name = user[1]
    username = user[2]
    name = user[3]
    role = user[4]
    
    # Get company name from companies table
    company_name = "Unknown"
    if company_id:
        company_cursor = await db.execute(
            "SELECT name FROM companies WHERE id = ?",
            (company_id,)
        )
        company = await company_cursor.fetchone()
        if company:
            company_name = company[0]
    
    # Generate email from username
    email = f"{username.lower()}@serviceq.com"
    
    logger.info(f"User authenticated successfully - user_id: {user_id}, company: {company_name}, team: {team_name}")
    
    # Return a dict with all user details
    return {
        "user_id": user_id, 
        "company_id": company_id,
        "company_name": company_name,
        "team_name": team_name,
        "username": username,
        "name": name,
        "role": role,
        "email": email
    }
