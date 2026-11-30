"""文本归一化与 evidence 子串校验工具。"""
from __future__ import annotations

import re
import unicodedata
from typing import List

# 需要剥离的格式字符（零宽空格、BOM、软连字符等）
_IGNORABLE = {
    "\u200b", "\u200c", "\u200d", "\u2060", "\ufeff", "\u00ad",
    "\u202a", "\u202b", "\u202c", "\u202d", "\u202e",
}
_WS = re.compile(r"\s+")


def normalize(text: str) -> str:
    """NFKC 归一 + 去除格式字符 + 压缩空白为单个空格 + 去首尾空格。"""
    if text is None:
        return ""
    s = unicodedata.normalize("NFKC", str(text))
    s = "".join(ch for ch in s if ch not in _IGNORABLE)
    s = _WS.sub(" ", s)
    return s.strip()


def is_evidence_ok(snippet: str, source: str) -> bool:
    """片段在归一并大小写折叠后是否为源文本的子串。空片段视为不合规。"""
    sn = normalize(snippet).casefold()
    if not sn:
        return False
    return sn in normalize(source).casefold()


def evidence_list_ok(snippets: List[str], source: str) -> bool:
    """多片段 evidence：非空列表，且每个片段都是源文本子串。"""
    if not snippets:
        return False
    return all(is_evidence_ok(s, source) for s in snippets)

