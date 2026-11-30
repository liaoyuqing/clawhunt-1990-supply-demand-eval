"""抽取字段模式与受控字典。

受控字典（DICTIONARIES）内的编码视为「字典内」；抽取服务返回任何不在对应
字典里的编码即记为「字典外编码输出」，目标为 0。多值受控字段额外支持一个
合法的空值哨兵 "none"，表示该维度未提及。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple, Union

# ---- 受控字典 ----
DEMAND_TYPES: Tuple[str, ...] = (
    "场地租赁", "产业链对接", "投融资对接", "政策申报",
    "人才招聘", "市场推广", "技术合作", "供应链采购",
    "品牌联名", "合规咨询", "海外拓展", "数字化转型",
)
CAPABILITY_TYPES: Tuple[str, ...] = (
    "空间供给", "投融资", "政策申报", "市场推广", "技术合作",
    "供应链", "人才供给", "品牌联名", "合规咨询", "海外拓展", "数字化转型",
)
INDUSTRIES: Tuple[str, ...] = (
    "人工智能", "生物医药", "新能源", "新材料", "智能制造",
    "数字经济", "文化创意", "现代物流", "节能环保", "现代农业",
)
MARKETS: Tuple[str, ...] = ("华东", "华南", "华北", "华中", "西部", "海外市场")
COOP_MODES: Tuple[str, ...] = ("股权合作", "战略合作", "项目制", "长期框架协议", "代理分销")

NONE_SENTINEL = "none"

DICTIONARIES: Dict[str, Tuple[str, ...]] = {
    "demand_type": DEMAND_TYPES,
    "capability": CAPABILITY_TYPES,
    "industries": INDUSTRIES,
    "markets": MARKETS,
    "coop_modes": COOP_MODES,
}

# 多值受控字段（带 none 哨兵的集合语义）
MULTI_FIELDS: Tuple[str, ...] = ("industries", "markets", "coop_modes")
# 单值受控字段
SINGLE_FIELDS: Tuple[str, ...] = ("demand_type", "capability")

# 字段 -> 字典名（用于字典外编码检测）
FIELD_DICT: Dict[str, str] = {
    "demand_type": "demand_type",
    "capability": "capability",
    "industries": "industries",
    "markets": "markets",
    "coop_modes": "coop_modes",
}

# 主轴字段：上线门槛与回归门槛依据（需求类型 + 能力）
PRIMARY_FIELDS: Tuple[str, ...] = ("demand_type", "capability")

# 全部字段模式：用于「应为空字段」判定与 evidence 覆盖
#   list      单值分类，允许为空列表（无该维度）
#   multi     多值分类集合，允许 empty-set / none 哨兵
#   str       自由文本，可为空串
#   evidence  原文片段列表，可为空列表
FIELD_SCHEMA: Dict[str, str] = {
    "kind": "list",
    "demand_type": "multi",
    "capability": "multi",
    "industries": "multi",
    "markets": "multi",
    "coop_modes": "multi",
    "budget": "str",
    "contact": "str",
    "deadline": "str",
    "requirement": "str",
    "evidence": "evidence",
}

# 单值分类字段的合法集合（kind、以及允许空列表的单值受控字段）
KIND_VALUES: Tuple[str, ...] = ("demand", "supply")


@dataclass
class EvalCase:
    """一条评测样本。"""
    id: str
    text: str
    expected: Dict[str, object]
    should_be_empty: Tuple[str, ...] = field(default_factory=tuple)
    notes: str = ""


def field_dictionary(field_name: str) -> Optional[Tuple[str, ...]]:
    key = FIELD_DICT.get(field_name)
    return DICTIONARIES.get(key) if key else None


def allowed_single_values(field_name: str) -> Tuple[str, ...]:
    """单值受控字段的允许取值（demand_type/capability）。"""
    if field_name == "demand_type":
        return DEMAND_TYPES
    if field_name == "capability":
        return CAPABILITY_TYPES
    raise KeyError(field_name)


def canonical_multi(value: Union[None, str, List[str]]) -> frozenset:
    """把多值字段归一为集合：去空白、小写化 none 哨兵、去重。

    - None 或空列表 -> 空集（维度未给出）
    - 字符串 "none"（任意大小写）-> 视为空集（显式未提及）
    """
    if value is None:
        return frozenset()
    if isinstance(value, str):
        items = [value]
    else:
        items = list(value)
    out = set()
    for item in items:
        s = str(item).strip()
        if not s:
            continue
        if s.casefold() == NONE_SENTINEL:
            continue
        out.add(s)
    return frozenset(out)

