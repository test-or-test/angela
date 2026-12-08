# modules/rate_limiter.py
"""Rate limiting for commands and TTS to prevent spam."""
import logging
import os
import time
import asyncio
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Dict, Optional, Tuple
from collections import deque

try:
    from modules.logger import get_logger
    logger = get_logger(__name__)
except Exception:
    logger = logging.getLogger(__name__)

try:
    from telegram.config import CREATOR_ID
except Exception:
    CREATOR_ID = int(os.getenv("CREATOR_ID", "0"))


@dataclass
class RateLimitConfig:
    """Configuration for a rate limit bucket."""
    max_requests: int
    window_seconds: float
    block_duration_seconds: float = 300  # 5 min block after limit exceeded


@dataclass
class BucketState:
    """Current state of a rate limit bucket."""
    requests: deque = field(default_factory=deque)
    blocked_until: float = 0
    total_blocked: int = 0


class RateLimiter:
    """Token bucket rate limiter with sliding window and blocking."""
    
    DEFAULT_LIMITS = {
        "command": RateLimitConfig(max_requests=20, window_seconds=60, block_duration_seconds=300),
        "tts": RateLimitConfig(max_requests=5, window_seconds=300, block_duration_seconds=600),
        "voice": RateLimitConfig(max_requests=10, window_seconds=60, block_duration_seconds=300),
        "media": RateLimitConfig(max_requests=10, window_seconds=60, block_duration_seconds=300),
        "proactive": RateLimitConfig(max_requests=5, window_seconds=3600, block_duration_seconds=1800),
    }
    
    # Special limits for creator
    CREATOR_MULTIPLIER = 5
    
    def __init__(self, custom_limits: Optional[Dict[str, RateLimitConfig]] = None):
        self.limits = self.DEFAULT_LIMITS.copy()
        if custom_limits:
            self.limits.update(custom_limits)
        
        self.buckets: Dict[str, Dict[int, BucketState]] = defaultdict(dict)
        self._lock = asyncio.Lock()
    
    def _get_bucket(self, bucket_type: str, user_id: int) -> BucketState:
        """Get or create bucket state for user and type."""
        if user_id not in self.buckets[bucket_type]:
            self.buckets[bucket_type][user_id] = BucketState()
        return self.buckets[bucket_type][user_id]
    
    def _get_limit(self, bucket_type: str, user_id: int) -> RateLimitConfig:
        """Get limit config, applying creator multiplier."""
        limit = self.limits.get(bucket_type, self.DEFAULT_LIMITS["command"])
        if user_id == CREATOR_ID:
            # Creator gets higher limits
            return RateLimitConfig(
                max_requests=limit.max_requests * self.CREATOR_MULTIPLIER,
                window_seconds=limit.window_seconds,
                block_duration_seconds=limit.block_duration_seconds
            )
        return limit
    
    def _clean_window(self, bucket: BucketState, window_seconds: float):
        """Remove expired requests from the sliding window."""
        now = time.time()
        cutoff = now - window_seconds
        while bucket.requests and bucket.requests[0] < cutoff:
            bucket.requests.popleft()
    
    async def check_rate_limit(self, bucket_type: str, user_id: int) -> Tuple[bool, Dict]:
        """
        Check if request is allowed.
        
        Returns:
            (allowed, info_dict)
            info_dict contains: allowed, remaining, reset_at, blocked, blocked_until
        """
        async with self._lock:
            bucket = self._get_bucket(bucket_type, user_id)
            limit = self._get_limit(bucket_type, user_id)
            now = time.time()
            
            # Check if blocked
            if bucket.blocked_until > now:
                return False, {
                    "allowed": False,
                    "blocked": True,
                    "blocked_until": bucket.blocked_until,
                    "retry_after": int(bucket.blocked_until - now),
                    "limit": limit.max_requests,
                    "window_seconds": limit.window_seconds,
                    "remaining": 0,
                }
            
            # Clean expired requests
            self._clean_window(bucket, limit.window_seconds)
            
            # Check limit
            current_count = len(bucket.requests)
            remaining = max(0, limit.max_requests - current_count)
            
            if current_count >= limit.max_requests:
                # Block the user
                bucket.blocked_until = now + limit.block_duration_seconds
                bucket.total_blocked += 1
                logger.warning(
                    f"Rate limit exceeded for user {user_id} on {bucket_type}: "
                    f"{current_count}/{limit.max_requests} in {limit.window_seconds}s. "
                    f"Blocked for {limit.block_duration_seconds}s"
                )
                return False, {
                    "allowed": False,
                    "blocked": True,
                    "blocked_until": bucket.blocked_until,
                    "retry_after": limit.block_duration_seconds,
                    "limit": limit.max_requests,
                    "window_seconds": limit.window_seconds,
                    "remaining": 0,
                }
            
            # Allow request
            bucket.requests.append(now)
            return True, {
                "allowed": True,
                "blocked": False,
                "limit": limit.max_requests,
                "window_seconds": limit.window_seconds,
                "remaining": remaining - 1,
                "reset_at": now + limit.window_seconds,
            }
    
    def get_status(self, bucket_type: str, user_id: int) -> Dict:
        """Get current rate limit status for a user."""
        bucket = self._get_bucket(bucket_type, user_id)
        limit = self._get_limit(bucket_type, user_id)
        now = time.time()
        
        self._clean_window(bucket, limit.window_seconds)
        current = len(bucket.requests)
        
        return {
            "bucket_type": bucket_type,
            "user_id": user_id,
            "current": len(bucket.requests),
            "limit": limit.max_requests,
            "remaining": max(0, limit.max_requests - current),
            "window_seconds": limit.window_seconds,
            "blocked": bucket.blocked_until > time.time(),
            "blocked_until": bucket.blocked_until if bucket.blocked_until > time.time() else None,
            "total_blocked": bucket.total_blocked,
            "reset_at": time.time() + limit.window_seconds,
        }
    
    def reset_user(self, user_id: int, bucket_type: Optional[str] = None):
        """Reset rate limit for a user (admin action)."""
        if bucket_type:
            if user_id in self.buckets.get(bucket_type, {}):
                del self.buckets[bucket_type][user_id]
        else:
            for bucket in self.buckets.values():
                if user_id in bucket:
                    del bucket[user_id]


# Global rate limiter instance
_rate_limiter: Optional["RateLimiter"] = None


def get_rate_limiter() -> "RateLimiter":
    """Get or create global rate limiter instance."""
    global _rate_limiter
    if _rate_limiter is None:
        _rate_limiter = RateLimiter()
    return _rate_limiter


async def check_command_rate_limit(user_id: int) -> Tuple[bool, Dict]:
    """Check rate limit for a command."""
    limiter = get_rate_limiter()
    return await limiter.check_rate_limit("command", user_id)


async def check_tts_rate_limit(user_id: int) -> Tuple[bool, Dict]:
    """Check rate limit for TTS."""
    limiter = get_rate_limiter()
    return await limiter.check_rate_limit("tts", user_id)


async def check_voice_rate_limit(user_id: int) -> Tuple[bool, Dict]:
    """Check rate limit for voice messages."""
    limiter = get_rate_limiter()
    return await limiter.check_rate_limit("voice", user_id)


# Decorator for easy rate limiting
def rate_limited(bucket_type: str):
    """Decorator to apply rate limiting to a handler."""
    def decorator(func):
        async def wrapper(*args, **kwargs):
            # Try to extract user_id from args
            user_id = None
            for arg in args:
                if hasattr(arg, 'sender_id'):
                    user_id = arg.sender_id
                    break
                elif hasattr(arg, 'user_id'):
                    user_id = arg.user_id
                    break
                elif isinstance(arg, dict) and 'user_id' in arg:
                    user_id = arg['user_id']
                    break
            
            if user_id is not None:
                allowed, info = await check_command_rate_limit(user_id)
                if not allowed:
                    # Rate limited - send error message
                    return {"rate_limited": True, "info": info}
            
            return await func(*args, **kwargs)
        return wrapper
    return decorator


# Alias for backwards compatibility
rate_limit = rate_limited