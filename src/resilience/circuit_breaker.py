import time
import logging

logger = logging.getLogger(__name__)

class CircuitBreaker:
    """Circuit breaker to prevent cascading failures.
    
    States:
        CLOSED: Normal operation. Failures are counted.
        OPEN: Requests are rejected immediately. Waits for recovery timeout.
        HALF_OPEN: One test request is allowed. Success -> CLOSED, Failure -> OPEN.
    """
    
    CLOSED = "closed"
    OPEN = "open" 
    HALF_OPEN = "half_open"
    
    def __init__(self, failure_threshold: int = 5, recovery_timeout: int = 30, enabled: bool = True):
        self._enabled = enabled
        self._state = self.CLOSED
        self._failure_count = 0
        self._failure_threshold = failure_threshold
        self._recovery_timeout = recovery_timeout
        self._last_failure_time = 0.0
        self._total_trips = 0
    
    def allow_request(self) -> bool:
        if not self._enabled:
            return True
            
        if self._state == self.CLOSED:
            return True
            
        if self._state == self.OPEN:
            if time.time() - self._last_failure_time >= self._recovery_timeout:
                self._transition_state(self.HALF_OPEN)
                return True
            return False
            
        if self._state == self.HALF_OPEN:
            return False
            
        return True
        
    def record_success(self):
        if not self._enabled:
            return
            
        if self._state == self.HALF_OPEN:
            self._transition_state(self.CLOSED)
        elif self._state == self.CLOSED:
            self._failure_count = 0
            
    def record_failure(self):
        if not self._enabled:
            return
            
        self._last_failure_time = time.time()
        
        if self._state == self.HALF_OPEN:
            self._transition_state(self.OPEN)
        elif self._state == self.CLOSED:
            self._failure_count += 1
            if self._failure_count >= self._failure_threshold:
                self._transition_state(self.OPEN)
                
    def _transition_state(self, new_state: str):
        logger.info(f"Circuit breaker transitioning from {self._state} to {new_state}")
        if new_state == self.OPEN and self._state != self.OPEN:
            self._total_trips += 1
        self._state = new_state
        if new_state == self.CLOSED:
            self._failure_count = 0
            
    @property
    def state(self) -> str:
        return self._state
        
    @property
    def total_trips(self) -> int:
        return self._total_trips
