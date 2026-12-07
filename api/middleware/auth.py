"""Authentication middleware."""

from fastapi import HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

security = HTTPBearer()


async def verify_firebase_token(
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> dict:
    """Verify Firebase authentication token.
    
    Args:
        credentials: HTTP bearer credentials
        
    Returns:
        Decoded token payload
        
    Note:
        In production, implement actual Firebase token verification
    """
    token = credentials.credentials
    
    # TODO: Implement actual Firebase token verification
    # For now, return a mock user
    if not token:
        raise HTTPException(status_code=401, detail="Missing authentication token")
    
    # Mock verification - replace with actual Firebase Admin SDK
    return {
        "user_id": "user_123",  # Extract from token in production
        "email": "user@example.com",
    }

