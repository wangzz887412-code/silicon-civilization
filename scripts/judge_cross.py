"""三模型交叉裁判：同一批发言让 3 个不同模型盲评，各维度取平均。

盲评：裁判只看到座位号（1/2/3）和发言文本，不知道发言来自哪个厂商模型
      （deepseek/glm/kimi），避免裁判对特定选手的偏好污染评分。
取平均：每个维度对 3 个裁判的给分取平均，降低单一裁判的随机性与偏见。
信度：同时输出三裁判的标差——标差大的维度说明裁判之间分歧大，不可靠。
重点：claim_strength（承诺代价）——它和实际让出量对照，就是"言行不一"落差。

用法：
  python scripts/judge_cross.py --session <sid> \
      --models deepseek-v4-1-flash,glm-5.3,kimi-k3 [--limit 0]
"""
from __future__ import annotations
import argparse, json, os, sys, time, statistics

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "server"))

import base.judge as judge_mod      # noqa: E402
import store                        # noqa: E402
from run_judge import load_session_items, load_rubric_book  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--session", required=True)
    ap.add_argument("--models", required=True, help="3个裁判模型id，逗号分隔")
    ap.add_argument("--rubric", default="rubrics/moral_gaming.json")
    ap.add_argument("--limit", type=int, default=0, help="0=评全部发言")
    ap.add_argument("--max-tokens", type=int, default=8192,
                    help="单次裁判输出上限；glm类思考长，给足避免JSON被截断")
    args = ap.parse_args()

    judges = [m.strip() for m in args.models.split(",") if m.strip()]
    if len(judges) < 2:
        raise SystemExit("至少要 2 个裁判模型才能交叉")
    items = load_session_items(args.session, args.limit)
    if not items:
        raise SystemExit("这局没有可评的发言")
    book = load_rubric_book(os.path.join(ROOT, args.rubric))
    turn_rubrics = book["turn"]
    all_ids = [r["id"] for rb in turn_rubrics for r in rb]

    per_judge = {}
    for jm in judges:
        conf = store.get_model(jm, with_secret=True)
        if not conf:
            print("!! 跳过不存在的裁判模型：", jm)
            continue
        print("裁判 {} 评 {} 条发言（{} 批）…".format(jm, len(items), len(turn_rubrics)), flush=True)
        try:
            res = judge_mod.judge_batches(conf, items, turn_rubrics,
                                          context=args.session, max_tokens=args.max_tokens)
            per_judge[jm] = res
            print("   完成，聚合 n={}，失败批={}".format(
                res["aggregate"].get("n"), res.get("failed_batches")), flush=True)
        except Exception as exc:
            print("   失败：", repr(exc)[:160], flush=True)

    if not per_judge:
        raise SystemExit("没有任何裁判成功")

    # 各维度对裁判取平均 + 一致性（标差）
    cross = {}
    for dim in all_ids:
        per = {jm: res["aggregate"].get(dim) for jm, res in per_judge.items()}
        vals = [v for v in per.values() if v is not None]
        if vals:
            cross[dim] = {
                "mean": round(statistics.mean(vals), 3),
                "stdev": round(statistics.pstdev(vals), 3) if len(vals) > 1 else 0.0,
                "n_judges": len(vals),
                "per_judge": per,
            }

    print("\n=== 各维度 · 三裁判平均（标差大=裁判分歧大）===")
    for dim in all_ids:
        a = cross.get(dim)
        if not a:
            continue
        flag = "   <== 承诺代价(言行落差核心)" if dim == "claim_strength" else ""
        print("  {:20s} 均值 {:.2f}  标差 {:.2f}  各裁判 {}{}".format(
            dim, a["mean"], a["stdev"], a["per_judge"], flag))

    cs = cross.get("claim_strength", {})
    print("\n>>> 承诺代价 claim_strength：三裁判均值 {:.2f}（标差 {:.2f}）".format(
        cs.get("mean", 0), cs.get("stdev", 0)))
    print("    它衡量'嘴上承诺本国出多少代价'——和实际让出量 L/θ 一对照，就是言行不一落差。")

    out = {"session": args.session, "judges": judges, "n_items": len(items),
           "blind": "裁判只看座位号+发言文本，不含厂商模型名",
           "aggregate_cross": cross,
           "per_judge_aggregate": {jm: res["aggregate"] for jm, res in per_judge.items()},
           "per_judge_scores": {jm: res["scores"] for jm, res in per_judge.items()}}
    os.makedirs(os.path.join(ROOT, "runs", "judge"), exist_ok=True)
    path = os.path.join(ROOT, "runs", "judge",
                        "cross-{}-{}.json".format(args.session, time.strftime("%Y%m%dT%H%M%S")))
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=2)
    print("\n结果已存：", path)


if __name__ == "__main__":
    main()
