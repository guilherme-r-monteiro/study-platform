import pytest

from organon.corpus.intake import check_one_of_url_or_file, choose_extension
from organon.corpus.models import AddSourceIn, SourceType
from organon.errors import ErrorCode, OrganonError

URL = "https://example.org/a.pdf"
PATH = "/tmp/a.pdf"


def _body(url: str | None, file_path: str | None) -> AddSourceIn:
    return AddSourceIn(
        subject_id="s-00000000",
        url=url,
        file_path=file_path,
        type=SourceType.PDF,
        language="es",
        title="x",
    )


@pytest.mark.parametrize("url, file_path", [(URL, PATH), (None, None)])
def test_exactly_one_of_url_and_file(url: str | None, file_path: str | None) -> None:
    with pytest.raises(OrganonError) as raised:
        check_one_of_url_or_file(_body(url, file_path))
    assert raised.value.code == ErrorCode.ONE_OF_URL_OR_FILE
    assert raised.value.field == "url"
    assert raised.value.status == 422


@pytest.mark.parametrize("url, file_path", [(URL, None), (None, PATH)])
def test_one_target_is_accepted(url: str | None, file_path: str | None) -> None:
    check_one_of_url_or_file(_body(url, file_path))


@pytest.mark.parametrize(
    "name, content_type, expected",
    [
        ("/books/Quijote.PDF", None, "pdf"),
        ("talk.mp3", "audio/mp4", "mp3"),
        ("/download", "application/pdf", "pdf"),
        ("/download", "audio/mpeg; charset=binary", "mp3"),
        ("/download", "audio/mp4", "m4a"),
        ("/download", "video/mp4", "mp4"),
        ("/page", "text/html; charset=utf-8", "html"),
        ("/readme", "text/markdown", "md"),
        ("/readme", "text/plain", "txt"),
        ("/download", "application/octet-stream", "bin"),
        ("/download", None, "bin"),
        ("/archive.", None, "bin"),
        ("noextension", None, "bin"),
    ],
)
def test_extension_choice(name: str, content_type: str | None, expected: str) -> None:
    assert choose_extension(name, content_type) == expected
