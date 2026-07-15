"""D-40 读者引导策略与作者自主：离线 unittest（纯标准库，确定性，无网络/时间依赖）。

覆盖：
- D-40 扩展 schema 关键字子集检查、positive/negative fixtures 契约校验；
- 规则模块 evaluate_guidance / apply_author_decision 全部分支；
- 回归：v1.0 核心 17 个 schema 关键字、positive fixtures 与既有 negative cases 全部通过。

运行（在 ph1 目录下）：
    python -m unittest tests.test_reader_guidance -v
"""
from __future__ import annotations

import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PH1 = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(PH1, "src"))

from story_engine import guidance_policy  # noqa: E402
from story_engine.schema_validator import (  # noqa: E402
    check_schema_keywords,
    load_json,
    validate,
)

CORE_SCHEMA_DIR = os.path.join(PH1, "schemas", "v1.0")
EXT_SCHEMA_DIR = os.path.join(CORE_SCHEMA_DIR, "extensions")
CORE_FIXTURE_DIR = os.path.join(PH1, "data", "fixtures", "contracts")
EXT_FIXTURE_DIR = os.path.join(CORE_FIXTURE_DIR, "extensions")
CONFIG_PATH = os.path.join(PH1, "configs", "reader_guidance_v1.json")


def _load_json(path):
    return load_json(path)


def _valid_enabled_policy() -> dict:
    """一份开启状态、已披露、字段齐全的 D-40 策略（用于规则分支测试）。"""
    policy = _load_json(os.path.join(EXT_FIXTURE_DIR, "positive", "D-40.json"))
    policy["enabled"] = True
    policy["reader_facing_disclosure"] = {
        "disclosure_text": "公开叙事设计说明",
        "disclosed_to_reader": True,
    }
    policy["author_approval"] = {"required": True, "scope": "per_suggestion"}
    policy["degrade_policy"] = "downgrade_intensity"
    return policy


class TestCoreSchemaRegression(unittest.TestCase):
    """回归：既有 17 个 schema 与 fixtures 不得被本版本增量破坏。"""

    def test_core_schemas_keywords_and_fixtures(self):
        index = _load_json(os.path.join(CORE_SCHEMA_DIR, "index.json"))
        core_neg = _load_json(os.path.join(CORE_FIXTURE_DIR, "negative_cases.json"))
        neg_by_schema: dict = {}
        for case in core_neg["cases"]:
            neg_by_schema.setdefault(case["schema"], []).append(case)

        self.assertEqual(len(index["objects"]), 17, "核心 schema 数量应为 17")
        for obj in index["objects"]:
            sid = obj["object_id"]
            schema_path = os.path.join(CORE_SCHEMA_DIR, obj["file"])
            schema = _load_json(schema_path)
            bad = check_schema_keywords(schema)
            self.assertEqual(bad, [], f"{sid} 使用了不支持的 schema 关键字: {bad}")

            positive = _load_json(os.path.join(CORE_FIXTURE_DIR, "positive", f"{sid}.json"))
            errs = validate(positive, schema)
            self.assertEqual(errs, [], f"{sid} positive fixture 未通过: {errs}")

            for case in neg_by_schema.get(sid, []):
                errs = validate(case["instance"], schema)
                kws = {e["keyword"] for e in errs}
                self.assertTrue(errs, f"{case['case_id']} 应被拒绝")
                self.assertIn(case["expected_keyword"], kws,
                              f"{case['case_id']} 期望关键字 {case['expected_keyword']}, 实际 {sorted(kws)}")


class TestD40SchemaFixtures(unittest.TestCase):
    """D-40 扩展 schema 与 fixtures 契约校验。"""

    def test_extension_index_lists_d40(self):
        ext_index = _load_json(os.path.join(EXT_SCHEMA_DIR, "index.json"))
        ids = [o["object_id"] for o in ext_index["objects"]]
        self.assertEqual(ids, ["D-40"])

    def test_d40_schema_keywords_supported(self):
        schema = _load_json(os.path.join(EXT_SCHEMA_DIR, "D-40.ReaderGuidancePolicy.schema.json"))
        bad = check_schema_keywords(schema)
        self.assertEqual(bad, [], f"D-40 schema 使用了不支持的关键字: {bad}")

    def test_d40_positive_fixture_valid(self):
        schema = _load_json(os.path.join(EXT_SCHEMA_DIR, "D-40.ReaderGuidancePolicy.schema.json"))
        positive = _load_json(os.path.join(EXT_FIXTURE_DIR, "positive", "D-40.json"))
        errs = validate(positive, schema)
        self.assertEqual(errs, [], f"D-40 positive fixture 未通过: {errs}")

    def test_d40_negative_cases_rejected(self):
        schema = _load_json(os.path.join(EXT_SCHEMA_DIR, "D-40.ReaderGuidancePolicy.schema.json"))
        doc = _load_json(os.path.join(EXT_FIXTURE_DIR, "negative_cases_D-40.json"))
        self.assertGreaterEqual(len(doc["cases"]), 8, "负例应至少 8 条")
        for case in doc["cases"]:
            errs = validate(case["instance"], schema)
            kws = {e["keyword"] for e in errs}
            self.assertTrue(errs, f"{case['case_id']} 应被拒绝")
            self.assertIn(case["expected_keyword"], kws,
                          f"{case['case_id']} 期望 {case['expected_keyword']}, 实际 {sorted(kws)}")

    def test_default_config_is_safe_and_valid(self):
        schema = _load_json(os.path.join(EXT_SCHEMA_DIR, "D-40.ReaderGuidancePolicy.schema.json"))
        config = _load_json(CONFIG_PATH)
        errs = validate(config, schema)
        self.assertEqual(errs, [], f"默认配置未通过 schema: {errs}")
        self.assertFalse(config["enabled"], "默认配置必须关闭引导开关")
        self.assertTrue(config["author_approval"]["required"])


class TestGuidancePolicyRules(unittest.TestCase):
    """规则模块分支覆盖。"""

    def _request(self, **overrides) -> dict:
        req = {"technique": "hook", "intensity": 0.5, "suggestion": "开篇设置悬念"}
        req.update(overrides)
        return req

    def test_disabled_policy_blocks(self):
        policy = _valid_enabled_policy()
        policy["enabled"] = False
        result = guidance_policy.evaluate_guidance(self._request(), policy)
        self.assertEqual(result["decision"], guidance_policy.BLOCKED)
        self.assertFalse(result["active"])
        self.assertIn(guidance_policy.REASON_DISABLED, result["audit"]["reason_codes"])
        self.assertFalse(result["audit"]["published"])

    def test_valid_proposal_pending_author_approval(self):
        policy = _valid_enabled_policy()
        result = guidance_policy.evaluate_guidance(self._request(), policy)
        self.assertEqual(result["decision"], guidance_policy.PROPOSAL)
        self.assertTrue(result["pending_author_approval"])
        self.assertFalse(result["active"])
        self.assertFalse(result["audit"]["published"])
        self.assertTrue(result["audit"]["disclosed_to_reader"])
        self.assertIn(guidance_policy.REASON_AUTHOR_APPROVAL_REQUIRED,
                      result["audit"]["reason_codes"])

    # --- M-2 披露闸门 ---

    def test_disclosure_false_blocked(self):
        policy = _valid_enabled_policy()
        policy["reader_facing_disclosure"]["disclosed_to_reader"] = False
        result = guidance_policy.evaluate_guidance(self._request(), policy)
        self.assertEqual(result["decision"], guidance_policy.BLOCKED)
        self.assertIn(guidance_policy.REASON_DISCLOSURE_NOT_MADE,
                      result["audit"]["reason_codes"])
        self.assertFalse(result["audit"]["disclosed_to_reader"])

    def test_disclosure_missing_field_blocked(self):
        policy = _valid_enabled_policy()
        policy.pop("reader_facing_disclosure")
        result = guidance_policy.evaluate_guidance(self._request(), policy)
        self.assertEqual(result["decision"], guidance_policy.BLOCKED)
        # schema 先拦截为 policy_invalid；代码层兜底原因码为 disclosure_not_made，二者均 fail-closed
        self.assertTrue(
            {guidance_policy.REASON_POLICY_INVALID,
             guidance_policy.REASON_DISCLOSURE_NOT_MADE}
            & set(result["audit"]["reason_codes"]))
        self.assertIsNone(result["audit"]["disclosed_to_reader"])

    def test_disclosure_empty_text_blocked(self):
        policy = _valid_enabled_policy()
        policy["reader_facing_disclosure"]["disclosure_text"] = "   "
        result = guidance_policy.evaluate_guidance(self._request(), policy)
        self.assertEqual(result["decision"], guidance_policy.BLOCKED)
        self.assertIn(guidance_policy.REASON_DISCLOSURE_NOT_MADE,
                      result["audit"]["reason_codes"])

    # --- 技术与禁止用途 ---

    def test_technique_not_allowed_blocked(self):
        policy = _valid_enabled_policy()
        result = guidance_policy.evaluate_guidance(self._request(technique="dopamine_loop"), policy)
        self.assertEqual(result["decision"], guidance_policy.BLOCKED)
        self.assertIn(guidance_policy.REASON_PROHIBITED_TECHNIQUE,
                      result["audit"]["reason_codes"])

    def test_unknown_technique_blocked(self):
        policy = _valid_enabled_policy()
        result = guidance_policy.evaluate_guidance(self._request(technique="hypnosis"), policy)
        self.assertEqual(result["decision"], guidance_policy.BLOCKED)
        self.assertIn(guidance_policy.REASON_TECHNIQUE_NOT_ALLOWED,
                      result["audit"]["reason_codes"])

    def test_prohibited_use_blocked(self):
        policy = _valid_enabled_policy()
        req = self._request(prohibited_use="steer_to_unwanted_purchase")
        result = guidance_policy.evaluate_guidance(req, policy)
        self.assertEqual(result["decision"], guidance_policy.BLOCKED)
        self.assertIn(guidance_policy.REASON_PROHIBITED_USE, result["audit"]["reason_codes"])

    def test_unknown_prohibited_use_blocked(self):
        policy = _valid_enabled_policy()
        req = self._request(prohibited_use="not_a_registered_use")
        result = guidance_policy.evaluate_guidance(req, policy)
        self.assertEqual(result["decision"], guidance_policy.BLOCKED)
        self.assertIn(guidance_policy.REASON_PROHIBITED_USE_UNKNOWN,
                      result["audit"]["reason_codes"])

    # --- M-1 degrade_policy 分支 ---

    def test_intensity_over_cap_degrades_when_downgrade_intensity(self):
        policy = _valid_enabled_policy()
        policy["intensity_cap"] = 0.4
        result = guidance_policy.evaluate_guidance(self._request(intensity=0.9), policy)
        self.assertEqual(result["decision"], guidance_policy.DEGRADED_PROPOSAL)
        self.assertAlmostEqual(result["intensity"], 0.4)
        self.assertIn(guidance_policy.REASON_INTENSITY_OVER_CAP,
                      result["audit"]["reason_codes"])
        self.assertTrue(result["pending_author_approval"])

    def test_no_suggestion_policy_blocks_over_cap(self):
        policy = _valid_enabled_policy()
        policy["degrade_policy"] = "no_suggestion"
        policy["intensity_cap"] = 0.4
        result = guidance_policy.evaluate_guidance(self._request(intensity=0.9), policy)
        self.assertEqual(result["decision"], guidance_policy.BLOCKED)
        self.assertIn(guidance_policy.REASON_INTENSITY_OVER_CAP,
                      result["audit"]["reason_codes"])
        self.assertIsNone(result["suggestion"])

    def test_invalid_degrade_policy_fail_closed(self):
        policy = _valid_enabled_policy()
        policy["degrade_policy"] = "maybe_later"
        result = guidance_policy.evaluate_guidance(self._request(), policy)
        self.assertEqual(result["decision"], guidance_policy.BLOCKED)
        # schema 枚举先拦截为 policy_invalid；代码层兜底原因码为 degrade_policy_invalid
        self.assertTrue(
            {guidance_policy.REASON_POLICY_INVALID,
             guidance_policy.REASON_DEGRADE_POLICY_INVALID}
            & set(result["audit"]["reason_codes"]))

    def test_frequency_budget_exceeded_blocked(self):
        policy = _valid_enabled_policy()
        ctx = {"recent_per_chapter": 1, "recent_per_10k_words": 0}
        result = guidance_policy.evaluate_guidance(self._request(), policy, ctx)
        self.assertEqual(result["decision"], guidance_policy.BLOCKED)
        self.assertIn(guidance_policy.REASON_FREQUENCY_EXCEEDED,
                      result["audit"]["reason_codes"])

    def test_invalid_policy_fail_closed(self):
        policy = _valid_enabled_policy()
        policy.pop("policy_id")
        result = guidance_policy.evaluate_guidance(self._request(), policy)
        self.assertEqual(result["decision"], guidance_policy.BLOCKED)
        self.assertIn(guidance_policy.REASON_POLICY_INVALID, result["audit"]["reason_codes"])
        self.assertTrue(result["schema_errors"])

    def test_missing_request_field_fail_closed(self):
        policy = _valid_enabled_policy()
        result = guidance_policy.evaluate_guidance(self._request(intensity=None), policy)
        self.assertEqual(result["decision"], guidance_policy.BLOCKED)
        self.assertIn(guidance_policy.REASON_MISSING_FIELD, result["audit"]["reason_codes"])

    def test_validate_policy(self):
        positive = _load_json(os.path.join(EXT_FIXTURE_DIR, "positive", "D-40.json"))
        self.assertEqual(guidance_policy.validate_policy(positive), [])
        bad = dict(positive)
        bad["enabled"] = "yes"
        errs = guidance_policy.validate_policy(bad)
        self.assertTrue(errs)

    def test_author_approve_and_revoke(self):
        policy = _valid_enabled_policy()
        proposal = guidance_policy.evaluate_guidance(self._request(), policy)
        approved = guidance_policy.apply_author_decision(proposal, "approve", "author-001")
        self.assertEqual(approved["decision"], "approved")
        self.assertTrue(approved["active"])
        self.assertFalse(approved["pending_author_approval"])
        self.assertFalse(approved["audit"]["published"])

        revoked = guidance_policy.apply_author_decision(proposal, "revoke", "author-001")
        self.assertEqual(revoked["decision"], "revoked")
        self.assertFalse(revoked["active"])

    def test_author_decision_rejects_non_pending(self):
        policy = _valid_enabled_policy()
        proposal = guidance_policy.evaluate_guidance(self._request(), policy)
        decided = guidance_policy.apply_author_decision(proposal, "approve", "author-001")
        with self.assertRaises(ValueError):
            guidance_policy.apply_author_decision(decided, "revoke", "author-001")

    def test_no_outbound_publish_action(self):
        policy = _valid_enabled_policy()
        result = guidance_policy.evaluate_guidance(self._request(), policy)
        self.assertNotIn("publish", result)
        self.assertFalse(result["audit"]["published"])
        self.assertFalse(result["audit"].get("sent_to_external", False))


if __name__ == "__main__":
    unittest.main(verbosity=2)
