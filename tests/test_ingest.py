"""PDF 입력 경로 테스트.

extract_text_from_pdf는 경로와 바이너리 스트림 두 가지를 받습니다.
스트림 경로는 업로드 자료를 디스크에 남기지 않기 위한 것이므로,
동작이 깨지면 프라이버시 약속이 함께 깨집니다.
"""

import io

from pypdf import PdfWriter

from quiz_generator import MAX_PAGES, extract_text_from_pdf


def _blank_pdf(pages: int) -> bytes:
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=595, height=842)  # A4 (pt)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def test_accepts_binary_stream():
    text = extract_text_from_pdf(io.BytesIO(_blank_pdf(1)))
    assert isinstance(text, str)


def test_accepts_path(tmp_path):
    pdf = tmp_path / "blank.pdf"
    pdf.write_bytes(_blank_pdf(1))
    assert isinstance(extract_text_from_pdf(str(pdf)), str)


def test_stream_input_writes_nothing_to_disk(tmp_path, monkeypatch):
    """스트림으로 넘긴 PDF가 어떤 경로에도 파일로 남지 않아야 합니다."""
    monkeypatch.chdir(tmp_path)
    extract_text_from_pdf(io.BytesIO(_blank_pdf(2)))
    assert list(tmp_path.iterdir()) == []


def test_respects_max_pages():
    """페이지 상한을 넘겨도 예외 없이 앞부분만 처리해야 합니다."""
    text = extract_text_from_pdf(io.BytesIO(_blank_pdf(MAX_PAGES + 5)))
    assert isinstance(text, str)


class _FakePage:
    def __init__(self, text: str):
        self._text = text

    def extract_text(self) -> str:
        return self._text


class _FakeReader:
    def __init__(self, texts):
        self.pages = [_FakePage(t) for t in texts]


def test_page_markers_and_blank_page_skipping(monkeypatch):
    """페이지 마커 형식과 빈 페이지 건너뛰기 동작을 고정합니다.

    '--- Page N ---'은 현재 모델에게 주는 유일한 페이지 힌트입니다.
    번호는 원본 PDF의 페이지 번호를 따라야 하며, 텍스트가 없는 페이지는
    제외되지만 뒤 페이지의 번호가 당겨지지 않아야 합니다.
    """
    import quiz_generator

    monkeypatch.setattr(
        quiz_generator,
        "PdfReader",
        lambda _source: _FakeReader(["첫 페이지 내용", "", "  ", "네 번째 페이지 내용"]),
    )

    text = extract_text_from_pdf("ignored.pdf")

    assert "--- Page 1 ---" in text
    assert "--- Page 2 ---" not in text  # 빈 페이지는 제외
    assert "--- Page 4 ---" in text      # 번호는 당겨지지 않음
    assert "첫 페이지 내용" in text
    assert "네 번째 페이지 내용" in text


def test_max_pages_cutoff_is_applied(monkeypatch):
    """max_pages를 넘는 페이지는 결과에 포함되지 않아야 합니다."""
    import quiz_generator

    monkeypatch.setattr(
        quiz_generator,
        "PdfReader",
        lambda _source: _FakeReader([f"내용 {i}" for i in range(1, 6)]),
    )

    text = extract_text_from_pdf("ignored.pdf", max_pages=3)

    assert "--- Page 3 ---" in text
    assert "--- Page 4 ---" not in text
    assert "내용 4" not in text
