"""模拟创作入口 + D-40 读者引导适配示例（离线、纯标准库、可运行）。

【重要声明】
本模块不是 工作区 / 长篇创作体系里的真实创作流水线，也不是对其既有代码的修改。
经查证：验收副本 `ph1/` 只有 3 个 src 模块（guidance_policy / schema_validator / stats）与
4 个构建/校验工具，没有任何运行时创作入口或章节生成流水线（详见 `ph1/docs/创作入口适配示例说明.md`）。
因此本文件提供一个**明确标注为 [模拟] 的最小既有创作入口** `legacy_creation_entry`，
并用 `CreationEntryGuidanceAdapter` 演示如何把 D-40 引导规则接到类似入口上：

- 关闭（默认配置 enabled=false）时：返回与既有入口**完全相同**的响应字典，不读/写状态、不调用规则；
- 开启时：仅在响应上追加 `guidance`（与可选 `guidance_id`），**不改草稿正文、不对外发布**；
- 作者路径：accept / reject / revoke，均只操作本作品 ledger，跨作品隔离；
- 异常降级：适配层任何异常 → `blocked / adapter_degraded`，不出建议、原草稿行为不变；
- 安全不变量：不允许借该适配器放宽 author_approval.required、禁止用途、禁止技艺、披露要求。

运行（在 ph1 目录下，PYTHONDONTWRITEBYTECODE=1）：
    python src/story_engine/creation_entry_adapter_demo.py --action run --work-id W-001 --chapter-id CH-001 --state-dir <目录> [--enabled]
    python src/story_engine/creation_entry_adapter_demo.py --action decide --work-id W-001 --guidance-id g-xxx --decision accept --state-dir <目录>
    python src/story_engine/creation_entry_adapter_demo.py --action demo [--state-dir <目录>]
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import sys
import tempfile
import uuid
from pathlib import Path
from typing import Any, Callable, Dict, Optional

_PH1 = Path(__file__).resolve().parents[2]
_SRC = str(_PH1 / "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

from story_engine import guidance_policy as gp  # noqa: E402

DEFAULT_CONFIG_PATH = _PH1 / "configs" / "reader_guidance_v1.json"
STATE_FILE_NAME = "adapter_state.json"
DEMO_MODE = "[模拟]"


# ---------------------------------------------------------------------------
# [模拟] 既有创作入口：真实业务项目里应替换成原入口函数/服务调用
# ---------------------------------------------------------------------------
def legacy_creation_entry(work_id: str, chapter_id: str, request: Dict[str, Any]) -> Dict[str, Any]:
    """模拟既有创作入口的草稿生成：确定性、无副作用、不含任何引导逻辑。"""
    req = request if isinstance(request, dict) else {}
    suggestion = str(req.get("suggestion", "")).strip()
    draft = f"{DEMO_MODE} 既有创作入口草稿 {work_id}/{chapter_id}"
    if suggestion:
        draft = f"{draft}：{suggestion}"
    return {
        "work_id": work_id,
        "chapter_id": chapter_id,
        "draft": draft,
        "published": False,
    }


# ---------------------------------------------------------------------------
# 作品级本地账本（跨作品隔离：所有计数与裁决按 work_id 分区）
# ---------------------------------------------------------------------------
class LocalLedger:
    def __init__(self, state_dir: os.PathLike | str):
        self.dir = Path(state_dir)
        self.path = self.dir / STATE_FILE_NAME

    def load(self) -> Dict[str, Any]:
        if not self.path.exists():
            return {"schema": "adapter-demo-v1", "works": {}}
        data = json.loads(self.path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not isinstance(data.get("works"), dict):
            raise ValueError("ledger format invalid")
        return data

    def save(self, data: Dict[str, Any]) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        try:
            tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
            os.replace(tmp, self.path)
        except Exception:
            # 写失败时清理临时文件，保留原账本不被破坏
            try:
                if tmp.exists():
                    tmp.unlink()
            except OSError:
                pass
            raise


def _degraded_decision(work_id: str, guidance_id: str, stage: str, exc: Exception) -> Dict[str, Any]:
    """账本异常时的安全降级：不生效、不覆盖账本，返回结构化失败供上层提示作者。"""
    if stage == "load":
        code = "ledger_corrupt" if isinstance(exc, (json.JSONDecodeError, ValueError)) else "ledger_unavailable"
    else:
        code = "ledger_save_failed"
    return {
        "work_id": work_id,
        "guidance_id": guidance_id,
        "status": "degraded",
        "applied": False,
        "result": None,
        "degraded": True,
        "reason": {
            "code": code,
            "message": "账本异常：裁决未生效，已有记录保持原状，请修复后重试",
            "detail": type(exc).__name__,
        },
    }


def _work_record(data: Dict[str, Any], work_id: str) -> Dict[str, Any]:
    works = data.setdefault("works", {})
    rec = works.setdefault(work_id, {"chapters": {}, "proposals": {}, "approved_total": 0})
    rec.setdefault("chapters", {})
    rec.setdefault("proposals", {})
    rec.setdefault("approved_total", 0)
    return rec


def _chapter_record(rec: Dict[str, Any], chapter_id: str) -> Dict[str, Any]:
    return rec["chapters"].setdefault(chapter_id, {"approved": 0})


def _context_for(rec: Dict[str, Any], chapter_id: str) -> Dict[str, int]:
    ch = rec["chapters"].get(chapter_id, {"approved": 0})
    return {
        "recent_per_chapter": int(ch.get("approved", 0)),
        "recent_per_10k_words": int(rec.get("approved_total", 0)),
    }


# ---------------------------------------------------------------------------
# 适配器：默认关闭 = 原行为；开启时只追加 guidance，不改草稿、不发布
# ---------------------------------------------------------------------------
class CreationEntryGuidanceAdapter:
    def __init__(
        self,
        state_dir: os.PathLike | str,
        config_path: Optional[os.PathLike | str] = None,
        evaluator: Optional[Callable[..., Dict[str, Any]]] = None,
        enable_demo_policy: bool = False,
    ):
        self.state_dir = Path(state_dir)
        self.config_path = Path(config_path) if config_path else DEFAULT_CONFIG_PATH
        self.base_policy = json.loads(self.config_path.read_text(encoding="utf-8"))
        self.evaluator = evaluator or gp.evaluate_guidance
        # 仅在内存副本里开启演示策略；不写回配置文件，不放宽任何安全字段
        self.enable_demo_policy = bool(enable_demo_policy)

    def _policy_for(self, work_id: str) -> Dict[str, Any]:
        policy = copy.deepcopy(self.base_policy)
        policy["work_id"] = work_id
        if self.enable_demo_policy:
            policy["enabled"] = True
            policy["reader_facing_disclosure"]["disclosed_to_reader"] = True
        # 安全不变量：不得借适配器放宽
        if policy.get("author_approval", {}).get("required") is not True:
            raise ValueError("author_approval.required must stay true")
        if policy.get("degrade_policy") not in (gp.DEGRADE_NO_SUGGESTION, gp.DEGRADE_DOWNGRADE_INTENSITY):
            raise ValueError("degrade_policy invalid")
        if not policy.get("prohibited_uses") or not policy.get("prohibited_techniques"):
            raise ValueError("prohibited lists must not be empty")
        if policy.get("reader_facing_disclosure", {}).get("disclosed_to_reader") is not True:
            # 未披露不报错；由规则层 fail-closed（保留规则判定路径）
            pass
        return policy

    def create_chapter(
        self,
        work_id: str,
        chapter_id: str,
        request: Dict[str, Any],
        use_guidance: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """沿既有入口生成草稿；引导层默认关闭。"""
        legacy = legacy_creation_entry(work_id, chapter_id, request)
        if use_guidance is None:
            # 默认关闭；仅当真实配置 enabled=true 或显式演示开关开启时才走引导层
            use_guidance = self.enable_demo_policy or self.base_policy.get("enabled") is True
        if not use_guidance:
            # 关闭：严格返回原入口结果（不追加字段、不读写状态、不调用规则）
            return legacy
        try:
            ledger = LocalLedger(self.state_dir)
            data = ledger.load()
            rec = _work_record(data, work_id)
            context = _context_for(rec, chapter_id)
            result = self.evaluator(request, self._policy_for(work_id), context)
            if not isinstance(result, dict):
                raise TypeError("guidance result must be dict")
            audit = result.get("audit") if isinstance(result.get("audit"), dict) else {}
            if audit.get("work_id") != work_id:
                raise ValueError("cross-work result rejected")
            out = dict(legacy)
            out["guidance"] = result
            if result.get("decision") in (gp.PROPOSAL, gp.DEGRADED_PROPOSAL):
                guidance_id = "g-" + uuid.uuid4().hex[:12]
                rec["proposals"][guidance_id] = {
                    "work_id": work_id,
                    "chapter_id": chapter_id,
                    "status": "pending",
                    "proposal": copy.deepcopy(result),
                    "decided": None,
                    "decided_by": None,
                }
                out["guidance_id"] = guidance_id
                ledger.save(data)
            return out
        except Exception as exc:  # noqa: BLE001 - 引导层任何异常都必须降级，不得破坏原入口
            out = dict(legacy)
            out["guidance"] = {
                "decision": gp.BLOCKED,
                "active": False,
                "pending_author_approval": False,
                "suggestion": None,
                "reasons": [{
                    "code": "adapter_degraded",
                    "message": "引导适配异常：已降级为不出建议，原草稿行为不变",
                    "detail": type(exc).__name__,
                }],
                "audit": {"work_id": work_id, "published": False, "degraded": True},
            }
            return out

    def author_decide(self, work_id: str, guidance_id: str, decision: str, author_id: str) -> Dict[str, Any]:
        """作者对本作品某条建议的裁决：accept / reject / revoke。"""
        if decision not in ("accept", "reject", "revoke"):
            raise ValueError("decision must be accept/reject/revoke")
        ledger = LocalLedger(self.state_dir)
        try:
            data = ledger.load()
        except Exception as exc:  # noqa: BLE001 - 账本不可读时不得改写文件，也不得误接受
            return _degraded_decision(work_id, guidance_id, "load", exc)
        rec = _work_record(data, work_id)
        record = rec["proposals"].get(guidance_id)
        if record is None:
            raise KeyError("guidance_id not found in this work (cross-work access denied)")
        status = record.get("status")
        if decision == "accept":
            if status != "pending":
                raise ValueError("only pending proposal can be accepted")
            decided = gp.apply_author_decision(record["proposal"], "approve", author_id)
            record["status"] = "approved"
            record["decided"] = decided
            record["decided_by"] = author_id
            ch = _chapter_record(rec, record["chapter_id"])
            ch["approved"] = int(ch.get("approved", 0)) + 1
            rec["approved_total"] = int(rec.get("approved_total", 0)) + 1
        elif decision == "reject":
            if status != "pending":
                raise ValueError("only pending proposal can be rejected")
            decided = dict(gp.apply_author_decision(record["proposal"], "revoke", author_id))
            decided["adapter_status"] = "rejected"
            record["status"] = "rejected"
            record["decided"] = decided
            record["decided_by"] = author_id
        else:  # revoke：仅对已接受（active）的提案；核心函数只裁决 pending，故在适配层记录撤回
            if status != "approved":
                raise ValueError("only approved proposal can be revoked")
            decided = copy.deepcopy(record["decided"])
            decided["active"] = False
            decided["pending_author_approval"] = False
            decided["decision"] = "revoked"
            decided["revoked_by"] = author_id
            audit = dict(decided.get("audit") or {})
            audit["published"] = False
            decided["audit"] = audit
            record["status"] = "revoked"
            record["decided"] = decided
            record["decided_by"] = author_id
            ch = _chapter_record(rec, record["chapter_id"])
            ch["approved"] = max(0, int(ch.get("approved", 0)) - 1)
            rec["approved_total"] = max(0, int(rec.get("approved_total", 0)) - 1)
        try:
            ledger.save(data)
        except Exception as exc:  # noqa: BLE001 - 原子写失败时原账本保持旧状态，不返回已接受
            return _degraded_decision(work_id, guidance_id, "save", exc)
        return {"work_id": work_id, "guidance_id": guidance_id, "status": record["status"], "applied": True, "result": record["decided"]}


# ---------------------------------------------------------------------------
# 离线演示 / 端到端入口
# ---------------------------------------------------------------------------
def run_demo(state_dir: Optional[os.PathLike | str] = None) -> Dict[str, Any]:
    """从模拟既有入口出发，演示关闭/开启/接受/拒绝/撤回/跨作品隔离/异常降级全链路。"""
    tmp = None
    if state_dir is None:
        tmp = tempfile.TemporaryDirectory(prefix="creation_adapter_demo_")
        base = Path(tmp.name)
    else:
        base = Path(state_dir)
        base.mkdir(parents=True, exist_ok=True)
    steps: Dict[str, Any] = {}
    request = {"technique": "hook", "intensity": 0.3, "prohibited_use": None, "suggestion": "开篇悬念建议"}

    legacy = legacy_creation_entry("W-001", "CH-001", request)
    disabled = CreationEntryGuidanceAdapter(base / "disabled")
    disabled_resp = disabled.create_chapter("W-001", "CH-001", request)
    steps["disabled_equals_legacy"] = (disabled_resp == legacy) and ("guidance" not in disabled_resp)

    adapter = CreationEntryGuidanceAdapter(base / "enabled", enable_demo_policy=True)
    r1 = adapter.create_chapter("W-001", "CH-001", request)
    gid_w1 = r1.get("guidance_id")
    steps["enabled_proposal_pending"] = bool(
        r1["draft"] == legacy["draft"]
        and r1["guidance"]["decision"] == gp.PROPOSAL
        and r1["guidance"]["pending_author_approval"] is True
        and r1["guidance"]["active"] is False
        and bool(gid_w1)
    )

    acc = adapter.author_decide("W-001", gid_w1, "accept", "author-001")
    steps["author_accept_active_not_published"] = bool(
        acc["status"] == "approved" and acc["result"]["active"] is True and acc["result"]["audit"]["published"] is False
    )

    r2 = adapter.create_chapter("W-001", "CH-001", request)
    steps["same_work_frequency_blocks"] = bool(
        r2["guidance"]["decision"] == gp.BLOCKED and r2["guidance"]["audit"]["reason_codes"][-1] == gp.REASON_FREQUENCY_EXCEEDED
    )

    rw2 = adapter.create_chapter("W-002", "CH-001", request)
    steps["other_work_isolated_proposal"] = bool(rw2["guidance"]["decision"] == gp.PROPOSAL and rw2.get("guidance_id"))
    rej = adapter.author_decide("W-002", rw2["guidance_id"], "reject", "author-002")
    steps["author_reject_inactive"] = bool(rej["status"] == "rejected" and rej["result"]["active"] is False)
    rw2b = adapter.create_chapter("W-002", "CH-001", request)
    steps["reject_does_not_consume_budget"] = bool(rw2b["guidance"]["decision"] == gp.PROPOSAL)

    rev = adapter.author_decide("W-001", gid_w1, "revoke", "author-001")
    steps["author_revoke_inactive"] = bool(rev["status"] == "revoked" and rev["result"]["active"] is False)
    r3 = adapter.create_chapter("W-001", "CH-001", request)
    steps["revoke_frees_budget"] = bool(r3["guidance"]["decision"] == gp.PROPOSAL)

    try:
        adapter.author_decide("W-002", gid_w1, "revoke", "author-002")
        cross_blocked = False
    except KeyError:
        cross_blocked = True
    steps["cross_work_decision_denied"] = cross_blocked

    def _boom(*_a, **_k):
        raise RuntimeError("simulated evaluator failure")

    degraded_adapter = CreationEntryGuidanceAdapter(base / "degraded", enable_demo_policy=True, evaluator=_boom)
    rd = degraded_adapter.create_chapter("W-003", "CH-001", request)
    steps["exception_degrades_without_breaking_draft"] = bool(
        rd["draft"] == legacy_creation_entry("W-003", "CH-001", request)["draft"]
        and rd["guidance"]["decision"] == gp.BLOCKED
        and rd["guidance"]["suggestion"] is None
        and rd["guidance"]["reasons"][0]["code"] == "adapter_degraded"
    )

    steps["default_config_stays_disabled"] = json.loads(DEFAULT_CONFIG_PATH.read_text(encoding="utf-8"))["enabled"] is False
    ok = all(steps.values())
    result = {"demo_mode": DEMO_MODE, "disclaimer": "模拟既有创作入口与适配示例，非真实创作流水线", "ok": ok, "steps": steps}
    if tmp is not None:
        tmp.cleanup()
    return result


def main(argv: Optional[list] = None) -> int:
    parser = argparse.ArgumentParser(description="[模拟] 既有创作入口 + D-40 引导适配示例（离线）")
    parser.add_argument("--action", choices=["run", "decide", "demo"], default="run")
    parser.add_argument("--work-id", default="W-001")
    parser.add_argument("--chapter-id", default="CH-001")
    parser.add_argument("--suggestion", default="开篇悬念建议")
    parser.add_argument("--technique", default="hook")
    parser.add_argument("--intensity", type=float, default=0.3)
    parser.add_argument("--state-dir", default=None)
    parser.add_argument("--enabled", action="store_true", help="仅在内存中开启演示策略，不写回默认配置")
    parser.add_argument("--guidance-id", default=None)
    parser.add_argument("--decision", choices=["accept", "reject", "revoke"], default="accept")
    parser.add_argument("--author-id", default="author-001")
    args = parser.parse_args(argv)

    if args.action == "demo":
        res = run_demo(args.state_dir)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["ok"] else 1

    if not args.state_dir:
        parser.error("--state-dir is required for run/decide")
    if args.action == "run":
        adapter = CreationEntryGuidanceAdapter(args.state_dir, enable_demo_policy=args.enabled)
        request = {"technique": args.technique, "intensity": args.intensity,
                   "prohibited_use": None, "suggestion": args.suggestion}
        res = adapter.create_chapter(args.work_id, args.chapter_id, request)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0
    adapter = CreationEntryGuidanceAdapter(args.state_dir, enable_demo_policy=True)
    if not args.guidance_id:
        parser.error("--guidance-id is required for decide")
    res = adapter.author_decide(args.work_id, args.guidance_id, args.decision, args.author_id)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())