class NotFoundException(Exception):
    pass

class ValidationException(Exception):
    pass

class AuthenticationException(Exception):
    pass

class AuthorizationException(Exception):
    pass

class RateLimitExceededException(Exception):
    pass

class InternalServerErrorException(Exception):
    pass