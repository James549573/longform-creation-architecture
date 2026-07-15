"""D-40 读者引导策略与作者自主：离线、确定性、纯标准库规则模块。

边界（与既有架构定稿口径一致）：
- 作者终审与控制权：任何引导建议在作者确认前只处于 pending 状态，不得生效。
- 本模块不发起任何对外发布动作：无网络调用、无文件写出、无账号操作；
  每次评估只返回内存中的结果 dict，审计记录字段化、可序列化。
- fail-closed：策略缺失、字段非法、开关关闭、未披露、超预算、未授权、
  未知禁止用途标识时一律不出建议；唯一允许的“降级”是在策略明确选择
  downgrade_intensity 时把强度压到 intensity_cap 以内，且仍须作者确认。
- 不引用时钟：结果中不含时间戳，避免离线确定性被外部时间源破坏。
"""
from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

from story_engine.schema_validator import load_json, validate

_HERE = os.path.dirname(os.path.abspath(__file__))
_PH1 = os.path.dirname(os.path.dirname(_HERE))
_D40_SCHEMA_PATH = os.path.join(
    _PH1, "schemas", "v1.0", "extensions", "D-40.ReaderGuidancePolicy.schema.json"
)

# 公开叙事技艺（与 schema allowed_techniques 枚举保持一致）
ALLOWED_TECHNIQUES = {
    "hook",
    "expectation",
    "pacing",
    "foreshadowing",
    "payoff",
}

# 禁止的暗黑模式（与 schema prohibited_techniques 枚举保持一致）
DARK_PATTERN_TECHNIQUES = {
    "guilt",
    "urgency_pressure",
    "false_scarcity",
    "social_proof_fabrication",
    "hidden_persuasion",
    "dopamine_loop",
    "withdrawal_pressure",
}

# 降级策略取值（与 schema degrade_policy 枚举保持一致）
DEGRADE_NO_SUGGESTION = "no_suggestion"
DEGRADE_DOWNGRADE_INTENSITY = "downgrade_intensity"
VALID_DEGRADE_POLICIES = {DEGRADE_NO_SUGGESTION, DEGRADE_DOWNGRADE_INTENSITY}

# 决策结果
BLOCKED = "blocked"
PROPOSAL = "proposal"
DEGRADED_PROPOSAL = "degraded_proposal"

# 原因码
REASON_POLICY_INVALID = "policy_invalid"
REASON_MISSING_FIELD = "missing_field"
REASON_DISABLED = "disabled"
REASON_DISCLOSURE_NOT_MADE = "disclosure_not_made"
REASON_DEGRADE_POLICY_INVALID = "degrade_policy_invalid"
REASON_TECHNIQUE_NOT_ALLOWED = "technique_not_allowed"
REASON_PROHIBITED_TECHNIQUE = "prohibited_technique"
REASON_PROHIBITED_USE = "prohibited_use"
REASON_PROHIBITED_USE_UNKNOWN = "prohibited_use_unknown"
REASON_INTENSITY_OVER_CAP = "intensity_over_cap"
REASON_FREQUENCY_EXCEEDED = "frequency_budget_exceeded"
REASON_AUTHOR_APPROVAL_REQUIRED = "author_approval_required"
REASON_OK = "ok"

REASON_MESSAGES: Dict[str, str] = {
    REASON_POLICY_INVALID: "策略未通过 schema 校验，fail-closed 不出建议",
    REASON_MISSING_FIELD: "请求字段缺失或类型非法，fail-closed 不出建议",
    REASON_DISABLED: "策略总开关关闭，fail-closed 不出建议",
    REASON_DISCLOSURE_NOT_MADE: "未向读者披露引导设计，fail-closed 不出建议",
    REASON_DEGRADE_POLICY_INVALID: "降级策略取值缺失或非法，fail-closed 不出建议",
    REASON_TECHNIQUE_NOT_ALLOWED: "技术不在 allowed_techniques 内",
    REASON_PROHIBITED_TECHNIQUE: "技术属于禁止的暗黑模式",
    REASON_PROHIBITED_USE: "命中禁止用途",
    REASON_PROHIBITED_USE_UNKNOWN: "未知禁止用途标识，fail-closed 拒绝",
    REASON_INTENSITY_OVER_CAP: "强度超过 intensity_cap，按策略降级处理",
    REASON_FREQUENCY_EXCEEDED: "近期建议计数超过频率预算",
    REASON_AUTHOR_APPROVAL_REQUIRED: "建议待作者确认，确认前不生效",
    REASON_OK: "规则检查通过",
}

_SCHEMA_CACHE: Optional[Dict[str, Any]] = None


def load_d40_schema() -> Dict[str, Any]:
    """加载 D-40 扩展 schema（带内存缓存，纯本地文件）。"""
    global _SCHEMA_CACHE
    if _SCHEMA_CACHE is None:
        _SCHEMA_CACHE = load_json(_D40_SCHEMA_PATH)
    return _SCHEMA_CACHE


def validate_policy(policy: Dict[str, Any]) -> List[Dict[str, str]]:
    """用 D-40 扩展 schema 校验策略 dict，返回错误列表（空列表=通过）。"""
    if not isinstance(policy, dict):
        return [{"path": "", "keyword": "type", "message": "policy must be an object"}]
    return validate(policy, load_d40_schema())


def _disclosure_state(policy: Dict[str, Any]) -> Dict[str, Any]:
    """提取披露状态（结构化，便于审计与闸门判定）。"""
    disclosure = policy.get("reader_facing_disclosure") or {}
    disclosed = disclosure.get("disclosed_to_reader")
    disc_text = disclosure.get("disclosure_text")
    return {
        "disclosed_to_reader": disclosed,
        "has_disclosure_text": isinstance(disc_text, str) and disc_text.strip() != "",
    }


def _new_audit(policy: Dict[str, Any], request: Dict[str, Any],
               context: Dict[str, Any]) -> Dict[str, Any]:
    disclosure = _disclosure_state(policy)
    return {
        "policy_id": policy.get("policy_id"),
        "work_id": policy.get("work_id"),
        "policy_version": policy.get("audit", {}).get("policy_version"),
        "recorded_by": "offline-rule-engine",
        "technique": request.get("technique"),
        "intensity": request.get("intensity"),
        "degrade_policy": policy.get("degrade_policy"),
        "disclosed_to_reader": disclosure["disclosed_to_reader"],
        "has_disclosure_text": disclosure["has_disclosure_text"],
        "recent_per_chapter": context.get("recent_per_chapter", 0),
        "recent_per_10k_words": context.get("recent_per_10k_words", 0),
        "reason_codes": [],
        "approved": False,
        "published": False,
    }


def _blocked(audit: Dict[str, Any], reason: str, detail: str = "") -> Dict[str, Any]:
    audit["reason_codes"].append(reason)
    result: Dict[str, Any] = {
        "decision": BLOCKED,
        "active": False,
        "pending_author_approval": False,
        "suggestion": None,
        "reasons": [{"code": reason, "message": REASON_MESSAGES[reason], "detail": detail}],
        "audit": audit,
    }
    return result


def evaluate_guidance(
    request: Dict[str, Any],
    policy: Dict[str, Any],
    context: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """评估一次读者引导/作者建议请求。

    参数:
        request: {
            "technique": str,             # 拟使用的叙事技艺
            "intensity": number,          # 0-1 强度
            "prohibited_use": str|None,   # 拟使用的禁止用途标识（可选）
            "suggestion": str,            # 建议内容（仅承载到结果中，不对外发送）
        }
        policy: D-40 策略 dict（须通过 validate_policy）。
        context: {
            "recent_per_chapter": int,    # 本章已下发建议次数（调用方传入）
            "recent_per_10k_words": int,  # 近万字已下发建议次数（调用方传入）
        }

    返回:
        内存结果 dict；decision ∈ blocked / proposal / degraded_proposal。
        任何情况下结果都不含对外发布动作；published 恒为 False。
    """
    context = context or {}
    audit = _new_audit(policy if isinstance(policy, dict) else {},
                        request or {}, context)

    # 1. 策略非法 → fail-closed
    policy_errors = validate_policy(policy)
    if policy_errors:
        audit["reason_codes"].append(REASON_POLICY_INVALID)
        return {
            "decision": BLOCKED,
            "active": False,
            "pending_author_approval": False,
            "suggestion": None,
            "reasons": [
                {"code": REASON_POLICY_INVALID,
                 "message": REASON_MESSAGES[REASON_POLICY_INVALID],
                 "detail": "schema errors"}
            ],
            "schema_errors": policy_errors,
            "audit": audit,
        }

    request = request or {}
    technique = request.get("technique")
    intensity = request.get("intensity")
    prohibited_use = request.get("prohibited_use")

    # 2. 请求字段缺失/类型非法 → fail-closed
    if not isinstance(technique, str) or not isinstance(intensity, (int, float)) \
            or isinstance(intensity, bool):
        return _blocked(audit, REASON_MISSING_FIELD, "technique/intensity 缺失或类型非法")

    # 3. 总开关关闭 → 不出建议
    if not policy.get("enabled"):
        return _blocked(audit, REASON_DISABLED, "enabled=false（默认安全）")

    # 4. 披露闸门：未向读者披露引导设计 / 披露文本为空 → fail-closed 不出建议
    disclosure = _disclosure_state(policy)
    if disclosure["disclosed_to_reader"] is not True or not disclosure["has_disclosure_text"]:
        return _blocked(audit, REASON_DISCLOSURE_NOT_MADE,
                        f"disclosed_to_reader={disclosure['disclosed_to_reader']}, "
                        f"has_text={disclosure['has_disclosure_text']}")

    # 5. 降级策略取值合法性（schema 之外的代码层兜底）
    degrade = policy.get("degrade_policy")
    if degrade not in VALID_DEGRADE_POLICIES:
        return _blocked(audit, REASON_DEGRADE_POLICY_INVALID, f"degrade_policy={degrade!r}")

    # 6. 技术不在允许清单 / 命中暗黑模式
    if technique in DARK_PATTERN_TECHNIQUES:
        return _blocked(audit, REASON_PROHIBITED_TECHNIQUE, technique)
    if technique not in ALLOWED_TECHNIQUES:
        return _blocked(audit, REASON_TECHNIQUE_NOT_ALLOWED, technique)

    # 7. 禁止用途：命中枚举拒绝；未知标识 fail-closed 拒绝
    prohibited_uses = policy.get("prohibited_uses", [])
    if prohibited_use is not None:
        if prohibited_use in prohibited_uses:
            return _blocked(audit, REASON_PROHIBITED_USE, prohibited_use)
        return _blocked(audit, REASON_PROHIBITED_USE_UNKNOWN, prohibited_use)

    # 8. 频率预算（计数由调用方传入，本模块不维护计数器）
    budget = policy.get("frequency_budget", {})
    recent_chapter = context.get("recent_per_chapter", 0)
    recent_10k = context.get("recent_per_10k_words", 0)
    if recent_chapter >= budget.get("per_chapter", 0) \
            or recent_10k >= budget.get("per_10k_words", 0):
        return _blocked(audit, REASON_FREQUENCY_EXCEEDED,
                        f"chapter={recent_chapter}/{budget.get('per_chapter')}, "
                        f"10k_words={recent_10k}/{budget.get('per_10k_words')}")

    # 9. 强度上限：按策略 degrade_policy 分支
    cap = policy.get("intensity_cap", 0.0)
    degraded = False
    if intensity > cap:
        if degrade == DEGRADE_NO_SUGGESTION:
            return _blocked(audit, REASON_INTENSITY_OVER_CAP,
                            "degrade_policy=no_suggestion，超上限不出建议")
        # downgrade_intensity：压到上限后仍须作者确认
        degraded = True
        intensity = cap
        audit["reason_codes"].append(REASON_INTENSITY_OVER_CAP)
    if intensity < 0:
        return _blocked(audit, REASON_MISSING_FIELD, "intensity 为负")

    # 10. 作者确认：策略要求 required=true，建议只能挂起待确认
    approval = policy.get("author_approval", {})
    pending = bool(approval.get("required", True))
    if pending:
        audit["reason_codes"].append(REASON_AUTHOR_APPROVAL_REQUIRED)

    audit["intensity"] = intensity
    decision = DEGRADED_PROPOSAL if degraded else PROPOSAL
    reasons: List[Dict[str, Any]] = []
    if degraded:
        reasons.append({"code": REASON_INTENSITY_OVER_CAP,
                         "message": REASON_MESSAGES[REASON_INTENSITY_OVER_CAP],
                         "detail": "强度已压至 intensity_cap"})
    if pending:
        reasons.append({"code": REASON_AUTHOR_APPROVAL_REQUIRED,
                         "message": REASON_MESSAGES[REASON_AUTHOR_APPROVAL_REQUIRED],
                         "detail": "作者确认前不生效"})
    if not reasons:
        reasons.append({"code": REASON_OK, "message": REASON_MESSAGES[REASON_OK], "detail": ""})

    return {
        "decision": decision,
        "active": False,
        "pending_author_approval": pending,
        "suggestion": request.get("suggestion"),
        "intensity": intensity,
        "reasons": reasons,
        "audit": audit,
    }


def apply_author_decision(
    proposal: Dict[str, Any],
    decision: str,
    author_id: str,
) -> Dict[str, Any]:
    """作者确认 / 撤回入口。

    - 仅接受待确认（pending_author_approval=True）的建议；
    - approve 后状态为 approved，仍不对外发布（published 恒 False）；
    - revoke 后状态为 revoked；
    - 作者对该建议拥有最终控制权，可随时撤回。
    """
    if not isinstance(proposal, dict):
        raise ValueError("proposal must be a dict")
    if decision not in ("approve", "revoke"):
        raise ValueError("decision must be 'approve' or 'revoke'")
    if not proposal.get("pending_author_approval"):
        raise ValueError("only a pending proposal can be decided by the author")

    audit = dict(proposal.get("audit", {}))
    audit["approved"] = decision == "approve"
    audit["published"] = False

    result = dict(proposal)
    result["pending_author_approval"] = False
    result["active"] = decision == "approve"
    result["decision"] = "approved" if decision == "approve" else "revoked"
    result["decided_by"] = author_id
    result["audit"] = audit
    return result
