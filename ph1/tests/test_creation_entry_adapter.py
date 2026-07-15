"""D-40 创作入口适配示例（[模拟] 既有入口）：离线端到端 unittest。

覆盖：
- 关闭时原行为不变（与 legacy_creation_entry 响应字典完全相等、无 guidance 键、不写 ledger）；
- 开启时挂起待作者确认、草稿不变、不发布；
- 作者接受 / 拒绝 / 撤回三条路径及各自对频率预算的影响；
- 跨作品隔离（计数、裁决、跨作品按 guidance_id 取用被拒）；
- 异常降级（评估器抛异常 / 返回跨作品工作号）→ blocked adapter_degraded，原草稿不变；
- 不得借适配器放宽安全字段（篡改 author_approval.required → 降级拒绝）；
- 沿 CLI 入口（--action demo 与 run/decide）跑端到端。

运行（在 ph1 目录下，PYTHONDONTWRITEBYTECODE=1）：
    python -m unittest tests.test_creation_entry_adapter -v
"""
from __future__ import annotations

import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
PH1 = HERE.parent
SRC = str(PH1 / "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

from story_engine import creation_entry_adapter_demo as demo  # noqa: E402
from story_engine import guidance_policy as gp  # noqa: E402

SCRIPT = PH1 / "src" / "story_engine" / "creation_entry_adapter_demo.py"
REQ = {"technique": "hook", "intensity": 0.3, "prohibited_use": None, "suggestion": "开篇悬念建议"}


class TestCreationEntryGuidanceAdapter(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="creation_adapter_test_")
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def _adapter(self, sub="state", **kw):
        return demo.CreationEntryGuidanceAdapter(self.tmp / sub, **kw)

    def test_01_disabled_returns_exact_legacy_response_and_no_side_effect(self):
        legacy = demo.legacy_creation_entry("W-001", "CH-001", REQ)
        adapter = self._adapter("disabled")
        self.assertFalse(adapter.base_policy["enabled"], "默认配置必须关闭")
        resp = adapter.create_chapter("W-001", "CH-001", REQ)
        self.assertEqual(resp, legacy)
        self.assertNotIn("guidance", resp)
        self.assertNotIn("guidance_id", resp)
        self.assertFalse((self.tmp / "disabled" / demo.STATE_FILE_NAME).exists(), "关闭时不得写账本")

    def test_02_disabled_does_not_call_evaluator(self):
        called = []

        def _eval(*a, **k):
            called.append(1)
            raise AssertionError("关闭态不应调用规则层")

        adapter = self._adapter("disabled2", evaluator=_eval)
        self.assertEqual(adapter.create_chapter("W-001", "CH-001", REQ), demo.legacy_creation_entry("W-001", "CH-001", REQ))
        self.assertEqual(called, [])

    def test_03_enabled_proposal_pending_and_draft_unchanged(self):
        legacy = demo.legacy_creation_entry("W-001", "CH-001", REQ)
        adapter = self._adapter("enabled", enable_demo_policy=True)
        resp = adapter.create_chapter("W-001", "CH-001", REQ)
        self.assertEqual(resp["draft"], legacy["draft"], "草稿正文不得被引导层改写")
        self.assertFalse(resp["published"])
        g = resp["guidance"]
        self.assertEqual(g["decision"], gp.PROPOSAL)
        self.assertTrue(g["pending_author_approval"])
        self.assertFalse(g["active"])
        self.assertEqual(g["audit"]["work_id"], "W-001")
        self.assertTrue(resp.get("guidance_id", "").startswith("g-"))

    def test_04_accept_reject_revoke_paths_and_budget_effects(self):
        adapter = self._adapter("paths", enable_demo_policy=True)
        r1 = adapter.create_chapter("W-001", "CH-001", REQ)
        acc = adapter.author_decide("W-001", r1["guidance_id"], "accept", "author-001")
        self.assertEqual(acc["status"], "approved")
        self.assertTrue(acc["result"]["active"])
        self.assertFalse(acc["result"]["audit"]["published"])
        # 同一作品同一章：预算 per_chapter=1 已用完 → 拒绝出建议
        r2 = adapter.create_chapter("W-001", "CH-001", REQ)
        self.assertEqual(r2["guidance"]["decision"], gp.BLOCKED)
        self.assertEqual(r2["guidance"]["audit"]["reason_codes"][-1], gp.REASON_FREQUENCY_EXCEEDED)
        self.assertNotIn("guidance_id", r2)
        # 撤回已接受提案 → active=False，预算释放，可再提案
        rev = adapter.author_decide("W-001", r1["guidance_id"], "revoke", "author-001")
        self.assertEqual(rev["status"], "revoked")
        self.assertFalse(rev["result"]["active"])
        self.assertFalse(rev["result"]["audit"]["published"])
        self.assertEqual(rev["result"]["revoked_by"], "author-001")
        r3 = adapter.create_chapter("W-001", "CH-001", REQ)
        self.assertEqual(r3["guidance"]["decision"], gp.PROPOSAL)
        # 拒绝挂起提案 → 不生效、不占预算
        rej = adapter.author_decide("W-001", r3["guidance_id"], "reject", "author-001")
        self.assertEqual(rej["status"], "rejected")
        self.assertFalse(rej["result"]["active"])
        self.assertTrue(rej["result"]["pending_author_approval"] is False)
        self.assertFalse(rej["result"]["audit"]["published"])
        r4 = adapter.create_chapter("W-001", "CH-001", REQ)
        self.assertEqual(r4["guidance"]["decision"], gp.PROPOSAL)

    def test_05_cross_work_isolation(self):
        adapter = self._adapter("iso", enable_demo_policy=True)
        r1 = adapter.create_chapter("W-001", "CH-001", REQ)
        adapter.author_decide("W-001", r1["guidance_id"], "accept", "author-001")
        self.assertEqual(adapter.create_chapter("W-001", "CH-001", REQ)["guidance"]["decision"], gp.BLOCKED)
        # 另一作品同章节同请求不受 W-001 已接受预算影响
        r2 = adapter.create_chapter("W-002", "CH-001", REQ)
        self.assertEqual(r2["guidance"]["decision"], gp.PROPOSAL)
        self.assertEqual(r2["guidance"]["audit"]["work_id"], "W-002")
        # 跨作品用 guidance_id 裁决被拒
        with self.assertRaises(KeyError):
            adapter.author_decide("W-002", r1["guidance_id"], "revoke", "author-002")
        with self.assertRaises(KeyError):
            adapter.author_decide("W-001", r2["guidance_id"], "accept", "author-001")
        # W-002 的拒绝不影响 W-001 的记录与预算
        adapter.author_decide("W-002", r2["guidance_id"], "reject", "author-002")
        acc_w1 = adapter.author_decide("W-001", r1["guidance_id"], "revoke", "author-001")
        self.assertEqual(acc_w1["status"], "revoked")

    def test_06_exception_degrades_fail_closed_without_breaking_entry(self):
        def _boom(*_a, **_k):
            raise RuntimeError("simulated failure")

        adapter = self._adapter("degraded", enable_demo_policy=True, evaluator=_boom)
        resp = adapter.create_chapter("W-009", "CH-001", REQ)
        self.assertEqual(resp["draft"], demo.legacy_creation_entry("W-009", "CH-001", REQ)["draft"])
        g = resp["guidance"]
        self.assertEqual(g["decision"], gp.BLOCKED)
        self.assertIsNone(g["suggestion"])
        self.assertFalse(g["active"])
        self.assertFalse(g["pending_author_approval"])
        self.assertEqual(g["reasons"][0]["code"], "adapter_degraded")
        self.assertNotIn("guidance_id", resp)
        self.assertFalse((self.tmp / "degraded" / demo.STATE_FILE_NAME).exists())

    def test_07_cross_work_evaluator_result_degrades(self):
        def _wrong_work(_req, policy, _ctx):
            res = copy.deepcopy(gp.evaluate_guidance(REQ, dict(policy, enabled=True, reader_facing_disclosure={"disclosure_text": "x", "disclosed_to_reader": True}), {}))
            res["audit"]["work_id"] = "W-OTHER"
            return res

        adapter = self._adapter("wrongwork", enable_demo_policy=True, evaluator=_wrong_work)
        resp = adapter.create_chapter("W-010", "CH-001", REQ)
        self.assertEqual(resp["guidance"]["decision"], gp.BLOCKED)
        self.assertEqual(resp["guidance"]["reasons"][0]["code"], "adapter_degraded")
        self.assertEqual(resp["guidance"]["reasons"][0]["detail"], "ValueError")

    def test_08_cannot_relax_safety_fields_via_adapter(self):
        raw = json.loads(demo.DEFAULT_CONFIG_PATH.read_text(encoding="utf-8"))
        raw["author_approval"]["required"] = False  # 篡改：试图取消作者确认
        bad_cfg = self.tmp / "bad_config.json"
        bad_cfg.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
        adapter = demo.CreationEntryGuidanceAdapter(self.tmp / "bad", config_path=bad_cfg, enable_demo_policy=True)
        resp = adapter.create_chapter("W-011", "CH-001", REQ)
        self.assertEqual(resp["guidance"]["decision"], gp.BLOCKED)
        self.assertEqual(resp["guidance"]["reasons"][0]["code"], "adapter_degraded")
        # 默认真实配置未被启用逻辑写回
        self.assertFalse(json.loads(demo.DEFAULT_CONFIG_PATH.read_text(encoding="utf-8"))["enabled"])

    def test_09_undisclosed_enabled_policy_blocks(self):
        adapter = self._adapter("undisclosed", enable_demo_policy=True)
        # 关闭演示覆盖，仅把 enabled 改 true、但披露仍为默认 false：规则层仍应拒绝
        adapter.enable_demo_policy = False
        adapter.base_policy = copy.deepcopy(adapter.base_policy)
        adapter.base_policy["enabled"] = True
        resp = adapter.create_chapter("W-012", "CH-001", REQ)
        self.assertEqual(resp["guidance"]["decision"], gp.BLOCKED)
        self.assertIn(gp.REASON_DISCLOSURE_NOT_MADE, resp["guidance"]["audit"]["reason_codes"])
        self.assertNotIn("guidance_id", resp)

    def test_11_author_decide_corrupt_ledger_degrades_and_preserves_file(self):
        adapter = self._adapter("corrupt", enable_demo_policy=True)
        r1 = adapter.create_chapter("W-001", "CH-001", REQ)
        gid = r1["guidance_id"]
        ledger_path = self.tmp / "corrupt" / demo.STATE_FILE_NAME
        original_bytes = ledger_path.read_bytes()
        # 损坏账本：不是合法 JSON
        ledger_path.write_text("{broken", encoding="utf-8")
        res = adapter.author_decide("W-001", gid, "accept", "author-001")
        self.assertEqual(res["status"], "degraded")
        self.assertIs(res["applied"], False)
        self.assertIsNone(res["result"])
        self.assertEqual(res["reason"]["code"], "ledger_corrupt")
        self.assertEqual(res["reason"]["detail"], "JSONDecodeError")
        self.assertEqual(ledger_path.read_text(encoding="utf-8"), "{broken", "损坏账本不得被覆盖或重建")
        # 恢复账本后原记录仍在，可以正常接受（未丢失、未误接受）
        ledger_path.write_bytes(original_bytes)
        acc = adapter.author_decide("W-001", gid, "accept", "author-001")
        self.assertEqual(acc["status"], "approved")
        self.assertIs(acc["applied"], True)

    def test_12_author_decide_invalid_ledger_shape_degrades(self):
        adapter = self._adapter("badshape", enable_demo_policy=True)
        r1 = adapter.create_chapter("W-001", "CH-001", REQ)
        ledger_path = self.tmp / "badshape" / demo.STATE_FILE_NAME
        ledger_path.write_text(json.dumps({"schema": "adapter-demo-v1", "works": []}), encoding="utf-8")
        before = ledger_path.read_bytes()
        res = adapter.author_decide("W-001", r1["guidance_id"], "accept", "author-001")
        self.assertEqual(res["status"], "degraded")
        self.assertEqual(res["reason"]["code"], "ledger_corrupt")
        self.assertEqual(res["reason"]["detail"], "ValueError")
        self.assertEqual(ledger_path.read_bytes(), before, "结构非法账本不得被覆盖")

    def test_13_author_decide_save_failure_degrades_without_losing_records(self):
        adapter = self._adapter("savefail", enable_demo_policy=True)
        r1 = adapter.create_chapter("W-001", "CH-001", REQ)
        r2 = adapter.create_chapter("W-002", "CH-001", REQ)
        ledger_path = self.tmp / "savefail" / demo.STATE_FILE_NAME
        before = ledger_path.read_bytes()
        real_replace = demo.os.replace

        def _fail_replace(*_a, **_k):
            raise OSError("simulated disk failure")

        demo.os.replace = _fail_replace
        try:
            res = adapter.author_decide("W-001", r1["guidance_id"], "accept", "author-001")
        finally:
            demo.os.replace = real_replace
        self.assertEqual(res["status"], "degraded")
        self.assertIs(res["applied"], False)
        self.assertIsNone(res["result"])
        self.assertEqual(res["reason"]["code"], "ledger_save_failed")
        self.assertEqual(res["reason"]["detail"], "OSError")
        self.assertEqual(ledger_path.read_bytes(), before, "保存失败后磁盘账本必须仍是旧状态")
        self.assertFalse((ledger_path.parent / (demo.STATE_FILE_NAME.replace(".json", ".tmp"))).exists(), "临时文件应清理")
        state = json.loads(ledger_path.read_text(encoding="utf-8"))
        w1 = state["works"]["W-001"]
        self.assertEqual(w1["proposals"][r1["guidance_id"]]["status"], "pending", "未被误接受")
        self.assertEqual(w1["approved_total"], 0)
        self.assertEqual(state["works"]["W-002"]["proposals"][r2["guidance_id"]]["status"], "pending", "其他作品记录未丢失")
        # 故障恢复后可重试，原记录仍有效
        acc = adapter.author_decide("W-001", r1["guidance_id"], "accept", "author-001")
        self.assertEqual(acc["status"], "approved")
        self.assertIs(acc["applied"], True)
        state_after = json.loads(ledger_path.read_text(encoding="utf-8"))
        self.assertEqual(state_after["works"]["W-002"]["proposals"][r2["guidance_id"]]["status"], "pending", "W-002 的挂起建议记录仍在")
        self.assertEqual(state_after["works"]["W-001"]["proposals"][r1["guidance_id"]]["status"], "approved")
        self.assertEqual(state_after["works"]["W-001"]["approved_total"], 1)

    def test_14_author_decide_state_misuse_stays_explicit(self):
        adapter = self._adapter("misuse", enable_demo_policy=True)
        r1 = adapter.create_chapter("W-001", "CH-001", REQ)
        with self.assertRaises(ValueError):
            adapter.author_decide("W-001", r1["guidance_id"], "approve", "author-001")  # 非法动作名
        with self.assertRaises(KeyError):
            adapter.author_decide("W-001", "g-doesnotexist", "accept", "author-001")
        adapter.author_decide("W-001", r1["guidance_id"], "accept", "author-001")
        with self.assertRaises(ValueError):
            adapter.author_decide("W-001", r1["guidance_id"], "accept", "author-001")  # 重复接受被拒
        with self.assertRaises(ValueError):
            adapter.author_decide("W-001", r1["guidance_id"], "reject", "author-001")  # 已接受不可改为拒绝

    def test_10_cli_demo_and_run_decide_end_to_end(self):
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        demo_proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--action", "demo"],
            cwd=str(PH1), capture_output=True, text=True, encoding="utf-8", env=env, timeout=60,
        )
        self.assertEqual(demo_proc.returncode, 0, demo_proc.stderr)
        payload = json.loads(demo_proc.stdout)
        self.assertTrue(payload["ok"], json.dumps(payload, ensure_ascii=False))
        self.assertTrue(all(payload["steps"].values()))

        state = self.tmp / "cli_state"
        run1 = subprocess.run(
            [sys.executable, str(SCRIPT), "--action", "run", "--enabled",
             "--work-id", "W-CLI", "--chapter-id", "CH-1", "--state-dir", str(state)],
            cwd=str(PH1), capture_output=True, text=True, encoding="utf-8", env=env, timeout=60,
        )
        self.assertEqual(run1.returncode, 0, run1.stderr)
        out1 = json.loads(run1.stdout)
        self.assertEqual(out1["guidance"]["decision"], gp.PROPOSAL)
        gid = out1["guidance_id"]
        dec = subprocess.run(
            [sys.executable, str(SCRIPT), "--action", "decide", "--work-id", "W-CLI",
             "--guidance-id", gid, "--decision", "accept", "--state-dir", str(state)],
            cwd=str(PH1), capture_output=True, text=True, encoding="utf-8", env=env, timeout=60,
        )
        self.assertEqual(dec.returncode, 0, dec.stderr)
        self.assertEqual(json.loads(dec.stdout)["status"], "approved")
        run2 = subprocess.run(
            [sys.executable, str(SCRIPT), "--action", "run", "--enabled",
             "--work-id", "W-CLI", "--chapter-id", "CH-1", "--state-dir", str(state)],
            cwd=str(PH1), capture_output=True, text=True, encoding="utf-8", env=env, timeout=60,
        )
        self.assertEqual(run2.returncode, 0, run2.stderr)
        self.assertEqual(json.loads(run2.stdout)["guidance"]["decision"], gp.BLOCKED)


if __name__ == "__main__":
    unittest.main()