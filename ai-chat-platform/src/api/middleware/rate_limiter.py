from fastapi import Request, HTTPException
from starlette.middleware.base import BaseHTTPMiddleware
from time import time

class RateLimiterMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, max_requests: int, time_window: int):
        super().__init__(app)
        self.max_requests = max_requests
        self.time_window = time_window
        self.requests = {}

    async def dispatch(self, request: Request, call_next):
        client_ip = request.client.host
        current_time = time()

        if client_ip not in self.requests:
            self.requests[client_ip] = []

        # Remove timestamps that are outside the time window
        self.requests[client_ip] = [
            timestamp for timestamp in self.requests[client_ip]
            if current_time - timestamp < self.time_window
        ]

        if len(self.requests[client_ip]) >= self.max_requests:
            raise HTTPException(status_code=429, detail="Rate limit exceeded")

        # Record the current request timestamp
        self.requests[client_ip].append(current_time)

        response = await call_next(request)
        return response

def rate_limiter(max_requests: int, time_window: int):
    return RateLimiterMiddleware(max_requests=max_requests, time_window=time_window)