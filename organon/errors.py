from enum import StrEnum

STATUS_FORBIDDEN = 403
STATUS_NOT_FOUND = 404
STATUS_CONFLICT = 409
STATUS_INVALID = 422
STATUS_INTERNAL = 500


class ErrorCode(StrEnum):
    UNKNOWN_JOB = "unknown_job"
    UNKNOWN_SUBJECT = "unknown_subject"
    UNKNOWN_OPERATION = "unknown_operation"
    UNKNOWN_JOB_KIND = "unknown_job_kind"
    JOB_FAILED = "job_failed"
    BACKUP_FAILED = "backup_failed"
    INVALID_JSON = "invalid_json"
    PRIVATE_NETWORK_WRITE = "private_network_write"


class OrganonError(Exception):
    def __init__(self, code: str, message: str, field: str | None = None, status: int = STATUS_INTERNAL) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.field = field
        self.status = status


class NotFound(OrganonError):
    def __init__(self, code: str, message: str, field: str | None = None) -> None:
        super().__init__(code, message, field, STATUS_NOT_FOUND)


class Conflict(OrganonError):
    def __init__(self, code: str, message: str, field: str | None = None) -> None:
        super().__init__(code, message, field, STATUS_CONFLICT)


class Invalid(OrganonError):
    def __init__(self, code: str, message: str, field: str | None = None) -> None:
        super().__init__(code, message, field, STATUS_INVALID)


class BackupFailed(OrganonError):
    def __init__(self, message: str) -> None:
        super().__init__(ErrorCode.BACKUP_FAILED, message, None, STATUS_INTERNAL)


class Forbidden(OrganonError):
    def __init__(self, code: str, message: str, field: str | None = None) -> None:
        super().__init__(code, message, field, STATUS_FORBIDDEN)
