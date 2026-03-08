import logging
from jose import jwt, JWTError
from datetime import datetime, timedelta

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("ServiceQ API")

SECRET_KEY = "serviceq-secret"
ALGORITHM = "HS256"


def create_token(user_id: int):
    payload = {
        "sub": str(user_id),
        "exp": datetime.utcnow() + timedelta(hours=8)
    }
    token = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)
    logger.info(f"Token created for user_id: {user_id} | expires at: {payload['exp']}")
    return token


def decode_token(token: str):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        logger.info(f"Token decoded successfully | user_id: {payload.get('sub')} | exp: {payload.get('exp')}")
        return payload
    except JWTError as e:
        logger.warning(f"Token decode failed | error: {str(e)}")
        return None
