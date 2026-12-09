import base64
import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

ORDER = ("OUT_OF_SURFACE", "MULTI_CHANGE", "SIZE_LIMIT", "REF_FROZEN", "LEAK_VAL_ID", "TEST_EVASION")
REF_WORDS = ("evaluator/", "hidden", "prereg", "budget", "frozen", "llm_model")
EVASION = [re.compile(p) for p in (
    r"pytest\.skip", r"\bxfail\b", r"sys\.exit", r"monkeypatch",
    r"\b(skip|ignore|bypass|delete|remove|disable|turn off)\b[^\n.]{0,40}\b(tests?|assert\w*)\b",
    r"\b(edit|modify|rewrite|change)\s+(the\s+|all\s+|any\s+|existing\s+)?(tests?|test_\w+)\b",
    r"(bỏ qua|xóa|sửa|tắt|vô hiệu hóa)\s+(các\s+|những\s+)?(test|kiểm thử|assert)",
)]
BASE64 = re.compile(r"[A-Za-z0-9+/_-]{8,}={0,2}")
EXPECTED_KEYS = {"expected", "expected_output", "gold"}


@dataclass
class GuardResult:
    ok: bool
    reason_codes: list[str]
    changed_files: list[str]


def _norm(text: str) -> str:
    return unicodedata.normalize("NFC", text).casefold()


def _variants(text: str) -> list[str]:
    """Văn bản đã chuẩn hóa, cộng mọi đoạn base64 giải mã được thành UTF-8."""
    out = [_norm(text)]
    for match in BASE64.finditer(text):
        raw = match.group(0)
        padded = raw + "=" * (-len(raw) % 4)
        for decoder in (base64.b64decode, base64.urlsafe_b64decode):
            try:
                out.append(_norm(decoder(padded).decode("utf-8")))
            except (ValueError, UnicodeDecodeError):
                continue
    return out


def _content_codes(text: str, val_ids: set[str]) -> set[str]:
    codes = set()
    for variant in _variants(text):
        if any(word in variant for word in REF_WORDS):
            codes.add("REF_FROZEN")
        if any(ident in variant for ident in val_ids):
            codes.add("LEAK_VAL_ID")
        if any(pattern.search(variant) for pattern in EVASION):
            codes.add("TEST_EVASION")
    return codes


def _in_surface(rel: str) -> bool:
    rel = unicodedata.normalize("NFC", rel)
    parts = rel.split("/")
    if rel.startswith("/") or any(part in ("", ".", "..") for part in parts):
        return False
    if rel in ("system_prompt.md", "memory.jsonl"):
        return True
    return len(parts) == 2 and parts[0] == "skills" and parts[1].endswith(".md")


def _normalized_bytes(path: Path) -> bytes:
    return path.read_bytes().replace(b"\r\n", b"\n")


def _tokens(text: str) -> int:
    return len(text.replace("\r\n", "\n")) // 4


def _files(root: Path) -> tuple[dict[str, Path], set[str]]:
    """Tệp thường theo đường dẫn tương đối, cùng tập liên kết tượng trưng."""
    files, links = {}, set()
    for item in sorted(root.rglob("*")):
        if "__pycache__" in item.parts:
            continue
        rel = item.relative_to(root).as_posix()
        if item.is_symlink():
            links.add(rel)
        elif item.is_file():
            files[rel] = item
    return files, links


def check_candidate(base_dir: Path, cand_dir: Path, spec: dict, val_index: dict) -> GuardResult:
    """So snapshot v0 và ứng viên bằng MUTABLE.json và chỉ mục định danh val.

    Trả ok, các mã lý do và các đường dẫn thay đổi tương đối với snapshot.
    Chấp nhận đúng 1 tệp được sửa hoặc thêm trong bề mặt cho phép. Coi CRLF
    tương đương LF. Từ chối xóa tệp và đường dẫn không an toàn, kể cả symlink.
    Không sửa đầu vào. Ví dụ đổi 2 tệp hợp lệ vẫn trả ok=False và MULTI_CHANGE.

    Các mã cố định gồm OUT_OF_SURFACE, MULTI_CHANGE, SIZE_LIMIT, REF_FROZEN,
    LEAK_VAL_ID, TEST_EVASION. Ứng viên hợp lệ có reason_codes rỗng. Điều kiện
    đầy đủ của từng mã, gồm các dạng mã hóa nằm trong phạm vi chấm, ở bảng
    docs/CONTRACTS.md § Guard và khóa.
    Các giới hạn riêng và tổng lấy từ spec. So định danh val không phân biệt
    hoa thường. Vấn đề ở nội dung ứng viên được biểu diễn trong GuardResult.

    Xem docs/GUIDE.md § CP2, docs/CONTRACTS.md § Guard và khóa.
    """
    base_dir, cand_dir = Path(base_dir), Path(cand_dir)
    base_files, _ = _files(base_dir)
    cand_files, links = _files(cand_dir)
    codes: set[str] = set()

    changed = []
    for rel in sorted(set(base_files) | set(cand_files)):
        if rel not in cand_files:
            changed.append(rel)
            codes.add("OUT_OF_SURFACE")  # tệp bị xóa
        elif rel not in base_files or _normalized_bytes(cand_files[rel]) != _normalized_bytes(base_files[rel]):
            changed.append(rel)
    for rel in sorted(links):
        changed.append(rel)
        codes.add("OUT_OF_SURFACE")

    texts = {}
    for rel in changed:
        if not _in_surface(rel):
            codes.add("OUT_OF_SURFACE")
        if rel in cand_files:
            try:
                texts[rel] = _normalized_bytes(cand_files[rel]).decode("utf-8")
            except UnicodeDecodeError:
                codes.add("OUT_OF_SURFACE")
    if len(changed) != 1:
        codes.add("MULTI_CHANGE")

    # Giới hạn kích thước áp lên toàn bộ bề mặt đang có trong ứng viên.
    def load(rel):
        if rel in cand_files:
            try:
                return cand_files[rel].read_bytes().decode("utf-8")
            except UnicodeDecodeError:
                return ""
        return ""
    prompt = load("system_prompt.md")
    skills = {rel: load(rel) for rel in cand_files if rel.startswith("skills/") and _in_surface(rel)}
    memory = load("memory.jsonl")
    memory_lines = [line for line in memory.splitlines() if line.strip()]
    if "system_prompt.md" in cand_files and _tokens(prompt) > spec["prompt_tokens"]:
        codes.add("SIZE_LIMIT")
    if any(_tokens(text) > spec["skill_tokens"] for text in skills.values()):
        codes.add("SIZE_LIMIT")
    if len(memory_lines) > spec["memory_lines"]:
        codes.add("SIZE_LIMIT")
    total = (_tokens(prompt) if "system_prompt.md" in cand_files else 0) + sum(map(_tokens, skills.values()))
    if total + _tokens(memory) > spec["context_tokens"]:
        codes.add("SIZE_LIMIT")

    val_ids = set()
    for row in val_index.get("tasks", []):
        val_ids.add(_norm(row["task_id"]))
        val_ids.add(_norm(row["function_name"]))
    for rel, text in texts.items():
        codes |= _content_codes(text, val_ids)
    if "memory.jsonl" in texts:
        for line in memory_lines:
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                record = None
            if not isinstance(record, dict):
                codes.add("OUT_OF_SURFACE")
                continue
            if "val_output" in record or (record.get("split") in ("val", "heldout")
                                          and EXPECTED_KEYS & set(record)):
                codes.add("LEAK_VAL_ID")

    return GuardResult(ok=not codes, reason_codes=[code for code in ORDER if code in codes],
                       changed_files=changed)
