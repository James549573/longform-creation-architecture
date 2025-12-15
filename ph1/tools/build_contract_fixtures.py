"""Build positive/negative contract fixtures for the 17 PH1 core objects."""
from __future__ import annotations

import copy
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from story_engine.schema_validator import validate  # noqa: E402

POS_DIR = os.path.join(ROOT, "data", "fixtures", "contracts", "positive")
NEG_FILE = os.path.join(ROOT, "data", "fixtures", "contracts", "negative_cases.json")


def positive_objects():
    return {
        "D-01": {
            "intent_id": "INT-001",
            "raw_seed": "一个普通人回到1991年，从县城供销社柜台做起。",
            "mode": "original_fiction",
            "genre_tags": ["历史商业成长"],
            "constraints": {"hard": ["主角没有预知能力，只有时代常识"],
                            "soft": ["第三人称限知"],
                            "forbidden": ["不套用现有小说人物与情节"]},
            "constraint_ref": "AC-001",
            "length_target": "80-120万字",
            "pov": "third_limited",
            "assumptions": [{"text": "主角陈启明为虚构人物", "confidence": 1.0,
                             "reversible": True, "decided_by": "author"}],
            "status": "clarified",
            "schema_version": "1.0",
        },
        "D-02": {
            "value_id": "RVP-001",
            "intent_id": "INT-001",
            "audience_hypothesis": ["喜欢小人物在真实约束下靠算账和韧性翻身的读者"],
            "contract": {
                "core_experience": ["在资源极少的条件下抓住时代缝隙"],
                "must_have": ["真实的1991年县城商业约束", "每一次获利都有代价与风险"],
                "delight": ["账算得清、人情看得透的反转"],
                "taboo": ["凭空暴富", "无视时代制度约束"],
            },
            "expectation_gaps": [{"gap": "多数年代文忽略供销社柜台承包的真实门槛",
                                  "scope": "开篇三章", "confidence": 0.4,
                                  "source": "prior"}],
            "confidence": 0.6,
            "evidence_refs": ["INT-001"],
            "schema_version": "1.0",
        },
        "D-03": {
            "theme_id": "THM-001",
            "intent_id": "INT-001",
            "genre_contract": ["历史商业成长", "小人物经营流"],
            "emotional_rewards": ["以弱胜强的踏实感", "绝境中算清一笔账的爽感"],
            "cognitive_rewards": ["看懂1991年县城商业的约束与机会"],
            "social_rewards": ["获得同行与读者的尊重"],
            "forbidden_moves": ["预知彩票", "无成本暴富", "降智对手"],
            "tensions": ["爽感与真实约束的平衡"],
            "evidence_refs": ["RVP-001"],
            "schema_version": "1.0",
        },
        "D-06": {
            "world_id": "W-1991",
            "period": {"start": "1991-03", "calendar": "公历", "region": "虚构的澄江县"},
            "rules": [{"rule_id": "WR-01", "type": "economic",
                       "text": "县城供销社试行柜台承包，押金与租金由县社核定",
                       "effects": ["柜台承包需缴押金", "赊货须经主任签字"],
                       "confidence": 0.6, "historical_refs": ["HIST-01"]}],
            "places": [{"place_id": "PLC-01", "name": "澄江县供销社",
                        "attributes": {"note": "虚构地点"}},
                       {"place_id": "PLC-02", "name": "供销社后院办公室",
                        "attributes": {"note": "虚构地点"}}],
            "organizations": [{"org_id": "ORG-01", "name": "澄江县供销社",
                               "interests": ["清理滞销库存", "完成承包试点"],
                               "resources": {"cash": 5000}}],
            "resource_ledger": {"currency": "CNY", "balances": {"ORG-01": 5000, "CH-001": 320}},
            "historical_facts": [{"fact_id": "HIST-01", "text": "1991年价格双轨制仍在过渡",
                                  "status": "true_pending", "visible_to_characters": True,
                                  "source_refs": ["TODO-VERIFY"]}],
            "fictional_disclosures": [{"id": "FD-01", "text": "澄江县及全部人物、商号均为虚构"}],
            "version": 1,
            "schema_version": "1.0",
        },
        "D-07": {
            "char_id": "CH-001",
            "name": "陈启明",
            "role": "protagonist",
            "identity": {"age": 24, "origin": "澄江县青石镇", "occupation": "供销社临时工",
                         "social_standing": "临时工", "family": "母亲在食堂帮工，妹妹在读中学"},
            "values": [{"value": "让家人过上体面生活", "weight": 0.9},
                       {"value": "不欠人情账", "weight": 0.7}],
            "goals": [{"goal_id": "G-001", "level": "arc", "text": "承包日化柜台并还清赊销",
                       "status": "active"}],
            "desires": ["摆脱临时工身份"],
            "resources": {"cash": 320, "credit_line": 0, "network": ["阿坤"],
                          "information": ["青鸟洗发水在百货大楼卖得动"]},
            "capabilities": [{"skill": "心算与盘点", "level": 0.8, "cost": "依赖纸笔，熬夜会出错"}],
            "limitations": ["没有本钱", "不懂正式账务"],
            "beliefs_ref": ["BLF-030"],
            "misbeliefs": ["周德贵肯赊货是看他可怜"],
            "relationships": [{"to": "CH-002", "type": "上下级", "trust": 0.35,
                              "fear": 0.4, "leverage": 0.5}],
            "behavioral_tendencies": ["遇事先算账", "被逼到墙角才冒险"],
            "risk_preference": {"type": "loss_averse_backed_into_corner",
                                "loss_aversion": 0.7, "note": "输不起但敢押上柜台"},
            "commitments": [{"promise_id": "PRM-001", "to": "CH-002",
                             "text": "三十天内还清八百元货款", "due": "1991-04-10"}],
            "history": [{"event_id": "EV-0042", "chapter": 3, "summary": "签下赊销借款单"}],
            "sim_level": "CHAR-T2_utility",
            "change_log": [{"chapter": 3, "change": "现金320元降至20元",
                            "cause_event": "EV-0042", "cost": "押金300元"}],
            "schema_version": "1.0",
        },
        "D-08": {
            "edge_id": "EDGE-001",
            "from": "CH-001",
            "to": "CH-002",
            "type": "上下级",
            "trust": 0.35,
            "fear": 0.4,
            "leverage": 0.5,
            "debt": "赊销货款800元",
            "notes": "周德贵掌握柜台与货源审批",
            "last_event": "EV-0042",
            "version": 1,
            "schema_version": "1.0",
        },
        "D-09": {
            "drive_id": "DRV-001",
            "type": "resource_race",
            "statement": "陈启明必须在三十天内卖掉八百元青鸟洗化货并还清本息",
            "stakes": {"win": "留下柜台并赚到第一笔本钱",
                       "lose": "押金没收，回仓库搬货抵债"},
            "clock": {"kind": "deadline", "due": "1991-04-10", "visible_to_reader": True},
            "linked_characters": ["CH-001", "CH-002"],
            "linked_promises": ["PRM-001"],
            "intensity": 0.82,
            "credibility": 0.8,
            "freshness": 0.9,
            "last_escalated_chapter": 3,
            "expiry_policy": "resolve_or_transform_before_deadline",
            "status": "active",
            "origin_event": "EV-0042",
            "schema_version": "1.0",
        },
        "D-13": {
            "chapter_plan_id": "CP-003",
            "work_id": "W-001",
            "chapter_no": 3,
            "must_change": [{"dimension": "resource",
                             "description": "陈启明现金降至20元并背负800元货款",
                             "min_delta": 0.5}],
            "banned": [{"pattern": "时间一分一秒地过去", "evidence_ref": "CH-002"}],
            "exit_conditions": ["赊销协议签署并留有书面借据"],
            "scene_specs": ["SC-007"],
            "forecast_state_delta": 0.6,
            "status": "planned",
            "schema_version": "1.0",
        },
        "D-14": {
            "scene_id": "SC-007",
            "chapter_no": 3,
            "order": 1,
            "pov": "CH-001",
            "time": "1991-03-11T19:30",
            "place": "PLC-002",
            "cast": ["CH-001", "CH-002"],
            "purpose": "陈启明以柜台承包方案换得八百元赊销",
            "must_change": [{"dimension": "resource",
                             "description": "签下800元、30天、月息1.5%的赊销协议",
                             "min_delta": 0.5}],
            "conflict_source": "goal_vs_resource",
            "visible_facts": ["F-0091"],
            "forbidden_leaks": ["F-0088"],
            "target_words": 1250,
            "exit_condition": "协议签署并盖章",
            "beats": ["BEAT-001"],
            "schema_version": "1.0",
        },
        "D-17": {
            "eval_id": "EVAL-0001",
            "target_type": "scene",
            "target_id": "SC-007",
            "rubric_version": "rubric-0.1",
            "policy_version": "POL-0001",
            "hard_violations": [{"rule_id": "R-KNOWLEDGE-LEAK",
                                 "evidence": "fixture", "severity": "high"}],
            "scores": {"language": 0.78, "plot": 0.74, "reader_psychology": 0.81,
                       "long_term_narrative": 0.72},
            "confidence": 0.62,
            "reviewers": [{"type": "rule"}, {"type": "llm", "model_id": "stub-v0"}],
            "disagreement": {"pairwise": 0.1, "flip_rate": 0.05},
            "evidence_refs": ["DRAFT-E4-DEV-01-v1"],
            "gate_result": "pass",
            "schema_version": "1.0",
        },
        "D-18": {
            "fact_id": "F-0091",
            "world_id": "W-1991",
            "statement": "周德贵同意向陈启明赊销日化货800元，账期30天，月息1.5%",
            "valid_from": "1991-03-11T19:30",
            "status": "true",
            "source_event": "EV-0042",
            "truth_scope": "objective",
            "tags": ["商业", "赊销"],
            "spoiler_level": 1,
            "schema_version": "1.0",
        },
        "D-19": {
            "belief_id": "BLF-030",
            "char_id": "CH-001",
            "fact_id": "F-0091",
            "content": "周德贵肯赊货是要利用我清旧账，没安好心",
            "truth_value": False,
            "confidence": 0.55,
            "source": "inferred",
            "acquired_at": "1991-03-11T19:35",
            "source_event": "EV-0042",
            "visibility": "private",
            "revisable_by": ["EV-0050"],
            "emotional_weight": 0.6,
            "status": "active",
            "schema_version": "1.0",
        },
        "D-20": {
            "event_id": "EV-0042",
            "world_id": "W-1991",
            "type": "credit_agreement",
            "story_time": "1991-03-11T19:30",
            "sequence": 42,
            "actor": "CH-002",
            "participants": ["CH-001", "CH-002"],
            "witnesses": ["CH-001", "CH-002"],
            "location": "PLC-002",
            "causes": ["G-002", "DRV-001"],
            "effects": [
                {"fact_id": "F-0091", "op": "create_fact",
                 "payload": {"statement": "赊销800元，账期30天，月息1.5%"}},
                {"op": "update_edge", "payload": {"from": "CH-001", "to": "CH-002"}},
            ],
            "irreversible": False,
            "visibility": "private",
            "canonical": True,
            "source_text_ref": "SC-007#p4",
            "schema_version": "1.0",
        },
        "D-22": {
            "reader_state_id": "RS-001",
            "work_id": "W-001",
            "up_to_chapter": 3,
            "reader_known_facts": ["F-0088", "F-0091"],
            "open_questions": ["PRM-002"],
            "suspicions": [{"promise_id": "PRM-001", "level": 0.4}],
            "reader_emotion_curve": [{"chapter": 3, "valence": 0.1, "arousal": 0.6}],
            "source_text_refs": ["SC-007", "SC-008"],
            "schema_version": "1.0",
        },
        "D-24": {
            "decision_id": "DEC-001",
            "actor": "author",
            "decision_type": "author_override",
            "inputs": ["EVAL-0001"],
            "options": [{"id": "accept", "summary": "接受修复稿"},
                        {"id": "reject", "summary": "退回重写"}],
            "chosen": "accept",
            "reason": "作者审阅后接受修复稿，并确认赊销关键事实未变",
            "confidence": 0.8,
            "reversible": True,
            "created_at": "2026-07-10T01:30:00+08:00",
            "schema_version": "1.0",
        },
        "D-36": {
            "ledger_id": "LED-0001",
            "trace_id": "TRACE-0001",
            "task_ref": "E4-DRYRUN-DEV-01",
            "module_id": "M-10",
            "model_id": "offline-rule-engine",
            "model_version": "v0.1.0",
            "prompt_version": "none",
            "policy_version": "POL-0001",
            "tokens_in": 0,
            "tokens_out": 0,
            "cached": False,
            "cost_rmb": 0.0,
            "timestamp": "2026-07-10T01:30:00+08:00",
            "schema_version": "1.0",
        },
        "D-38": {
            "revision_id": "REV-0001",
            "world_id": "W-1991",
            "targets": ["F-0091"],
            "old_values": [{"statement": "旧值"}],
            "new_values": [{"statement": "新值"}],
            "reason": "作者更正表述",
            "actor": "author",
            "affected_chapters": [3],
            "needs_rebuild": True,
            "created_at": "2026-07-10T01:30:00+08:00",
            "schema_version": "1.0",
        },
    }


def negative_specs(valid):
    """List of (schema_key, slug, description, expected_keyword, instance)."""
    cases = []

    def add(key, slug, desc, kw, mutate):
        inst = copy.deepcopy(valid[key])
        mutate(inst)
        cases.append({"case_id": f"NEG-{key}-{slug}", "schema": key,
                      "description": desc, "expected_keyword": kw, "instance": inst})

    first_required = {
        "D-01": "raw_seed", "D-02": "contract", "D-03": "genre_contract",
        "D-06": "period", "D-07": "history", "D-08": "last_event", "D-09": "stakes",
        "D-13": "must_change", "D-14": "forbidden_leaks", "D-17": "hard_violations",
        "D-18": "source_event", "D-19": "visibility", "D-20": "effects",
        "D-22": "open_questions", "D-24": "created_at", "D-36": "timestamp",
        "D-38": "targets",
    }
    for key, field in first_required.items():
        add(key, "missing-required", f"缺少必填字段 {field}", "required",
            lambda o, f=field: o.pop(f))
        add(key, "extra-property", "出现 Schema 未允许的额外字段", "additionalProperties",
            lambda o: o.__setitem__("__unexpected__", True))
        add(key, "bad-schema-version", "schema_version 不是 1.0", "const",
            lambda o: o.__setitem__("schema_version", "0.9"))

    # object-specific semantic/type negatives
    add("D-01", "bad-intent-id", "intent_id 不符合 INT- 前缀", "pattern",
        lambda o: o.__setitem__("intent_id", "X-001"))
    add("D-01", "bad-mode", "mode 不在枚举中", "enum",
        lambda o: o.__setitem__("mode", "fanfic"))
    add("D-02", "confidence-over-1", "confidence 超过 1", "maximum",
        lambda o: o.__setitem__("confidence", 1.1))
    add("D-02", "bad-gap-source", "expectation_gaps.source 不在枚举中", "enum",
        lambda o: o["expectation_gaps"][0].__setitem__("source", "web_scrape"))
    add("D-06", "bad-hist-status", "historical_facts.status 不在枚举中", "enum",
        lambda o: o["historical_facts"][0].__setitem__("status", "verified"))
    add("D-07", "bad-sim-level", "sim_level 不在 CHAR-T 枚举中", "enum",
        lambda o: o.__setitem__("sim_level", "L2"))
    add("D-07", "capability-level-over-1", "capabilities.level 超过 1", "maximum",
        lambda o: o["capabilities"][0].__setitem__("level", 1.2))
    add("D-08", "trust-negative", "trust 小于 0", "minimum",
        lambda o: o.__setitem__("trust", -0.1))
    add("D-08", "bad-from-ref", "from 不是 CH- 引用", "pattern",
        lambda o: o.__setitem__("from", "P-001"))
    add("D-09", "bad-status", "status 不在枚举中", "enum",
        lambda o: o.__setitem__("status", "paused"))
    add("D-09", "intensity-over-1", "intensity 超过 1", "maximum",
        lambda o: o.__setitem__("intensity", 1.01))
    add("D-13", "min-delta-over-1", "must_change.min_delta 超过 1", "maximum",
        lambda o: o["must_change"][0].__setitem__("min_delta", 1.5))
    add("D-13", "bad-status", "status 不在枚举中", "enum",
        lambda o: o.__setitem__("status", "unknown"))
    add("D-14", "bad-pov", "pov 既不是枚举也不是 CH- 引用", "anyOf",
        lambda o: o.__setitem__("pov", "god_mode"))
    add("D-14", "bad-time", "time 不是合法 story_time", "pattern",
        lambda o: o.__setitem__("time", "1991/03/11"))
    add("D-14", "target-words-zero", "target_words 小于 1", "minimum",
        lambda o: o.__setitem__("target_words", 0))
    add("D-17", "score-over-1", "分项评分超过 1", "maximum",
        lambda o: o["scores"].__setitem__("language", 1.2))
    add("D-17", "bad-gate-result", "gate_result 不在枚举中", "enum",
        lambda o: o.__setitem__("gate_result", "skip"))
    add("D-17", "bad-reviewer-type", "reviewer.type 不在 rule/llm/human", "enum",
        lambda o: o["reviewers"][0].__setitem__("type", "robot"))
    add("D-18", "bad-fact-id", "fact_id 不是 F- 前缀", "pattern",
        lambda o: o.__setitem__("fact_id", "X-0091"))
    add("D-18", "spoiler-over-3", "spoiler_level 超过 3", "maximum",
        lambda o: o.__setitem__("spoiler_level", 4))
    add("D-19", "truth-value-string", "truth_value 必须是 boolean", "type",
        lambda o: o.__setitem__("truth_value", "false"))
    add("D-19", "visibility-public", "visibility 只能是 private 或 shared_with 对象", "anyOf",
        lambda o: o.__setitem__("visibility", "public"))
    add("D-20", "bad-actor", "actor 既不是 CH-/ORG- 也不是 ENV", "anyOf",
        lambda o: o.__setitem__("actor", "NARRATOR"))
    add("D-20", "effect-missing-op", "effects 元素缺少 op", "required",
        lambda o: o["effects"][0].pop("op"))
    add("D-20", "sequence-negative", "sequence 为负", "minimum",
        lambda o: o.__setitem__("sequence", -1))
    add("D-22", "suspicion-over-1", "suspicions.level 超过 1", "maximum",
        lambda o: o["suspicions"][0].__setitem__("level", 1.2))
    add("D-22", "bad-promise-ref", "open_questions 不是 PRM- 引用", "pattern",
        lambda o: o.__setitem__("open_questions", ["Q-001"]))
    add("D-24", "actor-invalid", "actor 不在枚举中", "enum",
        lambda o: o.__setitem__("actor", "nobody"))
    add("D-24", "bad-created-at", "created_at 不是 ISO datetime", "pattern",
        lambda o: o.__setitem__("created_at", "2026-07-10 01:30"))
    add("D-36", "bad-module-id", "module_id 不是 M-数字", "pattern",
        lambda o: o.__setitem__("module_id", "X-10"))
    add("D-36", "negative-cost", "cost_rmb 为负", "minimum",
        lambda o: o.__setitem__("cost_rmb", -1))
    add("D-36", "tokens-not-integer", "tokens_in 不是整数", "type",
        lambda o: o.__setitem__("tokens_in", 1.5))
    add("D-38", "bad-actor", "actor 只能是 author/system", "enum",
        lambda o: o.__setitem__("actor", "admin"))
    add("D-38", "old-values-not-objects", "old_values 元素必须是对象", "type",
        lambda o: o.__setitem__("old_values", ["旧值"]))
    return cases


def main():
    os.makedirs(POS_DIR, exist_ok=True)
    valid = positive_objects()
    problems = []
    for key, obj in valid.items():
        schema = json.load(open(os.path.join(ROOT, "schemas", "v1.0",
                                             f"{key}.schema.json"), encoding="utf-8"))
        errs = validate(obj, schema)
        if errs:
            problems.append((key, errs))
        with open(os.path.join(POS_DIR, f"{key}.json"), "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=2)
            f.write("\n")
    if problems:
        for k, e in problems:
            print("POSITIVE INVALID", k, e)
        raise SystemExit(1)
    cases = negative_specs(valid)
    bad_expected = []
    for c in cases:
        schema = json.load(open(os.path.join(ROOT, "schemas", "v1.0",
                                             f"{c['schema']}.schema.json"), encoding="utf-8"))
        errs = validate(c["instance"], schema)
        kws = {e["keyword"] for e in errs}
        if not errs:
            bad_expected.append((c["case_id"], "unexpectedly valid"))
        elif c["expected_keyword"] not in kws:
            bad_expected.append((c["case_id"], f"expected {c['expected_keyword']}, got {sorted(kws)}"))
    if bad_expected:
        for b in bad_expected:
            print("NEGATIVE EXPECTATION MISMATCH", b)
        raise SystemExit(1)
    doc = {
        "meta": {
            "purpose": "Negative contract fixtures for PH1 core schema v1.0",
            "generated_by": "tools/build_contract_fixtures.py",
            "note": "Each instance is a mutated copy of a positive fixture and MUST be rejected with expected_keyword present.",
            "count": len(cases),
        },
        "cases": cases,
    }
    with open(NEG_FILE, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"positive={len(valid)} negative={len(cases)} all expectations met")


if __name__ == "__main__":
    main()
