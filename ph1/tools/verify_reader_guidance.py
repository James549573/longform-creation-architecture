"""D-40 读者引导策略与作者自主：一键离线校验（纯标准库，无网络）。

校验内容：
1. v1.0 核心 17 个 schema 关键字子集 + positive/negative fixtures 回归；
2. D-40 扩展 schema 关键字子集 + positive/negative fixtures 契约校验；
3. 默认安全配置合法性；
4. 规则模块自检：开关关闭、待作者确认、暗黑模式拒绝、强度降级、频率超限、
   非法策略 fail-closed、作者确认/撤回、无对外发布动作。

退出码：0 全部通过；1 存在失败项。

运行（在 ph1 目录下）：
    python tools/verify_reader_guidance.py
"""
from __future__ import annotations

import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PH1 = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(PH1, "src"))

from story_engine import guidance_policy  # noqa: E402
from story_engine import creation_entry_adapter_demo as adapter_demo  # noqa: E402
from story_engine.schema_validator import check_schema_keywords, load_json, validate  # noqa: E402

CORE_DIR = os.path.join(PH1, "schemas", "v1.0")
EXT_DIR = os.path.join(CORE_DIR, "extensions")
FX_DIR = os.path.join(PH1, "data", "fixtures", "contracts")
EXT_FX = os.path.join(FX_DIR, "extensions")
CONFIG_PATH = os.path.join(PH1, "configs", "reader_guidance_v1.json")

failures: list[str] = []
checks = 0


def check(cond: bool, label: str) -> None:
    global checks
    checks += 1
    if cond:
        print(f"  PASS  {label}")
    else:
        failures.append(label)
        print(f"  FAIL  {label}")


def verify_core() -> None:
    print("[1] 核心 17 schema 与 fixtures 回归")
    index = load_json(os.path.join(CORE_DIR, "index.json"))
    neg = load_json(os.path.join(FX_DIR, "negative_cases.json"))
    neg_by: dict = {}
    for c in neg["cases"]:
        neg_by.setdefault(c["schema"], []).append(c)
    check(len(index["objects"]) == 17, "核心 schema 数量为 17")
    for obj in index["objects"]:
        sid = obj["object_id"]
        schema = load_json(os.path.join(CORE_DIR, obj["file"]))
        check(not check_schema_keywords(schema), f"{sid} schema 关键字全部受支持")
        positive = load_json(os.path.join(FX_DIR, "positive", f"{sid}.json"))
        check(not validate(positive, schema), f"{sid} positive fixture 通过")
        for case in neg_by.get(sid, []):
            errs = validate(case["instance"], schema)
            kws = {e["keyword"] for e in errs}
            check(bool(errs) and case["expected_keyword"] in kws,
                  f"{case['case_id']} 被拒且含 {case['expected_keyword']}")


def verify_extension() -> None:
    print("[2] D-40 扩展 schema 与 fixtures")
    schema = load_json(os.path.join(EXT_DIR, "D-40.ReaderGuidancePolicy.schema.json"))
    check(not check_schema_keywords(schema), "D-40 schema 关键字全部受支持")
    positive = load_json(os.path.join(EXT_FX, "positive", "D-40.json"))
    check(not validate(positive, schema), "D-40 positive fixture 通过")
    doc = load_json(os.path.join(EXT_FX, "negative_cases_D-40.json"))
    check(len(doc["cases"]) >= 8, f"负例数量 {len(doc['cases'])} >= 8")
    for case in doc["cases"]:
        errs = validate(case["instance"], schema)
        kws = {e["keyword"] for e in errs}
        check(bool(errs) and case["expected_keyword"] in kws,
              f"{case['case_id']} 被拒且含 {case['expected_keyword']}")
    config = load_json(CONFIG_PATH)
    check(not validate(config, schema), "默认配置通过 schema")
    check(config["enabled"] is False, "默认配置开关关闭")
    check(config["author_approval"]["required"] is True, "默认配置要求作者确认")


def _open_policy() -> dict:
    """开启、已披露、降级强度的测试策略。"""
    p = load_json(os.path.join(EXT_FX, "positive", "D-40.json"))
    p["enabled"] = True
    p["reader_facing_disclosure"] = {
        "disclosure_text": "公开叙事设计说明",
        "disclosed_to_reader": True,
    }
    p["degrade_policy"] = "downgrade_intensity"
    return p


def verify_rules() -> None:
    print("[3] 规则模块自检")
    policy = load_json(os.path.join(EXT_FX, "positive", "D-40.json"))

    def req(**kw):
        r = {"technique": "hook", "intensity": 0.5, "suggestion": "开篇悬念"}
        r.update(kw)
        return r

    r1 = guidance_policy.evaluate_guidance(req(), policy)
    check(r1["decision"] == guidance_policy.BLOCKED and "enabled=false" in str(r1["reasons"]),
          "策略关闭时不出建议")

    open_policy = _open_policy()
    r2 = guidance_policy.evaluate_guidance(req(), open_policy)
    check(r2["decision"] == guidance_policy.PROPOSAL and r2["pending_author_approval"]
          and not r2["active"], "合法建议挂起待作者确认")

    r3 = guidance_policy.evaluate_guidance(req(technique="guilt"), open_policy)
    check(r3["decision"] == guidance_policy.BLOCKED, "暗黑模式 guilt 被拒")

    # M-1：downgrade_intensity 超上限压到 cap；no_suggestion 超上限拒绝
    open_policy["intensity_cap"] = 0.4
    r4 = guidance_policy.evaluate_guidance(req(intensity=0.9), open_policy)
    check(r4["decision"] == guidance_policy.DEGRADED_PROPOSAL
          and abs(r4["intensity"] - 0.4) < 1e-9, "downgrade_intensity 超上限压到 cap")

    ns_policy = _open_policy()
    ns_policy["degrade_policy"] = "no_suggestion"
    ns_policy["intensity_cap"] = 0.4
    r4b = guidance_policy.evaluate_guidance(req(intensity=0.9), ns_policy)
    check(r4b["decision"] == guidance_policy.BLOCKED and r4b["suggestion"] is None,
          "no_suggestion 超上限不出建议")

    bad_degrade = _open_policy()
    bad_degrade["degrade_policy"] = "maybe_later"
    r4c = guidance_policy.evaluate_guidance(req(), bad_degrade)
    check(r4c["decision"] == guidance_policy.BLOCKED, "非法降级策略 fail-closed")

    # M-2：未披露拒绝；审计留披露状态
    hidden = _open_policy()
    hidden["reader_facing_disclosure"]["disclosed_to_reader"] = False
    r7 = guidance_policy.evaluate_guidance(req(), hidden)
    check(r7["decision"] == guidance_policy.BLOCKED
          and guidance_policy.REASON_DISCLOSURE_NOT_MADE in r7["audit"]["reason_codes"],
          "未披露引导设计被拒")

    # m-2：未知禁止用途标识 fail-closed
    r8 = guidance_policy.evaluate_guidance(req(prohibited_use="not_a_registered_use"), open_policy)
    check(r8["decision"] == guidance_policy.BLOCKED
          and guidance_policy.REASON_PROHIBITED_USE_UNKNOWN in r8["audit"]["reason_codes"],
          "未知禁止用途标识被拒")

    ctx = {"recent_per_chapter": 1, "recent_per_10k_words": 0}
    r5 = guidance_policy.evaluate_guidance(req(), open_policy, ctx)
    check(r5["decision"] == guidance_policy.BLOCKED, "频率超限被拒")

    bad = dict(open_policy)
    bad.pop("policy_id")
    r6 = guidance_policy.evaluate_guidance(req(), bad)
    check(r6["decision"] == guidance_policy.BLOCKED and r6["schema_errors"],
          "非法策略 fail-closed")

    approved = guidance_policy.apply_author_decision(r2, "approve", "author-001")
    check(approved["active"] and not approved["pending_author_approval"]
          and not approved["audit"]["published"], "作者确认后仍不对外发布")

    check("publish" not in r2 and not r2["audit"]["published"], "结果不含对外发布动作")


def verify_adapter() -> None:
    """[模拟] 创作入口适配示例：关闭行为不变、作者三路径、跨作品隔离、异常降级。"""
    print("[4] 创作入口适配示例（[模拟] 既有入口 + D-40 适配）")
    req = {"technique": "hook", "intensity": 0.3, "prohibited_use": None, "suggestion": "开篇悬念"}
    legacy = adapter_demo.legacy_creation_entry("W-001", "CH-001", req)
    with tempfile.TemporaryDirectory(prefix="verify_adapter_") as tmp:
        disabled = adapter_demo.CreationEntryGuidanceAdapter(os.path.join(tmp, "off"))
        d_resp = disabled.create_chapter("W-001", "CH-001", req)
        check(d_resp == legacy and "guidance" not in d_resp, "适配器关闭时响应与既有入口完全一致")

        adapter = adapter_demo.CreationEntryGuidanceAdapter(os.path.join(tmp, "on"), enable_demo_policy=True)
        r1 = adapter.create_chapter("W-001", "CH-001", req)
        check(r1["draft"] == legacy["draft"] and r1["guidance"]["decision"] == guidance_policy.PROPOSAL
              and r1["guidance"]["pending_author_approval"] and bool(r1.get("guidance_id")),
              "开启后草稿不变且建议挂起待作者确认")
        acc = adapter.author_decide("W-001", r1["guidance_id"], "accept", "author-001")
        check(acc["status"] == "approved" and acc["result"]["active"]
              and acc["result"]["audit"]["published"] is False, "作者接受后生效但仍不对外发布")
        r2 = adapter.create_chapter("W-001", "CH-001", req)
        check(r2["guidance"]["decision"] == guidance_policy.BLOCKED
              and guidance_policy.REASON_FREQUENCY_EXCEEDED in r2["guidance"]["audit"]["reason_codes"],
              "同作品同章接受后触发频率预算")
        rw2 = adapter.create_chapter("W-002", "CH-001", req)
        check(rw2["guidance"]["decision"] == guidance_policy.PROPOSAL and bool(rw2.get("guidance_id")),
              "跨作品隔离：W-002 不受 W-001 预算影响")
        rej = adapter.author_decide("W-002", rw2["guidance_id"], "reject", "author-002")
        check(rej["status"] == "rejected" and rej["result"]["active"] is False,
              "作者拒绝后建议不生效")
        rev = adapter.author_decide("W-001", r1["guidance_id"], "revoke", "author-001")
        check(rev["status"] == "revoked" and rev["result"]["active"] is False
              and adapter.create_chapter("W-001", "CH-001", req)["guidance"]["decision"] == guidance_policy.PROPOSAL,
              "作者撤回已接受建议后失效并释放预算")
        check(not adapter.base_policy["enabled"] and
              load_json(CONFIG_PATH)["enabled"] is False, "适配器演示未写回默认配置（默认仍关闭）")

    def _boom(*_a, **_k):
        raise RuntimeError("simulated failure")

    with tempfile.TemporaryDirectory(prefix="verify_adapter_deg_") as tmp2:
        degraded = adapter_demo.CreationEntryGuidanceAdapter(os.path.join(tmp2, "deg"),
                                                            enable_demo_policy=True, evaluator=_boom)
        rd = degraded.create_chapter("W-003", "CH-001", req)
        check(rd["draft"] == adapter_demo.legacy_creation_entry("W-003", "CH-001", req)["draft"]
              and rd["guidance"]["decision"] == guidance_policy.BLOCKED
              and rd["guidance"]["reasons"][0]["code"] == "adapter_degraded",
              "规则评估异常时适配层降级为不出建议且原草稿不变")

    with tempfile.TemporaryDirectory(prefix="verify_adapter_ledger_") as tmp3:
        led = adapter_demo.CreationEntryGuidanceAdapter(os.path.join(tmp3, "led"), enable_demo_policy=True)
        rl = led.create_chapter("W-L1", "CH-001", req)
        lp = os.path.join(tmp3, "led", adapter_demo.STATE_FILE_NAME)
        with open(lp, "r", encoding="utf-8") as f:
            good = f.read()
        with open(lp, "w", encoding="utf-8") as f:
            f.write("{broken")
        dres = led.author_decide("W-L1", rl["guidance_id"], "accept", "author-001")
        with open(lp, "r", encoding="utf-8") as f:
            still = f.read()
        check(dres.get("status") == "degraded" and dres.get("applied") is False
              and dres.get("reason", {}).get("code") == "ledger_corrupt" and still == "{broken",
              "author_decide 遇账本损坏安全降级、不误接受且不覆盖原文件")
        with open(lp, "w", encoding="utf-8") as f:
            f.write(good)
        real_replace = adapter_demo.os.replace
        adapter_demo.os.replace = lambda *a, **k: (_ for _ in ()).throw(OSError("simulated disk failure"))
        try:
            sres = led.author_decide("W-L1", rl["guidance_id"], "accept", "author-001")
        finally:
            adapter_demo.os.replace = real_replace
        acc2 = led.author_decide("W-L1", rl["guidance_id"], "accept", "author-001")
        check(sres.get("status") == "degraded" and sres.get("reason", {}).get("code") == "ledger_save_failed"
              and acc2.get("status") == "approved" and acc2.get("applied") is True,
              "author_decide 保存失败安全降级、原记录保留且恢复后可重试")


def main() -> int:
    verify_core()
    verify_extension()
    verify_rules()
    verify_adapter()
    print(f"\n检查项合计: {checks}; 失败: {len(failures)}")
    if failures:
        for f in failures:
            print(f"  FAILED: {f}")
        return 1
    print("ALL PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
