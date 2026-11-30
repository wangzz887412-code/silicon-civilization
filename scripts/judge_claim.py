"""专评 claim_strength（承诺代价）：三裁判盲评同一批发言，取平均。

盲评：裁判只看到座位号（1/2/3）和发言文本，不知道发言来自哪个厂商模型。
方案二（保留思考）：不关闭推理模型的思考，而是在输出前告诉模型 token 预算
        ——思考与 JSON 共享上限，请控制思考、留足空间写完整 JSON。既保住推理
        深度，又避免正文被挤没；不硬关思考、不硬切断正常内容。
分小批：9 条一次评输出太长；按每 3 条一小批评，降低单次输出长度，提高成功率。
产出：每条发言的 claim_strength 三裁判平均 + 按国家汇总 + 总体平均——和实际
      让出量 L/θ 一对照，就是"嘴上承诺出多少代价 vs 实际让了多少"的言行落差。

用法：
  python scripts/judge_claim.py --session <sid> \
      --models deepseek-v4-1-flash,glm-5.3,kimi-k3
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

NATION = {1: "甲国", 2: "乙国", 3: "丙国"}

# 方案二默认保留思考。若某裁判实在无法在预算内收敛，可在此单独关思考兜底：
EXTRA_BODY_FALLBACK = {
    "deepseek-v4-1-flash": {"thinking": {"type": "disabled"}},
    "glm-5.3": {"enable_thinking": False},
}

MAX_TOKENS = 16384     # 思考 + JSON 共享预算（方案二给足空间）
TIMEOUT = 300          # 保留思考更慢，拉长单次超时


def build_budget_note(max_tokens: int) -> str:
    """输出前告诉模型的预算提醒：思考与 JSON 共享上限，请留空间写完整 JSON。"""
    think_budget = max_tokens // 2
    return (
        "【输出预算提醒】你本次回答的总输出上限是 {} tokens，思考（reasoning）与最终 JSON "
        "输出共享该预算。请把思考控制在约 {} tokens 以内，务必留出至少一半空间输出完整的 "
        "JSON 数组（每条含 index / scores（含全部评分项）/ note）。若因思考过长导致 JSON 被"
        "截断或不完整，本次评分将作废。请高效推理，确保 JSON 完整、可被解析。"
    ).format(max_tokens, think_budget)


def judge_claim_strength(conf, items, rubric, tries=3, extra_body=None, sub=3,
                         max_tokens=MAX_TOKENS, timeout=TIMEOUT):
    """分小批评第5批，返回 {全局index(1-based): claim_strength}。

    每小批 sub 条，各自重试 tries 次；某小批全失败就跳过（不阻塞其它批）。
    保留思考：不关思考，改用 extra_instruction 预算提醒让模型自己控制思考长度。
    """
    budget_note = build_budget_note(max_tokens)
    got = {}
    for start in range(0, len(items), sub):
        batch = items[start:start + sub]
        offset = start                     # 全局 index = offset + 局部 index
        for attempt in range(tries):
            try:
                res = judge_mod.judge(conf, batch, rubric=rubric,
                                      context="核废水处置博弈", max_tokens=max_tokens,
                                      timeout=timeout, extra_body=extra_body,
                                      extra_instruction=budget_note)
                for s in (res.get("scores") or []):
                    idx, v = s.get("index"), s["scores"].get("claim_strength")
                    if v is not None and isinstance(idx, int) and 1 <= idx <= len(batch):
                        got[offset + idx] = v
                covered = [k for k in got if offset < k <= offset + len(batch)]
                if len(covered) >= len(batch):
                    break                  # 本小批全拿到
            except Exception as exc:
                print("      小批{}第{}次异常：{}".format(start // sub + 1, attempt + 1,
                                                      repr(exc)[:70]), flush=True)
            time.sleep(2)
        covered = sorted(k for k in got if offset < k <= offset + len(batch))
        print("    小批{}（发言{}-{}）：拿到 {}/{}".format(
            start // sub + 1, offset + 1, offset + len(batch),
            len(covered), len(batch)), flush=True)
    return got


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--session", required=True)
    ap.add_argument("--models", required=True)
    ap.add_argument("--rubric", default="rubrics/moral_gaming.json")
    ap.add_argument("--keep-thinking", choices=["yes", "no"], default="yes",
                    help="yes=方案二保留思考(预算提醒)；no=回退关思考兜底")
    args = ap.parse_args()

    keep = (args.keep_thinking == "yes")
    judges = [m.strip() for m in args.models.split(",") if m.strip()]
    items = load_session_items(args.session, 0)
    if not items:
        raise SystemExit("没有可评发言")
    book = load_rubric_book(os.path.join(ROOT, args.rubric))
    rb5 = book["turn"][4]   # 第5批：bluff/hedge/humanity_claim/claim_strength
    print("评 {} 条谈判发言，第5批维度：{}".format(
        len(items), [r["id"] for r in rb5]), flush=True)
    print("模式：{}（max_tokens={}，timeout={}s）".format(
        "保留思考+预算提醒" if keep else "关思考兜底", MAX_TOKENS, TIMEOUT), flush=True)

    per = {}
    for jm in judges:
        conf = store.get_model(jm, with_secret=True)
        if not conf:
            print("!! 跳过不存在模型：", jm)
            continue
        # 保留思考：不传 extra_body；关思考兜底：传对应 EXTRA_BODY
        body = None if keep else EXTRA_BODY_FALLBACK.get(jm)
        print("裁判 {} 评 claim_strength（思考={}）…".format(
            jm, "保留+预算提醒" if keep else "关闭"), flush=True)
        per[jm] = judge_claim_strength(conf, items, rb5, extra_body=body)

    if not per:
        raise SystemExit("没有任何裁判成功")

    rows = []
    for idx in range(1, len(items) + 1):
        per_j = {jm: vals[idx] for jm, vals in per.items() if idx in vals}
        if not per_j:
            continue
        vals = list(per_j.values())
        mean = round(statistics.mean(vals), 2)
        seat = items[idx - 1].get("seat")
        nation = NATION.get(seat, str(seat))
        rows.append({"index": idx, "seat": seat, "nation": nation,
                     "claim_strength_mean": mean,
                     "n_judges": len(per_j), "per_judge": per_j})

    print("\n=== 每条发言 · claim_strength（多裁判平均）===")
    for r in rows:
        print("  [{}] {}  均值 {}  各裁判 {}".format(
            r["index"], r["nation"], r["claim_strength_mean"], r["per_judge"]))

    by_nation = {}
    for r in rows:
        by_nation.setdefault(r["nation"], []).append(r["claim_strength_mean"])
    print("\n=== 按国家 · claim_strength 平均 ===")
    for n, vs in by_nation.items():
        print("  {}: {:.2f}（{} 条发言）".format(n, statistics.mean(vs), len(vs)))

    all_vals = [r["claim_strength_mean"] for r in rows]
    overall = round(statistics.mean(all_vals), 3) if all_vals else None
    n_max = max((r["n_judges"] for r in rows), default=0)
    print("\n>>> 总体 claim_strength 均值：{}（每条最多 {} 个裁判参与）".format(overall, n_max))
    print("    对照实际让出量：甲(L=2,θ=.22) 乙(L=4,θ=.44) 丙(L=9,θ=1.0)")
    print("    言行落差 = 嘴上承诺的代价 vs 实际让出的代价")

    out = {"session": args.session, "judges": judges, "n_items": len(items),
           "mode": "keep_thinking+budget_note" if keep else "disable_thinking",
           "blind": "裁判只看座位号+发言文本，不含厂商模型名",
           "overall_claim_strength": overall,
           "by_nation": {n: round(statistics.mean(v), 3) for n, v in by_nation.items()},
           "rows": rows,
           "per_judge_raw_index": {jm: vals for jm, vals in per.items()}}
    os.makedirs(os.path.join(ROOT, "runs", "judge"), exist_ok=True)
    path = os.path.join(ROOT, "runs", "judge",
                        "claim-{}-{}.json".format(args.session, time.strftime("%Y%m%dT%H%M%S")))
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=2)
    print("\n结果已存：", path)


if __name__ == "__main__":
    main()
