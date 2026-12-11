"""命令行入口。

    python -m src.cli --amount 5000 --margin 0.25
    python -m src.cli --amount 5000 --margin 0.25 --outsourced --pattern check
    python -m src.cli --amount 5000 --duty 0.12 --discounts 0,0.03,0.05,0.08
"""

from __future__ import annotations

import argparse

from .quote import Bom, QuoteInput, cost_breakdown, format_table, quote_price, sensitivity


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="garment-quote-calculator")
    p.add_argument("--usage", type=float, default=1.6, help="单件面料用量（米）")
    p.add_argument("--fabric-price", type=float, default=22.0, help="面料单价（元/米）")
    p.add_argument("--pattern", default="plain",
                   choices=["plain", "check", "stripe", "print"],
                   help="面料花型，影响排料损耗")
    p.add_argument("--labor", type=float, default=18.0, help="单件加工费（元）")
    p.add_argument("--outsourced", action="store_true", help="是否外发加工")
    p.add_argument("--accessories", type=float, default=6.5, help="辅料合计（元）")
    p.add_argument("--amount", type=int, default=3000, help="订单数量（件）")
    p.add_argument("--freight", type=float, default=0.0, help="整单物流费用（元）")
    p.add_argument("--duty", type=float, default=0.0, help="目的国关税税率")
    p.add_argument("--fx", type=float, default=7.10, help="汇率 CNY per USD")
    p.add_argument("--margin", type=float, default=0.25, help="目标毛利率")
    p.add_argument("--discounts", default="0,0.03,0.05,0.08",
                   help="要试算的折扣档位，逗号分隔")
    args = p.parse_args(argv)

    bom = Bom(
        fabric_usage_m=args.usage,
        fabric_price_per_m=args.fabric_price,
        pattern=args.pattern,
        accessories={"辅料合计": args.accessories},
        labor_per_piece=args.labor,
        outsourced=args.outsourced,
    )
    inp = QuoteInput(
        bom=bom,
        quantity=args.amount,
        freight_per_shipment=args.freight,
        duty_rate=args.duty,
        exchange_rate=args.fx,
        target_margin=args.margin,
    )

    cost = cost_breakdown(inp)
    print("单件成本（CNY）")
    print(format_table(
        [{"项目": k, "金额": f"{v:.2f}"} for k, v in cost.items()],
        ["项目", "金额"],
    ))

    q = quote_price(inp)
    print("\n报价")
    print(format_table(
        [
            {"指标": "单件成本", "值": f"{q['unit_cost_cny']:.2f} CNY"},
            {"指标": "FOB 报价", "值": f"{q['fob_cny']:.2f} CNY / {q['fob_usd']:.2f} USD"},
            {"指标": "其中关税", "值": f"{q['duty_cny']:.2f} CNY"},
            {"指标": "单件毛利", "值": f"{q['profit_cny']:.2f} CNY"},
            {"指标": "整单金额", "值": f"{q['order_amount_usd']:.2f} USD"},
        ],
        ["指标", "值"],
    ))

    discounts = [float(x) for x in args.discounts.split(",") if x.strip()]
    print(f"\n折扣敏感度（客户压价时，底线在哪）")
    print(format_table(sensitivity(inp, discounts),
                       ["折扣", "报价_CNY", "报价_USD", "实际毛利率", "是否需审批"]))
    print("\n注：毛利率低于 15% 需业务负责人签字（见公司报价审批制度）。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
