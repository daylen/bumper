from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

security = HTTPBearer()

HARDCODED_TOKEN = "bumper-local"


def get_current_user(creds: HTTPAuthorizationCredentials = Depends(security)) -> str:
    if creds.credentials != HARDCODED_TOKEN:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    return "local"
