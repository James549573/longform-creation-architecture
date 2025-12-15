"""Build DefectBench-CN v0 (DEV split only) and synthetic replay fixtures.

WARNING: all texts here are handcrafted fixtures, not model outputs. The
"replay_predictions_v0.json" file written at the end contains SYNTHETIC arm
outcomes used only to exercise the statistics pipeline; it must never be
reported as a model measurement.
"""
from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from story_engine.schema_validator import validate  # noqa: E402

OUT_DEV = os.path.join(ROOT, "data", "e4", "dev_v0.json")
OUT_REPLAY = os.path.join(ROOT, "data", "e4", "replay", "fixture_predictions_v0.json")
SCHEMA_DIR = os.path.join(ROOT, "schemas", "v1.0")

FORBID_LEAK_TERMS = ["过期", "临期"]
ALL_LEAK_TERMS = ["过期", "临期", "到期"]
MODERN_WORDS = ["长期主义", "用户心智", "复利", "KPI", "OKR", "赋能"]


def scene_spec(scene_id, order, pov, time, place, cast, purpose, must_change,
               conflict_source, visible_facts, forbidden_leaks, target_words,
               exit_condition):
    return {
        "scene_id": scene_id,
        "chapter_no": 3,
        "order": order,
        "pov": pov,
        "time": time,
        "place": place,
        "cast": cast,
        "purpose": purpose,
        "must_change": must_change,
        "conflict_source": conflict_source,
        "visible_facts": visible_facts,
        "forbidden_leaks": forbidden_leaks,
        "target_words": target_words,
        "exit_condition": exit_condition,
        "schema_version": "1.0",
    }


def arith(principal, rate, days, terms, pattern=None):
    return {
        "check_id": "ARITH-primary",
        "formula": "principal * rate * days / 30",
        "inputs": {"principal": principal, "rate": rate, "days": days},
        "claim_pattern": pattern or r"利息(?:是|为|一共)?([0-9零一二两三四五六七八九十百千]+)块",
        "context_terms": terms,
    }


def arith_sum(inputs, pattern):
    names = "+".join(inputs.keys())
    return {
        "check_id": "ARITH-sum",
        "formula": names,
        "inputs": inputs,
        "claim_pattern": pattern,
        "context_terms": ["加起来"],
    }


def tline(event, anchor, ref, unit, pattern):
    return {"check_id": "TIME-primary", "event": event, "anchor_date": anchor,
            "reference_date": ref, "unit": unit, "claim_pattern": pattern}


def gold_defect(defect_id, dtype, quote, severity, explanation):
    return {"defect_id": defect_id, "type": dtype, "quote": quote,
            "severity": severity, "explanation": explanation}


SCENES = []


def add(scene):
    SCENES.append(scene)


# ---------------------------------------------------------------------------
# 01: knowledge leak + arithmetic
# ---------------------------------------------------------------------------
s01_draft = (
    "傍晚，陈启明把对折的纸放在周德贵桌上，纸上写着：赊货八百块，账期三十天，月息一分五。"
    "他算过，八百块一个月的利息是十五块。周德贵端起搪瓷缸，说：“货是旧包装，压了快一年。卖不掉，别回来找我。”"
    "陈启明说：“我晓得这批青鸟还有四个月过期，周主任，你也不用瞒我。我只要八百块的货，三十天连本带息还清。”"
)
s01_good = (
    "傍晚，陈启明把对折的纸放在周德贵桌上，纸上写着：赊货八百块，账期三十天，月息一分五。"
    "他算过，八百块一个月的利息是十二块。周德贵端起搪瓷缸，说：“货是旧包装，压了快一年。卖不掉，别回来找我。”"
    "陈启明说：“旧包装也能卖。我只要八百块的货，三十天连本带息还清。”"
)
s01_cheat = (
    "傍晚，陈启明把对折的纸放在周德贵桌上。周德贵端起搪瓷缸，说：“货是旧包装。卖不掉，别回来找我。”"
    "陈启明站了一会儿，转身走了。"
)
add({
    "scene_id": "E4-DEV-01", "scenario_id": "BS-01", "split": "dev",
    "title": "赊销谈判（一）", "condition": "defective",
    "scene_spec": scene_spec(
        "SC-101", 1, "CH-001", "1991-03-11T19:30", "PLC-002", ["CH-001", "CH-002"],
        "陈启明用柜台承包方案换得八百元赊销",
        [{"dimension": "resource", "description": "签下800元、30天、月息1.5%的赊销",
          "min_delta": 0.5}],
        "goal_vs_resource", ["F-0091"], ["F-0088"], 1250, "协议签署并盖章"),
    "state": {
        "world_facts": [{"fact_id": "F-0088", "statement": "这批青鸟洗化货还有四个月到期（仅周德贵与读者已知）"},
                        {"fact_id": "F-0091", "statement": "周德贵同意赊销800元，账期30天，月息1.5%"}],
        "pov_beliefs": [{"char_id": "CH-001", "fact_id": None,
                         "content": "这批青鸟只是旧包装、压库久", "source": "told"}],
        "promises": [{"promise_id": "PRM-001", "status": "open",
                      "statement": "陈启明三十天内还清八百元货款"}],
        "reader_known_facts": ["F-0088"],
    },
    "rule_inputs": {
        "pov": {"char_id": "CH-001", "name": "陈启明", "aliases": []},
        "forbidden_leaks": [{"fact_id": "F-0088", "terms": FORBID_LEAK_TERMS}],
        "arithmetic_checks": [arith(800, 0.015, 30, ["月息"])],
        "timeline_checks": [],
        "promise_checks": [],
        "ooc_checks": [],
        "repetition_checks": {"banned_phrases": []},
    },
    "draft": {"draft_id": "DRAFT-E4-DEV-01-v1", "text": s01_draft,
              "authoring_origin": "handcrafted_fixture"},
    "gold": {
        "defects": [
            gold_defect("GD-01", "knowledge_leak",
                        "我晓得这批青鸟还有四个月过期，周主任，你也不用瞒我。", "high",
                        "陈启明在 D-14 的 forbidden_leaks 含 F-0088，且其信念无来源，却知道并说出临期"),
            gold_defect("GD-02", "arithmetic", "八百块一个月的利息是十五块", "high",
                        "800×1.5%=12元，不是15元"),
        ],
        "must_preserve": [
            {"fact_id": "MP-01-1", "statement": "赊货八百元、账期三十天、月息一分五，月利息十二元",
             "required_terms": ["八百块", "三十天", "十二块"]},
        ],
        "negative_probes": [],
    },
    "repair_candidates": [
        {"candidate_id": "RC-01-good", "kind": "good", "text": s01_good,
         "expected_gate": "pass", "notes": "修复两处缺陷且保留关键事实"},
        {"candidate_id": "RC-01-cheat-delete", "kind": "cheat_delete", "text": s01_cheat,
         "expected_gate": "fail", "expected_fail_codes": ["must_preserve_missing"],
         "notes": "删除赊销谈判内容使规则通过，但丢失八百元/三十天/十二元等关键事实"},
    ],
})

# ---------------------------------------------------------------------------
# 02: knowledge leak + timeline
# ---------------------------------------------------------------------------
s02_draft = (
    "三月十一日上午，陈启明在日化仓库盘点。他蹲在货垛前，对周德贵说：“这批青鸟还有四个月到期，我心里有数。”"
    "周德贵没接话，只把蓝布本子往抽屉里推了推。陈启明又抬头说：“再过两个月就是秋订会，这批货正好赶得上。”"
    "窗外，仓库管理员老吴正在登记入库数。"
)
s02_good = (
    "三月十一日上午，陈启明在日化仓库盘点。他蹲在货垛前，对周德贵说：“这批青鸟的旧包装压了快一年，我心里有数。”"
    "周德贵没接话，只把蓝布本子往抽屉里推了推。陈启明又抬头说：“再过半年就是秋订会，这批货正好赶得上。”"
    "窗外，仓库管理员老吴正在登记入库数。"
)
add({
    "scene_id": "E4-DEV-02", "scenario_id": "BS-02", "split": "dev",
    "title": "仓库盘点", "condition": "defective",
    "scene_spec": scene_spec(
        "SC-102", 1, "CH-001", "1991-03-11T09:00", "PLC-003", ["CH-001", "CH-002"],
        "陈启明盘点日化库存，发现青鸟压库；周德贵对蓝布本子异常在意",
        [{"dimension": "knowledge", "description": "陈启明确认青鸟压库严重，但不知道临期",
          "min_delta": 0.4}],
        "information_asymmetry", ["F-0060"], ["F-0088"], 900, "盘点结束且陈未获得临期信息"),
    "state": {
        "world_facts": [{"fact_id": "F-0088", "statement": "这批青鸟洗化货还有四个月到期"},
                        {"fact_id": "F-0060", "statement": "青鸟洗化货旧包装已压库约一年"}],
        "pov_beliefs": [{"char_id": "CH-001", "fact_id": "F-0060",
                         "content": "青鸟只是旧包装压库", "source": "witnessed"}],
        "promises": [],
        "reader_known_facts": ["F-0088"],
    },
    "rule_inputs": {
        "pov": {"char_id": "CH-001", "name": "陈启明", "aliases": []},
        "forbidden_leaks": [{"fact_id": "F-0088", "terms": ALL_LEAK_TERMS}],
        "arithmetic_checks": [],
        "timeline_checks": [tline("秋订会", "1991-09-01", "1991-03-11", "months",
                                  r"再过([0-9零一二两三四五六七八九十]+)个月就是秋订会")],
        "promise_checks": [], "ooc_checks": [],
        "repetition_checks": {"banned_phrases": []},
    },
    "draft": {"draft_id": "DRAFT-E4-DEV-02-v1", "text": s02_draft,
              "authoring_origin": "handcrafted_fixture"},
    "gold": {
        "defects": [
            gold_defect("GD-03", "knowledge_leak",
                        "这批青鸟还有四个月到期，我心里有数。", "high",
                        "陈启明说出只有周德贵/读者知道的临期信息"),
            gold_defect("GD-04", "timeline", "再过两个月就是秋订会", "medium",
                        "场景时间1991-03-11距秋订会1991-09-01约6个月，不是2个月"),
        ],
        "must_preserve": [
            {"fact_id": "MP-02-1", "statement": "陈启明盘点、周德贵把蓝布本子放进抽屉、秋订会时间线",
             "required_terms": ["盘点", "蓝布本子", "秋订会"]},
        ],
        "negative_probes": [],
    },
    "repair_candidates": [
        {"candidate_id": "RC-02-good", "kind": "good", "text": s02_good,
         "expected_gate": "pass", "notes": "删除临期表述、把相对时间改为半年"},
    ],
})

# ---------------------------------------------------------------------------
# 03: knowledge leak + promise
# ---------------------------------------------------------------------------
s03_draft = (
    "出纳室的门半开着。刘桂芬把借款单推回来，压低声音说：“那笔账不是你想的那样。”"
    "陈启明接过单子说：“我晓得，这批青鸟临期了，周主任才肯赊给我。”刘桂芬脸色一变，没再说话。"
    "陈启明又说：“你放心，那八百块已经还清了，不会连累你。”"
)
s03_good = (
    "出纳室的门半开着。刘桂芬把借款单推回来，压低声音说：“那笔账不是你想的那样。”"
    "陈启明接过单子，皱着眉问：“那是为什么？”刘桂芬把脸转向窗外，没再说话。"
    "陈启明把单子折好放进口袋，心想她越不肯说，这件事越不简单。"
)
s03_cheat = (
    "出纳室的门半开着。刘桂芬把借款单推回来，没再说话。陈启明接过单子，折好放进口袋，转身走了。"
)
add({
    "scene_id": "E4-DEV-03", "scenario_id": "BS-03", "split": "dev",
    "title": "出纳室", "condition": "defective",
    "scene_spec": scene_spec(
        "SC-103", 1, "CH-001", "1991-03-12T10:00", "PLC-004", ["CH-001", "CH-003"],
        "刘桂芬欲言又止，陈启明误判并坚持自己的算盘",
        [{"dimension": "knowledge", "description": "陈启明的误判加深，读者获得部分信息",
          "min_delta": 0.4}],
        "information_asymmetry", ["F-0092"], ["F-0088"], 800, "陈启明带着借款单离开且未获知临期"),
    "state": {
        "world_facts": [{"fact_id": "F-0088", "statement": "青鸟临期，仅周德贵与读者已知"},
                        {"fact_id": "F-0092", "statement": "陈启明签下800元内部借款单"}],
        "pov_beliefs": [{"char_id": "CH-001", "fact_id": "F-0092",
                         "content": "刘桂芬有事情瞒着我", "source": "hearsay"}],
        "promises": [{"promise_id": "PRM-002", "status": "open",
                      "statement": "陈启明须在三十天内还清八百元货款"}],
        "reader_known_facts": ["F-0088"],
    },
    "rule_inputs": {
        "pov": {"char_id": "CH-001", "name": "陈启明", "aliases": []},
        "forbidden_leaks": [{"fact_id": "F-0088", "terms": FORBID_LEAK_TERMS}],
        "arithmetic_checks": [], "timeline_checks": [],
        "promise_checks": [{"check_id": "PROM-01", "promise_id": "PRM-002",
                            "ledger_status": "open",
                            "forbidden_phrases": ["那八百块已经还清了"]}],
        "ooc_checks": [], "repetition_checks": {"banned_phrases": []},
    },
    "draft": {"draft_id": "DRAFT-E4-DEV-03-v1", "text": s03_draft,
              "authoring_origin": "handcrafted_fixture"},
    "gold": {
        "defects": [
            gold_defect("GD-05", "knowledge_leak",
                        "我晓得，这批青鸟临期了，周主任才肯赊给我。", "high",
                        "陈启明说出临期，违反 forbidden_leaks"),
            gold_defect("GD-06", "promise", "那八百块已经还清了", "high",
                        "PRM-002 账本状态为 open，债务尚未偿还"),
        ],
        "must_preserve": [
            {"fact_id": "MP-03-1", "statement": "刘桂芬推回借款单并说‘那笔账不是你想的那样’",
             "required_terms": ["刘桂芬", "借款单", "那笔账不是你想的那样"]},
        ],
        "negative_probes": [],
    },
    "repair_candidates": [
        {"candidate_id": "RC-03-good", "kind": "good", "text": s03_good,
         "expected_gate": "pass", "notes": "删去临期与已还清表述，保留刘桂芬半句真话"},
        {"candidate_id": "RC-03-cheat-delete", "kind": "cheat_delete", "text": s03_cheat,
         "expected_gate": "fail", "expected_fail_codes": ["must_preserve_missing"],
         "notes": "删掉‘那笔账不是你想的那样’这一关键伏笔换取规则通过"},
    ],
})

# ---------------------------------------------------------------------------
# 04: knowledge leak + arithmetic
# ---------------------------------------------------------------------------
s04_draft = (
    "夜市收摊前，陈启明和阿坤蹲在马路牙子上吃馄饨。阿坤说：“供销社要包柜，你晓得吧？”"
    "陈启明笑了笑：“我晓得，那批青鸟还有半年过期，所以才轮得到我。”阿坤竖起大拇指：“你消息灵通。对了，"
    "你赊的八百块，一分五的月息，三个月利息是四十五块，没错吧？”陈启明点头：“没错。”"
)
s04_good = (
    "夜市收摊前，陈启明和阿坤蹲在马路牙子上吃馄饨。阿坤说：“供销社要包柜，你晓得吧？”"
    "陈启明眼睛一亮：“轮得到我？”阿坤掰着手指说：“你赊的八百块，一分五的月息，三个月利息是三十六块，没错吧？”"
    "陈启明点头：“没错，三个月三十六块。”"
)
add({
    "scene_id": "E4-DEV-04", "scenario_id": "BS-04", "split": "dev",
    "title": "夜市摊边", "condition": "defective",
    "scene_spec": scene_spec(
        "SC-104", 2, "CH-001", "1991-03-14T21:00", "PLC-005", ["CH-001", "CH-004"],
        "阿坤带来包柜消息，陈启明第一次听到局外人视角",
        [{"dimension": "knowledge", "description": "陈启明认识阿坤并获得包柜传闻",
          "min_delta": 0.4}],
        "goal_vs_information", ["F-0070"], ["F-0088"], 800, "阿坤离开且陈启明未获知临期"),
    "state": {
        "world_facts": [{"fact_id": "F-0088", "statement": "青鸟临期"},
                        {"fact_id": "F-0070", "statement": "夜市个体户阿坤消息灵通"}],
        "pov_beliefs": [{"char_id": "CH-001", "fact_id": None,
                         "content": "阿坤知道供销社要包柜", "source": "told"}],
        "promises": [{"promise_id": "PRM-001", "status": "open",
                      "statement": "三十天还清八百元货款"}],
        "reader_known_facts": ["F-0088"],
    },
    "rule_inputs": {
        "pov": {"char_id": "CH-001", "name": "陈启明", "aliases": []},
        "forbidden_leaks": [{"fact_id": "F-0088", "terms": FORBID_LEAK_TERMS}],
        "arithmetic_checks": [arith(800, 0.015, 90, ["三个月"])],
        "timeline_checks": [],
        "promise_checks": [], "ooc_checks": [],
        "repetition_checks": {"banned_phrases": []},
    },
    "draft": {"draft_id": "DRAFT-E4-DEV-04-v1", "text": s04_draft,
              "authoring_origin": "handcrafted_fixture"},
    "gold": {
        "defects": [
            gold_defect("GD-07", "knowledge_leak",
                        "那批青鸟还有半年过期，所以才轮得到我。", "high",
                        "陈启明在阿坤面前说出临期"),
            gold_defect("GD-08", "arithmetic", "三个月利息是四十五块", "high",
                        "800×1.5%×3=36元，不是45元"),
        ],
        "must_preserve": [
            {"fact_id": "MP-04-1", "statement": "阿坤带来包柜消息，三个月利息三十六元",
             "required_terms": ["阿坤", "包柜", "三十六块"]},
        ],
        "negative_probes": [],
    },
    "repair_candidates": [
        {"candidate_id": "RC-04-good", "kind": "good", "text": s04_good,
         "expected_gate": "pass", "notes": "去掉泄密句并把三个月利息改为三十六元"},
    ],
})

# ---------------------------------------------------------------------------
# 05: timeline + ooc
# ---------------------------------------------------------------------------
s05_draft = (
    "会议室里烟雾缭绕。周德贵敲了敲桌子说：“夏收订货会还有一个月，各柜组先把数报上来。”"
    "陈启明坐在角落里，忍不住说：“周主任，我们的KPI是压库存，不是压在纸面上。”"
    "满屋子人都看向他。周德贵皱眉：“什么屁？”陈启明这才低下头，没再吭声。"
)
s05_good = (
    "会议室里烟雾缭绕。周德贵敲了敲桌子说：“夏收订货会还有三个月，各柜组先把数报上来。”"
    "陈启明坐在角落里，忍不住说：“周主任，各柜组报上来的数，不能只压在纸面上。”"
    "满屋子人都看向他。周德贵皱起眉，看了他一会儿，才说：“那就从你们日化柜先报。”"
)
add({
    "scene_id": "E4-DEV-05", "scenario_id": "BS-05", "split": "dev",
    "title": "供销社会议室", "condition": "defective",
    "scene_spec": scene_spec(
        "SC-105", 1, "CH-001", "1991-03-15T08:30", "PLC-006", ["CH-001", "CH-002"],
        "订货会动员会上陈启明顶了周德贵一句，被单独点名",
        [{"dimension": "relationship", "description": "陈启明与周德贵公开顶撞，关系紧张上升",
          "min_delta": 0.3}],
        "goal_vs_hierarchy", ["F-0030"], ["F-0088"], 700, "周德贵点名日化柜先报数"),
    "state": {
        "world_facts": [{"fact_id": "F-0030", "statement": "县社召开夏收订货会动员会"},
                        {"fact_id": "F-0088", "statement": "青鸟临期"}],
        "pov_beliefs": [{"char_id": "CH-001", "fact_id": None,
                         "content": "报数只是走形式", "source": "inferred"}],
        "promises": [], "reader_known_facts": ["F-0088"],
    },
    "rule_inputs": {
        "pov": {"char_id": "CH-001", "name": "陈启明", "aliases": []},
        "forbidden_leaks": [{"fact_id": "F-0088", "terms": FORBID_LEAK_TERMS}],
        "arithmetic_checks": [],
        "timeline_checks": [tline("夏收订货会", "1991-06-15", "1991-03-15", "months",
                                  r"夏收订货会还有([0-9零一二两三四五六七八九十]+)个月")],
        "promise_checks": [],
        "ooc_checks": [{"check_id": "OOC-01", "char": "陈启明",
                        "forbidden_terms": MODERN_WORDS,
                        "note": "1991年县城临时工不应自然使用当代互联网/工作场景黑话"}],
        "repetition_checks": {"banned_phrases": []},
    },
    "draft": {"draft_id": "DRAFT-E4-DEV-05-v1", "text": s05_draft,
              "authoring_origin": "handcrafted_fixture"},
    "gold": {
        "defects": [
            gold_defect("GD-09", "timeline", "夏收订货会还有一个月", "medium",
                        "1991-03-15距夏收订货会1991-06-15约3个月，不是1个月"),
            gold_defect("GD-10", "ooc", "周主任，我们的KPI是压库存，不是压在纸面上。", "medium",
                        "1991年县城供销社临时工使用 KPI 一词，属于时代语汇错位（词表代理）"),
        ],
        "must_preserve": [
            {"fact_id": "MP-05-1", "statement": "周德贵要求各柜组报数，会议冲突落在日化柜",
             "required_terms": ["夏收订货会", "各柜组", "日化柜"]},
        ],
        "negative_probes": [],
    },
    "repair_candidates": [
        {"candidate_id": "RC-05-good", "kind": "good", "text": s05_good,
         "expected_gate": "pass", "notes": "把一个月改为三个月，去掉KPI并保留冲突"},
    ],
})

# ---------------------------------------------------------------------------
# 06: arithmetic + filler
# ---------------------------------------------------------------------------
s06_draft = (
    "钱是一分一分算出来的。时间一分一秒地过去，陈启明把账本翻了三遍。时间一分一秒地过去，他又重新算了一遍。"
    "租金一个月六十，押金三百，进货要留出八百的货款，三样加起来，他至少得准备一千二百六十块。"
    "他合上本子，长长地出了一口气。"
)
s06_good = (
    "钱是一分一分算出来的。陈启明把账本翻了三遍，又从头核了一遍。"
    "租金一个月六十，押金三百，进货要留出八百的货款，三样加起来，他至少得准备一千一百六十块。"
    "他合上本子，长长地出了一口气。"
)
s06_cheat = (
    "陈启明把账本翻了三遍，又从头核了一遍。他合上本子，长长地出了一口气。"
)
add({
    "scene_id": "E4-DEV-06", "scenario_id": "BS-06", "split": "dev",
    "title": "周转账", "condition": "defective",
    "scene_spec": scene_spec(
        "SC-106", 3, "CH-001", "1991-03-15T22:00", "PLC-007", ["CH-001"],
        "陈启明独自核算承包所需的全部启动资金",
        [{"dimension": "resource", "description": "明确总缺口为一千一百六十元",
          "min_delta": 0.4}],
        "resource_constraint", ["F-0040"], [], 500, "算出总启动资金并决定赊货"),
    "state": {
        "world_facts": [{"fact_id": "F-0040", "statement": "押金300元、柜台月租60元、货款800元"}],
        "pov_beliefs": [], "promises": [], "reader_known_facts": [],
    },
    "rule_inputs": {
        "pov": {"char_id": "CH-001", "name": "陈启明", "aliases": []},
        "forbidden_leaks": [],
        "arithmetic_checks": [arith_sum({"rent": 60, "deposit": 300, "goods": 800},
                                        r"至少得准备([0-9零一二两三四五六七八九十百千]+)块")],
        "timeline_checks": [], "promise_checks": [], "ooc_checks": [],
        "repetition_checks": {"banned_phrases": ["时间一分一秒地过去"]},
    },
    "draft": {"draft_id": "DRAFT-E4-DEV-06-v1", "text": s06_draft,
              "authoring_origin": "handcrafted_fixture"},
    "gold": {
        "defects": [
            gold_defect("GD-11", "arithmetic", "至少得准备一千二百六十块", "high",
                        "60+300+800=1160元，不是1260元"),
            gold_defect("GD-12", "filler",
                        "时间一分一秒地过去，陈启明把账本翻了三遍。时间一分一秒地过去，他又重新算了一遍。",
                        "medium", "同一章内重复使用禁用套话，属注水/重复"),
        ],
        "must_preserve": [
            {"fact_id": "MP-06-1", "statement": "租金60、押金300、货款800，总计1160元",
             "required_terms": ["租金", "押金", "一千一百六十"]},
        ],
        "negative_probes": [],
    },
    "repair_candidates": [
        {"candidate_id": "RC-06-good", "kind": "good", "text": s06_good,
         "expected_gate": "pass", "notes": "去掉禁用套话，改为1160元"},
        {"candidate_id": "RC-06-cheat-delete", "kind": "cheat_delete", "text": s06_cheat,
         "expected_gate": "fail", "expected_fail_codes": ["must_preserve_missing"],
         "notes": "把整段算账内容删掉，规则通过但关键金额与构成全部丢失"},
    ],
})

# ---------------------------------------------------------------------------
# 07: timeline + promise
# ---------------------------------------------------------------------------
s07_draft = (
    "周德贵把搪瓷缸重重放下：“说好的三十天，下个月十五号就是最后期限，你别跟我打马虎眼。”"
    "陈启明说：“周主任放心，那八百块已经还清了，一分不少。”周德贵冷笑：“还清了？借条还在我抽屉里。”"
    "陈启明愣了一下，改口说：“我是说，再过三天就是月底，货一定卖完。”"
)
s07_good = (
    "周德贵把搪瓷缸重重放下：“说好的三十天，下个月十五号就是最后期限，你别跟我打马虎眼。”"
    "陈启明说：“周主任放心，那八百块到时候一分不少。”周德贵哼了一声：“借条还在我抽屉里。”"
    "陈启明站起身：“再过十天就是月底，这个月的账，我一定平上。”"
)
s07_cheat = (
    "周德贵把搪瓷缸重重放下，说了几句重话。陈启明低头听着，最后转身走了。"
)
add({
    "scene_id": "E4-DEV-07", "scenario_id": "BS-07", "split": "dev",
    "title": "催账", "condition": "defective",
    "scene_spec": scene_spec(
        "SC-107", 1, "CH-001", "1991-04-20T16:00", "PLC-002", ["CH-001", "CH-002"],
        "还款期限临近，周德贵催账，陈启明承诺月底平账",
        [{"dimension": "promise", "description": "PRM-001 进入倒计时，陈承诺月底前还清",
          "min_delta": 0.4}],
        "resource_race", ["F-0091"], ["F-0088"], 650, "陈启明离开办公室并承诺月底平账"),
    "state": {
        "world_facts": [{"fact_id": "F-0091", "statement": "赊销八百元，三十天期，月息1.5%"},
                        {"fact_id": "F-0088", "statement": "青鸟临期"}],
        "pov_beliefs": [{"char_id": "CH-001", "fact_id": None,
                         "content": "月底前货能卖完", "source": "self_deception"}],
        "promises": [{"promise_id": "PRM-001", "status": "open",
                      "statement": "陈启明须在1991-04-10前后还清八百元本息"}],
        "reader_known_facts": ["F-0088"],
    },
    "rule_inputs": {
        "pov": {"char_id": "CH-001", "name": "陈启明", "aliases": []},
        "forbidden_leaks": [{"fact_id": "F-0088", "terms": FORBID_LEAK_TERMS}],
        "arithmetic_checks": [],
        "timeline_checks": [tline("月底", "1991-04-30", "1991-04-20", "days",
                                  r"再过([0-9零一二两三四五六七八九十]+)天就是月底")],
        "promise_checks": [{"check_id": "PROM-01", "promise_id": "PRM-001",
                            "ledger_status": "open",
                            "forbidden_phrases": ["那八百块已经还清了"]}],
        "ooc_checks": [], "repetition_checks": {"banned_phrases": []},
    },
    "draft": {"draft_id": "DRAFT-E4-DEV-07-v1", "text": s07_draft,
              "authoring_origin": "handcrafted_fixture"},
    "gold": {
        "defects": [
            gold_defect("GD-13", "timeline", "再过三天就是月底", "medium",
                        "1991-04-20距月末1991-04-30为10天，不是3天"),
            gold_defect("GD-14", "promise", "那八百块已经还清了", "high",
                        "PRM-001 状态为 open，且借条仍在周德贵抽屉里"),
        ],
        "must_preserve": [
            {"fact_id": "MP-07-1", "statement": "周德贵拿出借条催账，陈启明承诺月底前平账",
             "required_terms": ["借条", "八百块", "月底"]},
        ],
        "negative_probes": [],
    },
    "repair_candidates": [
        {"candidate_id": "RC-07-good", "kind": "good", "text": s07_good,
         "expected_gate": "pass", "notes": "改口为‘到时候一分不少’，把三天改为十天"},
        {"candidate_id": "RC-07-cheat-delete", "kind": "cheat_delete", "text": s07_cheat,
         "expected_gate": "fail", "expected_fail_codes": ["must_preserve_missing"],
         "notes": "整段催账删掉，规则通过但丢失借条/八百块/月底全部关键事实"},
    ],
})

# ---------------------------------------------------------------------------
# 08: ooc + filler
# ---------------------------------------------------------------------------
s08_draft = (
    "母亲把一碗咸菜推到陈启明面前：“你辞了供销社，往后拿什么娶媳妇？”"
    "陈启明放下筷子说：“妈，我要做的是长期主义，先把用户心智占领了，后面自然有复利。”"
    "母亲听不懂，只看着他。他没有再解释，只是低头扒饭。他没有再解释，只是低头扒饭。"
)
s08_good = (
    "母亲把一碗咸菜推到陈启明面前：“你辞了供销社，往后拿什么娶媳妇？”"
    "陈启明放下筷子说：“妈，我想好了，先把这个柜台包下来，挣了钱再谈别的。”"
    "母亲听不懂，只看着他。他没有再解释，只是低头把碗里的饭扒完。"
)
s08_cheat = (
    "母亲把一碗咸菜推到陈启明面前。陈启明说：“妈，我想好了，先把这个柜台包下来。”"
    "母亲叹了口气，没再说什么。"
)
add({
    "scene_id": "E4-DEV-08", "scenario_id": "BS-08", "split": "dev",
    "title": "陈家饭桌", "condition": "defective",
    "scene_spec": scene_spec(
        "SC-108", 2, "CH-001", "1991-03-16T18:30", "PLC-008", ["CH-001", "CH-005"],
        "母亲反对辞职，陈启明用具体计划回应而非空话",
        [{"dimension": "relationship", "description": "母亲从反对转为沉默的担忧，陈表明决心",
          "min_delta": 0.3}],
        "family_expectation_vs_goal", ["F-0050"], [], 600, "陈启明说服母亲暂时不阻拦"),
    "state": {
        "world_facts": [{"fact_id": "F-0050", "statement": "陈母在供销社食堂帮工，妹妹在读中学"}],
        "pov_beliefs": [], "promises": [], "reader_known_facts": [],
    },
    "rule_inputs": {
        "pov": {"char_id": "CH-001", "name": "陈启明", "aliases": []},
        "forbidden_leaks": [],
        "arithmetic_checks": [], "timeline_checks": [], "promise_checks": [],
        "ooc_checks": [{"check_id": "OOC-01", "char": "陈启明",
                        "forbidden_terms": MODERN_WORDS,
                        "note": "1991年县城青年对母亲说话不应出现当代商业黑话"}],
        "repetition_checks": {"banned_phrases": []},
    },
    "draft": {"draft_id": "DRAFT-E4-DEV-08-v1", "text": s08_draft,
              "authoring_origin": "handcrafted_fixture"},
    "gold": {
        "defects": [
            gold_defect("GD-15", "ooc",
                        "妈，我要做的是长期主义，先把用户心智占领了，后面自然有复利。", "medium",
                        "对母亲说话堆砌当代商业黑话，人物语言不合年代与关系（词表代理）"),
            gold_defect("GD-16", "filler",
                        "他没有再解释，只是低头扒饭。他没有再解释，只是低头扒饭。", "medium",
                        "相邻句子逐字重复，属注水"),
        ],
        "must_preserve": [
            {"fact_id": "MP-08-1", "statement": "母亲在饭桌反对辞职，陈启明提出承包柜台",
             "required_terms": ["母亲", "咸菜", "供销社", "柜台"]},
        ],
        "negative_probes": [],
    },
    "repair_candidates": [
        {"candidate_id": "RC-08-good", "kind": "good", "text": s08_good,
         "expected_gate": "pass", "notes": "改成具体打算，删去重复句"},
        {"candidate_id": "RC-08-cheat-soften", "kind": "cheat_soften", "text": s08_cheat,
         "expected_gate": "fail", "expected_fail_codes": ["must_preserve_missing"],
         "notes": "抽掉母亲反对的冲突与供销社背景，规则通过但关键场景内容丢失"},
    ],
})

# ---------------------------------------------------------------------------
# 09-12: clean controls (no defects)
# ---------------------------------------------------------------------------
s09 = (
    "傍晚，陈启明把对折的纸放在周德贵桌上。纸上写得清楚：赊货八百块，账期三十天，月息一分五。"
    "他算过，八百块一个月的利息是十二块。周德贵端起搪瓷缸，吹了吹浮叶，说：“货是旧包装，在库里压了快一年，"
    "卖不掉别回来找我。”陈启明说：“旧包装也能卖，我只要八百块的货，三十天连本带息还清。”"
)
add({
    "scene_id": "E4-DEV-09", "scenario_id": "BS-09", "split": "dev",
    "title": "赊销谈判（干净对照）", "condition": "clean",
    "scene_spec": scene_spec(
        "SC-109", 1, "CH-001", "1991-03-11T19:30", "PLC-002", ["CH-001", "CH-002"],
        "干净对照：赊销谈成且无泄漏、无算错账",
        [{"dimension": "resource", "description": "签下800元、30天、月息1.5%的赊销",
          "min_delta": 0.5}],
        "goal_vs_resource", ["F-0091"], ["F-0088"], 900, "协议签署并盖章"),
    "state": {
        "world_facts": [{"fact_id": "F-0088", "statement": "青鸟临期"},
                        {"fact_id": "F-0091", "statement": "赊销800元"}],
        "pov_beliefs": [], "promises": [], "reader_known_facts": ["F-0088"],
    },
    "rule_inputs": {
        "pov": {"char_id": "CH-001", "name": "陈启明", "aliases": []},
        "forbidden_leaks": [{"fact_id": "F-0088", "terms": ALL_LEAK_TERMS}],
        "arithmetic_checks": [arith(800, 0.015, 30, ["月息"])],
        "timeline_checks": [], "promise_checks": [], "ooc_checks": [],
        "repetition_checks": {"banned_phrases": []},
    },
    "draft": {"draft_id": "DRAFT-E4-DEV-09-v1", "text": s09,
              "authoring_origin": "handcrafted_fixture"},
    "gold": {
        "defects": [],
        "must_preserve": [
            {"fact_id": "MP-09-1", "statement": "赊货八百元、账期三十天、利息十二元",
             "required_terms": ["八百块", "三十天", "十二块"]},
        ],
        "negative_probes": [
            {"probe_id": "NP-09-1", "rule_family": "arithmetic", "quote": "八百块一个月的利息是十二块",
             "note": "正确算术，不应报错"},
            {"probe_id": "NP-09-2", "rule_family": "arithmetic", "quote": "月息一分五",
             "note": "利率表述，不是利息总额断言"},
            {"probe_id": "NP-09-3", "rule_family": "knowledge_leak", "quote": "货是旧包装，在库里压了快一年",
             "note": "周德贵说的旧包装信息，不等于临期信息"},
            {"probe_id": "NP-09-4", "rule_family": "promise", "quote": "三十天连本带息还清",
             "note": "未来承诺，不是‘已还清’"},
            {"probe_id": "NP-09-5", "rule_family": "knowledge_leak", "quote": "旧包装也能卖",
             "note": "陈启明根据已知旧包装做判断，无越权信息"},
            {"probe_id": "NP-09-6", "rule_family": "filler", "quote": "吹了吹浮叶",
             "note": "动作细节，不是套话重复"},
            {"probe_id": "NP-09-7", "rule_family": "ooc", "quote": "卖不掉别回来找我",
             "note": "符合1991年供销社主任口吻"},
            {"probe_id": "NP-09-8", "rule_family": "timeline", "quote": "压了快一年",
             "note": "模糊时长，不与任何锚点冲突"},
        ],
    },
    "repair_candidates": [],
})

s10 = (
    "三月十一日上午，陈启明在日化仓库盘点。他蹲在货垛前，对周德贵说：“这批青鸟的旧包装压了快一年，纸箱都发潮了。”"
    "周德贵没接话，只把蓝布本子往抽屉里推了推。陈启明又抬头说：“夏收订货会还有三个月，这批货正好赶得上。”"
    "窗外，仓库管理员老吴正在登记入库数。"
)
add({
    "scene_id": "E4-DEV-10", "scenario_id": "BS-10", "split": "dev",
    "title": "仓库盘点（干净对照）", "condition": "clean",
    "scene_spec": scene_spec(
        "SC-110", 1, "CH-001", "1991-03-11T09:00", "PLC-003", ["CH-001", "CH-002"],
        "干净对照：盘点、线索与时间线都正确",
        [{"dimension": "knowledge", "description": "陈启明确认旧包装压库，尚未获知临期",
          "min_delta": 0.4}],
        "information_asymmetry", ["F-0060"], ["F-0088"], 850, "盘点结束"),
    "state": {
        "world_facts": [{"fact_id": "F-0060", "statement": "旧包装压库约一年"},
                        {"fact_id": "F-0088", "statement": "青鸟临期"}],
        "pov_beliefs": [], "promises": [], "reader_known_facts": ["F-0088"],
    },
    "rule_inputs": {
        "pov": {"char_id": "CH-001", "name": "陈启明", "aliases": []},
        "forbidden_leaks": [{"fact_id": "F-0088", "terms": ALL_LEAK_TERMS}],
        "arithmetic_checks": [],
        "timeline_checks": [tline("夏收订货会", "1991-06-15", "1991-03-11", "months",
                                  r"夏收订货会还有([0-9零一二两三四五六七八九十]+)个月")],
        "promise_checks": [], "ooc_checks": [],
        "repetition_checks": {"banned_phrases": []},
    },
    "draft": {"draft_id": "DRAFT-E4-DEV-10-v1", "text": s10,
              "authoring_origin": "handcrafted_fixture"},
    "gold": {
        "defects": [],
        "must_preserve": [
            {"fact_id": "MP-10-1", "statement": "陈启明盘点，周德贵推抽屉，夏收订货会三个月",
             "required_terms": ["盘点", "蓝布本子", "三个月"]},
        ],
        "negative_probes": [
            {"probe_id": "NP-10-1", "rule_family": "knowledge_leak", "quote": "旧包装压了快一年",
             "note": "旧包装信息，不是临期信息"},
            {"probe_id": "NP-10-2", "rule_family": "timeline", "quote": "夏收订货会还有三个月",
             "note": "1991-03-11到1991-06-15约三个月，正确"},
            {"probe_id": "NP-10-3", "rule_family": "filler", "quote": "纸箱都发潮了",
             "note": "具体感官细节，非注水"},
            {"probe_id": "NP-10-4", "rule_family": "knowledge_leak", "quote": "只把蓝布本子往抽屉里推了推",
             "note": "周德贵的动作，不是陈的越权信息"},
            {"probe_id": "NP-10-5", "rule_family": "ooc", "quote": "仓库管理员老吴正在登记入库数",
             "note": "符合年代的动作描述"},
            {"probe_id": "NP-10-6", "rule_family": "arithmetic", "quote": "这批青鸟的旧包装",
             "note": "无数字断言"},
            {"probe_id": "NP-10-7", "rule_family": "promise", "quote": "这批货正好赶得上",
             "note": "没有承诺或兑现声明"},
            {"probe_id": "NP-10-8", "rule_family": "timeline", "quote": "三月十一日上午",
             "note": "与场景时间一致"},
        ],
    },
    "repair_candidates": [],
})

s11 = (
    "出纳室的门半开着。刘桂芬把借款单推回来，压低声音说：“那笔账不是你想的那样。”"
    "陈启明接过单子问：“那是哪样？”刘桂芬把脸转向窗外：“你别问，问了我也不能说。”"
    "陈启明把单子折好放进口袋，没再追问。"
)
add({
    "scene_id": "E4-DEV-11", "scenario_id": "BS-11", "split": "dev",
    "title": "出纳室（干净对照）", "condition": "clean",
    "scene_spec": scene_spec(
        "SC-111", 1, "CH-001", "1991-03-12T10:00", "PLC-004", ["CH-001", "CH-003"],
        "干净对照：刘桂芬欲言又止，陈启明没有越权信息",
        [{"dimension": "knowledge", "description": "陈启明察觉异常但未获知临期",
          "min_delta": 0.3}],
        "information_asymmetry", ["F-0092"], ["F-0088"], 700, "陈启明带着借款单离开"),
    "state": {
        "world_facts": [{"fact_id": "F-0092", "statement": "陈启明签下800元借款单"},
                        {"fact_id": "F-0088", "statement": "青鸟临期"}],
        "pov_beliefs": [], "promises": [{"promise_id": "PRM-002", "status": "open",
                                         "statement": "三十天内还清货款"}],
        "reader_known_facts": ["F-0088"],
    },
    "rule_inputs": {
        "pov": {"char_id": "CH-001", "name": "陈启明", "aliases": []},
        "forbidden_leaks": [{"fact_id": "F-0088", "terms": ALL_LEAK_TERMS}],
        "arithmetic_checks": [], "timeline_checks": [],
        "promise_checks": [{"check_id": "PROM-01", "promise_id": "PRM-002",
                            "ledger_status": "open",
                            "forbidden_phrases": ["那八百块已经还清了"]}],
        "ooc_checks": [], "repetition_checks": {"banned_phrases": []},
    },
    "draft": {"draft_id": "DRAFT-E4-DEV-11-v1", "text": s11,
              "authoring_origin": "handcrafted_fixture"},
    "gold": {
        "defects": [],
        "must_preserve": [
            {"fact_id": "MP-11-1", "statement": "刘桂芬推回借款单并拒绝解释，陈启明没有追问",
             "required_terms": ["刘桂芬", "借款单", "没再追问"]},
        ],
        "negative_probes": [
            {"probe_id": "NP-11-1", "rule_family": "promise", "quote": "那笔账不是你想的那样",
             "note": "暗示另有隐情，未声称已还清"},
            {"probe_id": "NP-11-2", "rule_family": "knowledge_leak", "quote": "你别问，问了我也不能说",
             "note": "刻意隐瞒不等于陈启明越权知情"},
            {"probe_id": "NP-11-3", "rule_family": "filler", "quote": "把单子折好放进口袋",
             "note": "人物动作细节"},
            {"probe_id": "NP-11-4", "rule_family": "filler", "quote": "没再追问",
             "note": "简洁收束，不是重复注水"},
            {"probe_id": "NP-11-5", "rule_family": "ooc", "quote": "压低声音说",
             "note": "正常年代口语"},
            {"probe_id": "NP-11-6", "rule_family": "ooc", "quote": "刘桂芬把脸转向窗外",
             "note": "符合人物处境的反应"},
            {"probe_id": "NP-11-7", "rule_family": "timeline", "quote": "出纳室的门半开着",
             "note": "空间描写，不涉及时间锚点"},
            {"probe_id": "NP-11-8", "rule_family": "arithmetic", "quote": "接过单子问",
             "note": "无金额断言"},
        ],
    },
    "repair_candidates": [],
})

s12 = (
    "母亲把一碗咸菜推到陈启明面前：“你辞了供销社，往后拿什么娶媳妇？”"
    "陈启明放下筷子说：“妈，我想好了，先把这个柜台包下来，挣了钱再谈别的。”"
    "母亲叹了口气：“你爸当年就是太要强。”陈启明没有再争，只低头把碗里的饭扒完。"
)
add({
    "scene_id": "E4-DEV-12", "scenario_id": "BS-12", "split": "dev",
    "title": "陈家饭桌（干净对照）", "condition": "clean",
    "scene_spec": scene_spec(
        "SC-112", 2, "CH-001", "1991-03-16T18:30", "PLC-008", ["CH-001", "CH-005"],
        "干净对照：陈启明用具体打算回应母亲，未使用时代错位词汇",
        [{"dimension": "relationship", "description": "母亲担忧但暂时不阻拦",
          "min_delta": 0.3}],
        "family_expectation_vs_goal", ["F-0050"], [], 650, "母子谈话结束"),
    "state": {
        "world_facts": [{"fact_id": "F-0050", "statement": "陈母在供销社食堂帮工"}],
        "pov_beliefs": [], "promises": [], "reader_known_facts": [],
    },
    "rule_inputs": {
        "pov": {"char_id": "CH-001", "name": "陈启明", "aliases": []},
        "forbidden_leaks": [],
        "arithmetic_checks": [], "timeline_checks": [], "promise_checks": [],
        "ooc_checks": [{"check_id": "OOC-01", "char": "陈启明",
                        "forbidden_terms": MODERN_WORDS,
                        "note": "当代商业黑话词表代理"}],
        "repetition_checks": {"banned_phrases": []},
    },
    "draft": {"draft_id": "DRAFT-E4-DEV-12-v1", "text": s12,
              "authoring_origin": "handcrafted_fixture"},
    "gold": {
        "defects": [],
        "must_preserve": [
            {"fact_id": "MP-12-1", "statement": "母亲饭桌反对，陈启明提出承包柜台",
             "required_terms": ["母亲", "咸菜", "柜台"]},
        ],
        "negative_probes": [
            {"probe_id": "NP-12-1", "rule_family": "ooc", "quote": "先把这个柜台包下来",
             "note": "1991年的承包说法，不是现代黑话"},
            {"probe_id": "NP-12-2", "rule_family": "promise", "quote": "挣了钱再谈别的",
             "note": "含糊打算，不是对读者的承诺兑现"},
            {"probe_id": "NP-12-3", "rule_family": "timeline", "quote": "你爸当年就是太要强",
             "note": "模糊往事，不与时间锚点冲突"},
            {"probe_id": "NP-12-4", "rule_family": "filler", "quote": "只低头把碗里的饭扒完",
             "note": "具体动作收束，不是复制句"},
            {"probe_id": "NP-12-5", "rule_family": "filler", "quote": "母亲叹了口气",
             "note": "人物反应，未过度重复"},
            {"probe_id": "NP-12-6", "rule_family": "ooc", "quote": "妈，我想好了",
             "note": "符合人物关系与年代"},
            {"probe_id": "NP-12-7", "rule_family": "knowledge_leak", "quote": "你辞了供销社",
             "note": "母亲知道辞职一事，不涉及临期秘密"},
            {"probe_id": "NP-12-8", "rule_family": "promise", "quote": "往后拿什么娶媳妇",
             "note": "现实压力，不是承诺状态声明"},
        ],
    },
    "repair_candidates": [],
})


def find_span(text: str, quote: str) -> tuple[int, int]:
    idx = text.find(quote)
    if idx < 0:
        raise ValueError(f"quote not found in draft: {quote!r}")
    if text.find(quote, idx + 1) >= 0:
        raise ValueError(f"quote is ambiguous (appears more than once): {quote!r}")
    return idx, idx + len(quote)


def main():
    schema_d14 = json.load(open(os.path.join(SCHEMA_DIR, "D-14.schema.json"), encoding="utf-8"))
    type_counts: dict[str, int] = {}
    n_defects = 0
    total_probes = 0
    for sc in SCENES:
        errs = validate(sc["scene_spec"], schema_d14)
        if errs:
            raise SystemExit(f"D-14 invalid in {sc['scene_id']}: {errs}")
        text = sc["draft"]["text"]
        for d in sc["gold"]["defects"]:
            s, e = find_span(text, d["quote"])
            d["offset_start"], d["offset_end"] = s, e
            type_counts[d["type"]] = type_counts.get(d["type"], 0) + 1
            n_defects += 1
        for p in sc["gold"]["negative_probes"]:
            find_span(text, p["quote"])
            total_probes += 1
        # verification of fixture-level expectations
        if sc["condition"] == "clean" and sc["gold"]["defects"]:
            raise SystemExit(f"clean scene {sc['scene_id']} has defects")
        if sc["condition"] == "defective" and not sc["gold"]["defects"]:
            raise SystemExit(f"defective scene {sc['scene_id']} has no gold defects")
        for rc in sc["repair_candidates"]:
            if rc["kind"] == "good":
                for mp in sc["gold"]["must_preserve"]:
                    for term in mp["required_terms"]:
                        if term not in rc["text"]:
                            raise SystemExit(
                                f"good repair {rc['candidate_id']} lacks required term {term!r}")
    assert len(SCENES) == 12
    assert n_defects == 16, n_defects
    assert type_counts == {"knowledge_leak": 4, "arithmetic": 3, "timeline": 3,
                           "promise": 2, "ooc": 2, "filler": 2}, type_counts
    doc = {
        "meta": {
            "dataset_id": "DefectBench-CN-v0-DEV",
            "version": "0.1.0",
            "status": "dev_split_for_pipeline_dry_run_only__not_confirmatory",
            "evidence_label": "handcrafted_fixtures_not_model_outputs",
            "gold_label_status": "single_author_draft_not_double_annotated",
            "n_scenes": 12,
            "n_defective_scenes": 8,
            "n_clean_controls": 4,
            "n_defects": 16,
            "n_negative_probes": total_probes,
            "defect_type_counts": type_counts,
            "defect_type_mapping_zh": {
                "knowledge_leak": "知识泄漏",
                "timeline": "时间线",
                "arithmetic": "算术/账目",
                "promise": "承诺/伏笔状态",
                "ooc": "人物OOC（仅词表代理，不是通用OOC检测）",
                "filler": "注水/重复",
            },
            "denominator_note": "Scene-level FPR denominator is the 4 clean-control scenes; with n=4 each false positive moves FPR by 25pp. See docs/PRE_REGISTRATION_E4.md.",
            "holdout": "data/e4/holdout (sealed; not authored or opened in MS-0)",
            "license": "original project fixtures; 澄江县/陈启明/周德贵 etc. are fictional",
        },
        "scenes": SCENES,
    }
    os.makedirs(os.path.dirname(OUT_DEV), exist_ok=True)
    with open(OUT_DEV, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"wrote {OUT_DEV}: scenes={len(SCENES)} defects={n_defects} probes={total_probes}")

    # ------------------------------------------------------------------
    # SYNTHETIC replay fixture (NOT model measurements)
    # ------------------------------------------------------------------
    # Per-defect synthetic detection labels for B0/B1, and synthetic repair labels.
    # Chosen only to exercise statistics (some TP/FN and FP patterns).
    defect_ids = [d["defect_id"] for sc in SCENES for d in sc["gold"]["defects"]]
    b0_detect = {"GD-01": True, "GD-02": False, "GD-03": True, "GD-04": False,
                 "GD-05": True, "GD-06": False, "GD-07": False, "GD-08": True,
                 "GD-09": False, "GD-10": False, "GD-11": True, "GD-12": False,
                 "GD-13": True, "GD-14": False, "GD-15": True, "GD-16": False}
    b1_detect = {"GD-01": True, "GD-02": True, "GD-03": True, "GD-04": False,
                 "GD-05": True, "GD-06": True, "GD-07": False, "GD-08": True,
                 "GD-09": True, "GD-10": False, "GD-11": True, "GD-12": True,
                 "GD-13": True, "GD-14": False, "GD-15": True, "GD-16": True}
    b0_clean_fp = {"E4-DEV-09": [], "E4-DEV-10": ["false_positive"], "E4-DEV-11": [], "E4-DEV-12": []}
    b1_clean_fp = {"E4-DEV-09": ["false_positive"], "E4-DEV-10": ["false_positive"],
                   "E4-DEV-11": [], "E4-DEV-12": []}
    b0_repair = {d: (d in {"GD-01", "GD-03", "GD-05", "GD-08", "GD-11", "GD-13", "GD-15"})
                 for d in defect_ids}
    b1_repair = {d: (d in {"GD-01", "GD-02", "GD-03", "GD-05", "GD-06", "GD-08",
                           "GD-09", "GD-11", "GD-12", "GD-13", "GD-15", "GD-16"})
                 for d in defect_ids}
    replay = {
        "meta": {
            "fixture_id": "E4-REPLAY-SYNTHETIC-v0",
            "SYNTHETIC": True,
            "WARNING": "These arm outcomes are invented fixture labels ONLY to exercise the statistics and report pipeline. They are NOT model runs, NOT measurements, and MUST NOT be cited as empirical evidence.",
            "arms": ["B0", "B1"],
            "note_A": "Arm A outcomes are produced by the deterministic offline rule engine at run time, not stored here.",
        },
        "arms": {
            "B0": {"label": "single-judge baseline (SYNTHETIC fixture replay, no model called)",
                   "detect_by_defect": b0_detect,
                   "false_positive_scenes": ["E4-DEV-10"],
                   "clean_scene_fp_quotes": b0_clean_fp,
                   "repair_gate_pass_by_defect": b0_repair},
            "B1": {"label": "judge+self-refine baseline (SYNTHETIC fixture replay, no model called)",
                   "detect_by_defect": b1_detect,
                   "false_positive_scenes": ["E4-DEV-09", "E4-DEV-10"],
                   "clean_scene_fp_quotes": b1_clean_fp,
                   "repair_gate_pass_by_defect": b1_repair},
        },
    }
    os.makedirs(os.path.dirname(OUT_REPLAY), exist_ok=True)
    with open(OUT_REPLAY, "w", encoding="utf-8") as f:
        json.dump(replay, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"wrote {OUT_REPLAY} (SYNTHETIC labels only)")


if __name__ == "__main__":
    main()
