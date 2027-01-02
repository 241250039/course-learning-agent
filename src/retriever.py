"""成员 B：读取课程资料，切分文本，建立字符级 TF-IDF 索引并保留来源。

默认检索 ``data/samples`` 下的 Markdown、TXT 和可提取文字的 PDF。
也可以把课程 PDF 放在不提交到 Git 的 ``data/private`` 中，并通过环境变量
``COURSE_DATA_DIR`` 指向它；或者直接向 ``build_index`` 传入目录。

检索结果的每个片段都包含 ``text``、``source``、``page``、``chunk_id`` 和
``score`` 五个字段，其中 PDF 页码从 1 开始，Markdown/TXT 的 ``page`` 为
``None``。
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import re
import threading
from pathlib import Path
from typing import Iterable

from sklearn.feature_extraction.text import TfidfVectorizer

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATA_DIR = PROJECT_ROOT / "data" / "samples"
SUPPORTED_SUFFIXES = {".md", ".txt", ".pdf"}

DEFAULT_CHUNK_SIZE = 500
DEFAULT_CHUNK_OVERLAP = 80
MAX_TOP_K = 10
_OVERLAP_SNAP_WINDOW = 120

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_INLINE_SPACE_RE = re.compile(r"[ \t]+")
_BLANK_LINES_RE = re.compile(r"\n{3,}")
_SENTENCE_END = "。！？；.!?;"


def _normalize_text(text: str) -> str:
    """统一换行与空白，去掉控制字符，避免 PDF 抽取结果污染索引。"""
    if not isinstance(text, str):
        raise TypeError("text 必须是字符串")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\u00a0", " ").replace("\u3000", " ")
    text = _CONTROL_CHARS_RE.sub("", text)
    text = _INLINE_SPACE_RE.sub(" ", text)
    lines = [line.strip() for line in text.splitlines()]
    text = "\n".join(lines)
    return _BLANK_LINES_RE.sub("\n\n", text).strip()


def _validate_chunk_options(chunk_size: int, overlap: int) -> None:
    if type(chunk_size) is not int or chunk_size <= 0:
        raise ValueError("chunk_size 必须是正整数")
    if type(overlap) is not int or overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap 必须是小于 chunk_size 的非负整数")


def split_text(
    text: str,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> list[str]:
    """按字符数切分文本，优先在句末或换行处断开，并保留指定重叠。

    参数按字符而不是 token 计数，以适配中文资料和没有分词依赖的轻量实现。
    """
    _validate_chunk_options(chunk_size, overlap)
    text = _normalize_text(text)
    if not text:
        return []

    chunks: list[str] = []
    length = len(text)
    start = 0

    while start < length:
        hard_end = min(start + chunk_size, length)
        end = hard_end

        if hard_end < length:
            # 尽量不把句子切断，同时避免产生远小于 chunk_size 的碎片。
            floor = start + max(1, int(chunk_size * 0.6))
            newline_fallback: int | None = None
            for index in range(hard_end, floor, -1):
                char = text[index - 1]
                if char in _SENTENCE_END:
                    end = index
                    break
                if char == "\n" and newline_fallback is None:
                    newline_fallback = index
            else:
                if newline_fallback is not None:
                    end = newline_fallback

        piece = text[start:end].strip()
        if piece:
            chunks.append(piece)

        if end >= length:
            break

        target = max(start + 1, end - overlap)
        next_start = target
        if overlap > 0:
            # 重叠区如果从一个词中间开始，展示和引用都不够清晰；在不显著
            # 扩大重叠范围的前提下，向前回退到最近的句末或换行处。
            window_start = max(start + 1, target - _OVERLAP_SNAP_WINDOW)
            for index in range(target, window_start - 1, -1):
                marker = text[index - 1] if index > 0 else ""
                if marker in _SENTENCE_END or marker == "\n":
                    next_start = index
                    break
        while next_start < end and text[next_start].isspace():
            next_start += 1
        start = max(start + 1, next_start)

    return chunks


def _iter_source_paths(root: Path) -> list[Path]:
    paths: list[Path] = []
    for path in root.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in SUPPORTED_SUFFIXES:
            continue
        relative = path.relative_to(root)
        if any(part.startswith(".") for part in relative.parts):
            continue
        paths.append(path)
    return sorted(paths, key=lambda item: item.relative_to(root).as_posix().lower())


def _resolve_data_dir(data_dir: str | Path | None = None) -> Path:
    if data_dir is None or (isinstance(data_dir, str) and not data_dir.strip()):
        configured = os.getenv("COURSE_DATA_DIR", "").strip()
        path = Path(configured).expanduser() if configured else DEFAULT_DATA_DIR
    else:
        path = Path(data_dir).expanduser()
    path = path.resolve()
    if not path.is_dir():
        raise FileNotFoundError(f"资料目录不存在或不是目录：{path}")
    return path


def _read_text_file(path: Path) -> str:
    try:
        raw = path.read_bytes()
    except OSError as exc:
        logger.warning("跳过无法读取的文本文件 %s：%s", path, exc)
        return ""
    for encoding in ("utf-8-sig", "gb18030"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _read_pdf_pages(path: Path) -> list[tuple[int, str]]:
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise RuntimeError("读取 PDF 需要安装 pypdf，请先执行 pip install -r requirements.txt") from exc

    try:
        reader = PdfReader(str(path))
        if reader.is_encrypted:
            try:
                decrypted = reader.decrypt("")
            except Exception:
                decrypted = 0
            if not decrypted:
                logger.warning("跳过已加密的 PDF：%s", path)
                return []
        pages = list(reader.pages)
    except Exception as exc:
        logger.warning("跳过无法读取的 PDF %s：%s", path, exc)
        return []

    result: list[tuple[int, str]] = []
    for page_number, page in enumerate(pages, 1):
        try:
            text = page.extract_text() or ""
        except Exception as exc:
            logger.warning("PDF %s 第 %s 页提取失败：%s", path, page_number, exc)
            continue
        text = _normalize_text(text)
        if text:
            result.append((page_number, text))
    return result


def load_documents(data_dir: str | Path | None = None) -> list[dict]:
    """读取目录中的资料，返回 ``source``、``page``、``text`` 组成的列表。

    一个 PDF 会按页返回，便于检索结果准确标注页码；文本文件按整篇返回。
    """
    root = _resolve_data_dir(data_dir)
    documents: list[dict] = []

    for path in _iter_source_paths(root):
        source = path.relative_to(root).as_posix()
        if path.suffix.lower() == ".pdf":
            for page_number, text in _read_pdf_pages(path):
                documents.append({"source": source, "page": page_number, "text": text})
        else:
            text = _normalize_text(_read_text_file(path))
            if text:
                documents.append({"source": source, "page": None, "text": text})

    return documents


class RetrievalIndex:
    """保存切分后的片段和字符级 TF-IDF 矩阵，支持局部检索。"""

    def __init__(self, chunks: Iterable[dict]):
        self.chunks = list(chunks)
        self.vectorizer: TfidfVectorizer | None = None
        self.matrix = None
        if not self.chunks:
            return

        self.vectorizer = TfidfVectorizer(
            analyzer="char",
            ngram_range=(1, 2),
            lowercase=True,
            sublinear_tf=True,
        )
        try:
            self.matrix = self.vectorizer.fit_transform([chunk["text"] for chunk in self.chunks])
        except ValueError as exc:
            # 例如所有片段都只有一个字符，无法形成有效的字符 n-gram。
            logger.warning("无法建立 TF-IDF 索引：%s", exc)
            self.vectorizer = None
            self.matrix = None

    @property
    def num_sources(self) -> int:
        return len({chunk["source"] for chunk in self.chunks})

    def search(self, query: str, top_k: int = 3) -> list[dict]:
        """返回与查询最相关且得分大于 0 的片段。"""
        if not isinstance(query, str) or not query.strip():
            raise ValueError("query 必须是非空字符串")
        if type(top_k) is not int or not 1 <= top_k <= MAX_TOP_K:
            raise ValueError(f"top_k 必须是 1 到 {MAX_TOP_K} 的整数")

        if self.vectorizer is None or self.matrix is None or not self.chunks:
            return []

        query_vector = self.vectorizer.transform([_normalize_text(query)])
        scores = (self.matrix @ query_vector.T).toarray().ravel()
        ranked = sorted(range(len(self.chunks)), key=lambda index: (-float(scores[index]), index))

        hits: list[dict] = []
        for index in ranked:
            score = float(scores[index])
            if score <= 0:
                break
            chunk = self.chunks[index]
            hits.append(
                {
                    "text": chunk["text"],
                    "source": chunk["source"],
                    "page": chunk["page"],
                    "chunk_id": chunk["chunk_id"],
                    "score": round(score, 6),
                }
            )
            if len(hits) >= top_k:
                break

        return hits


def build_index(
    data_dir: str | Path | None = None,
    *,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> RetrievalIndex:
    """读取资料、切分并建立新的检索索引。"""
    _validate_chunk_options(chunk_size, overlap)
    root = _resolve_data_dir(data_dir)
    documents = load_documents(root)

    chunks: list[dict] = []
    for document in documents:
        for number, text in enumerate(split_text(document["text"], chunk_size, overlap), 1):
            if document["page"] is None:
                chunk_id = f"{document['source']}#chunk-{number}"
            else:
                chunk_id = f"{document['source']}#page-{document['page']}-chunk-{number}"
            chunks.append(
                {
                    "text": text,
                    "source": document["source"],
                    "page": document["page"],
                    "chunk_id": chunk_id,
                }
            )

    return RetrievalIndex(chunks)


_INDEX_CACHE: dict[Path, tuple[tuple[tuple[str, int, int], ...], RetrievalIndex]] = {}
_CACHE_LOCK = threading.Lock()


def _file_signature(root: Path) -> tuple[tuple[str, int, int], ...]:
    signature: list[tuple[str, int, int]] = []
    for path in _iter_source_paths(root):
        try:
            stat = path.stat()
        except OSError:
            continue
        signature.append((path.relative_to(root).as_posix(), stat.st_mtime_ns, stat.st_size))
    return tuple(signature)


def _get_cached_index(root: Path) -> RetrievalIndex:
    signature = _file_signature(root)
    with _CACHE_LOCK:
        cached = _INDEX_CACHE.get(root)
        if cached is not None and cached[0] == signature:
            return cached[1]

    index = build_index(root)
    with _CACHE_LOCK:
        _INDEX_CACHE[root] = (signature, index)
    return index


def clear_index_cache() -> None:
    """清空进程内缓存；测试或替换资料后可以调用。"""
    with _CACHE_LOCK:
        _INDEX_CACHE.clear()


def search_materials(
    query: str,
    top_k: int = 3,
    *,
    data_dir: str | Path | None = None,
) -> list[dict]:
    """检索课程资料，返回带来源、页码、片段编号和得分的列表。

    这是 Agent 的直接入口。资料文件增删改后，下次调用会按文件签名自动
    重建索引；不需要重启进程。
    """
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query 必须是非空字符串")
    if type(top_k) is not int or not 1 <= top_k <= MAX_TOP_K:
        raise ValueError(f"top_k 必须是 1 到 {MAX_TOP_K} 的整数")

    return _get_cached_index(_resolve_data_dir(data_dir)).search(query, top_k)


def _main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="建立并查询课程资料检索索引")
    parser.add_argument("--data-dir", default=None, help="资料目录；默认 data/samples 或 COURSE_DATA_DIR")
    parser.add_argument("--query", default=None, help="要检索的问题")
    parser.add_argument("--top-k", type=int, default=3, help="返回片段数（1-10）")
    parser.add_argument("--chunk-size", type=int, default=DEFAULT_CHUNK_SIZE)
    parser.add_argument("--overlap", type=int, default=DEFAULT_CHUNK_OVERLAP)
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.WARNING)
    index = build_index(args.data_dir, chunk_size=args.chunk_size, overlap=args.overlap)
    print(f"已索引 {index.num_sources} 个来源，共 {len(index.chunks)} 个片段。")

    if args.query:
        hits = index.search(args.query, args.top_k)
        print(json.dumps(hits, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
