"""服装外贸报价成本模型。

这段代码的目的不是"算对数"，而是把报价时的**口径**显式写下来：
损耗按品类分档、外发要加管理费、关税会反过来抬高售价（循环依赖）。
口径一旦写进代码，新人问"为什么这单毛利只有 8%"就有地方可查。
"""

from __future__ import annotations

from dataclasses import dataclass, field

# 排料损耗：常规款 8%，格纹/条纹/印花对花 15%（来自实际排料经验，不是拍脑袋）
WASTAGE = {"plain": 0.08, "check": 0.15, "stripe": 0.15, "print": 0.15}

# 外发加工的额外管理费，按加工费比例计
OUTSOURCE_MGMT = 0.12


@dataclass
class Bom:
    """一件衣服的物料清单。"""

    fabric_usage_m: float
    fabric_price_per_m: float
    pattern: str = "plain"
    accessories: dict[str, float] = field(default_factory=dict)  # 名称 -> 单件金额
    labor_per_piece: float = 18.0
    outsourced: bool = False
    packaging: float = 1.5
    inspection: float = 0.8


@dataclass
class QuoteInput:
    bom: Bom
    quantity: int
    freight_per_shipment: float = 0.0
    duty_rate: float = 0.0          # 目的国关税，按报关价比例
    exchange_rate: float = 7.10     # CNY per USD
    target_margin: float = 0.25


def cost_breakdown(inp: QuoteInput) -> dict[str, float]:
    """单件成本明细（人民币）。"""
    b = inp.bom
    fabric = b.fabric_usage_m * b.fabric_price_per_m * (1 + WASTAGE[b.pattern])
    accessories = sum(b.accessories.values())
    labor = b.labor_per_piece * (1 + OUTSOURCE_MGMT if b.outsourced else 1.0)
    freight = inp.freight_per_shipment / max(inp.quantity, 1)
    items = {
        "面料": round(fabric, 2),
        "辅料": round(accessories, 2),
        "加工费": round(labor, 2),
        "包装": round(b.packaging, 2),
        "检测": round(b.inspection, 2),
        "物流": round(freight, 2),
    }
    items["合计"] = round(sum(items.values()), 2)
    return items


def quote_price(inp: QuoteInput) -> dict[str, float]:
    """由目标毛利率反推报价。

    关税按报价比例计，所以不能直接加进成本 —— 否则会把关税算漏。
    正确的推导：
        price = (cost + price * duty) / (1 - margin)
        => price * (1 - margin - duty) = cost
        => price = cost / (1 - margin - duty)
    """
    cost = cost_breakdown(inp)["合计"]
    denom = 1 - inp.target_margin - inp.duty_rate
    if denom <= 0:
        raise ValueError(
            f"目标毛利率 {inp.target_margin:.0%} 与关税 {inp.duty_rate:.0%} 之和已达 100%，无解"
        )
    fob_cny = cost / denom
    return {
        "unit_cost_cny": cost,
        "fob_cny": round(fob_cny, 2),
        "fob_usd": round(fob_cny / inp.exchange_rate, 2),
        "duty_cny": round(fob_cny * inp.duty_rate, 2),
        "profit_cny": round(fob_cny * inp.target_margin, 2),
        "order_amount_usd": round(fob_cny / inp.exchange_rate * inp.quantity, 2),
    }


def margin_at(inp: QuoteInput, fob_cny: float) -> float:
    """给定报价，回算实际毛利率 —— 客户压价时第一个该算的数。"""
    cost = cost_breakdown(inp)["合计"]
    if fob_cny <= 0:
        return 0.0
    duty = fob_cny * inp.duty_rate
    return (fob_cny - cost - duty) / fob_cny


def sensitivity(inp: QuoteInput, discounts: list[float]) -> list[dict]:
    """客户要求折扣时，毛利率掉到多少。

    报价不是谈成了才看毛利，是**谈的时候就要知道底线在哪**。
    """
    base = quote_price(inp)["fob_cny"]
    rows = []
    for d in discounts:
        price = base * (1 - d)
        m = margin_at(inp, price)
        rows.append(
            {
                "折扣": f"{d:.0%}",
                "报价_CNY": f"{price:.2f}",
                "报价_USD": f"{price / inp.exchange_rate:.2f}",
                "实际毛利率": f"{m:.1%}",
                "是否需审批": "是" if m < 0.15 else "否",
            }
        )
    return rows


def format_table(rows: list[dict], headers: list[str]) -> str:
    widths = []
    for h in headers:
        w = max(_w(str(r.get(h, ""))) for r in rows + [{h: h}])
        widths.append(w + 2)
    line = "".join(_pad(h, w) for h, w in zip(headers, widths))
    out = [line, "-" * sum(widths)]
    for r in rows:
        out.append("".join(_pad(str(r.get(h, "")), w) for h, w in zip(headers, widths)))
    return "\n".join(out)


def _w(text: str) -> int:
    return sum(2 if ord(c) > 0x2E80 else 1 for c in text)


def _pad(text: str, width: int) -> str:
    return text + " " * max(0, width - _w(text))
