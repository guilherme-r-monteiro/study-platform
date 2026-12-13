from dataclasses import dataclass
from enum import StrEnum

STATUS_FORBIDDEN = 403
STATUS_NOT_FOUND = 404
STATUS_CONFLICT = 409
STATUS_INVALID = 422
STATUS_BAD_GATEWAY = 502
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
    UNKNOWN_SOURCE = "unknown_source"
    UNKNOWN_MEDIA = "unknown_media"
    ONE_OF_URL_OR_FILE = "one_of_url_or_file"
    UNSUPPORTED_URL = "unsupported_url"
    FILE_NOT_FOUND = "file_not_found"
    DOWNLOAD_FAILED = "download_failed"
    INVALID_CURSOR = "invalid_cursor"
    DUPLICATE = "duplicate"
    WORKER_TIMEOUT = "worker_timeout"
    WORKER_EXITED = "worker_exited"
    WORKER_BAD_REPLY = "worker_bad_reply"
    PLUGIN_RESULT_INVALID = "plugin_result_invalid"
    UNKNOWN_PLUGIN = "unknown_plugin"
    UNKNOWN_PATH = "unknown_path"
    PLUGIN_NOT_CONFIRMED = "plugin_not_confirmed"
    PLUGIN_CHECK_FAILED = "plugin_check_failed"
    CONFIRMATION_REQUIRED_FROM_WEB = "confirmation_required_from_web"
    VERSION_CONFLICT = "version_conflict"
    SCHEMA_VIOLATION = "schema_violation"
    UNKNOWN_UNIT = "unknown_unit"
    UNKNOWN_PASSAGE = "unknown_passage"
    NO_INGESTOR_FOR_TYPE = "no_ingestor_for_type"
    INVALID_EDIT = "invalid_edit"
    INGEST_FAILED = "ingest_failed"
    NOT_LEAF_UNIT = "not_leaf_unit"
    UNKNOWN_ITEM = "unknown_item"
    ITEM_TYPE_NOT_ENABLED = "item_type_not_enabled"
    UNIT_NOT_IN_PATH = "unit_not_in_path"
    UNKNOWN_SCHEMA_VERSION = "unknown_schema_version"
    ORIGIN_NOT_ALLOWED = "origin_not_allowed"
    UNKNOWN_PLUGIN_FILE = "unknown_plugin_file"
    UNKNOWN_PLUGIN_FOLDER = "unknown_plugin_folder"
    MEDIA_DOWNLOAD_FAILED = "media_download_failed"
    MODEL_CHECK_FAILED = "model_check_failed"
    CITATION_MISMATCH = "citation_mismatch"
    CITATION_OUTSIDE_UNIT = "citation_outside_unit"
    UNKNOWN_CARD = "unknown_card"
    NOT_MEDIA_UNIT = "not_media_unit"
    UNKNOWN_SESSION = "unknown_session"
    ITEM_NOT_IN_SESSION = "item_not_in_session"
    ANSWER_AFTER_SUBMIT = "answer_after_submit"
    RERANKER_NOT_INSTALLED = "reranker_not_installed"
    MODEL_NOT_INSTALLED = "model_not_installed"
    UNREADABLE_FILE = "unreadable_file"
    EXTRA_NOT_INSTALLED = "extra_not_installed"
    CONFIDENCE_REQUIRED = "confidence_required"
    UNKNOWN_FLAG = "unknown_flag"
    FLAG_ALREADY_HANDLED = "flag_already_handled"
    UNKNOWN_RECALL = "unknown_recall"
    RECALL_FINISHED = "recall_finished"
    DUPLICATE_INDEX = "duplicate_index"
    UNKNOWN_INDEX = "unknown_index"
    NO_IDEA_UNITS = "no_idea_units"
    ALREADY_STARTED = "already_started"
    UNSUPPORTED_MEDIA_TYPE = "unsupported_media_type"
    FILE_TOO_LARGE = "file_too_large"
    VOICE_NOT_AVAILABLE = "voice_not_available"
    UNKNOWN_NARRATION = "unknown_narration"
    UNKNOWN_INPUT = "unknown_input"
    LEGACY_UNAVAILABLE = "legacy_unavailable"
    REAL_DATABASE_REFUSED = "real_database_refused"
    UNKNOWN_GROUP = "unknown_group"
    GROUP_ALREADY_COPIED = "group_already_copied"
    GROUP_OUT_OF_ORDER = "group_out_of_order"
    GROUP_NOT_COPIED = "group_not_copied"
    UNDO_NOT_ALLOWED = "undo_not_allowed"


@dataclass(frozen=True)
class ErrorEntry:
    field: str | None
    code: str
    message: str


class OrganonError(Exception):
    def __init__(
        self,
        code: str,
        message: str,
        field: str | None = None,
        status: int = STATUS_INTERNAL,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.field = field
        self.status = status

    def entries(self) -> list[ErrorEntry]:
        return [ErrorEntry(self.field, self.code, self.message)]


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


class LegacyUnavailable(OrganonError):
    def __init__(self, message: str) -> None:
        super().__init__(ErrorCode.LEGACY_UNAVAILABLE, message, None, STATUS_BAD_GATEWAY)


class DownloadFailed(OrganonError):
    def __init__(self, message: str) -> None:
        super().__init__(ErrorCode.DOWNLOAD_FAILED, message, None, STATUS_BAD_GATEWAY)


class MediaDownloadFailed(Invalid):
    def __init__(self, message: str) -> None:
        super().__init__(ErrorCode.MEDIA_DOWNLOAD_FAILED, message)
        self.status = STATUS_BAD_GATEWAY


class PluginCheckFailed(Invalid):
    def __init__(self, failed: list[tuple[str, str]]) -> None:
        super().__init__(
            ErrorCode.PLUGIN_CHECK_FAILED, "the plugin did not pass its checks"
        )
        self._failed = failed

    def entries(self) -> list[ErrorEntry]:
        return [
            ErrorEntry(check_id, self.code, message)
            for check_id, message in self._failed
        ]


class CitationsRejected(Invalid):
    def __init__(self, failed: list[ErrorEntry]) -> None:
        super().__init__(ErrorCode.CITATION_MISMATCH, "a citation did not pass its check")
        self._failed = failed

    def entries(self) -> list[ErrorEntry]:
        return list(self._failed)
