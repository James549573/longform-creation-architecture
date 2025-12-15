"""Generate the 17 PH1 core JSON Schema (Draft 2020-12) files.

The generated files are committed under schemas/v1.0/. Run:
    python tools/build_schemas.py
"""
from __future__ import annotations

import json
import os
from typing import Any, Dict, List

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "schemas", "v1.0")
BASE_ID = "https://story-engine.local/schemas/v1.0/"

STORY_TIME = {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}(T\d{2}:\d{2}(:\d{2})?)?$"}
DATETIME = {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(Z|[+-]\d{2}:\d{2})?$"}
UNIT = {"type": "number", "minimum": 0, "maximum": 1}


def obj(props: Dict[str, Any], required: List[str] | None = None,
        additional: bool = False, **extra: Any) -> Dict[str, Any]:
    d: Dict[str, Any] = {"type": "object", "properties": props}
    if required is not None:
        d["required"] = required
    d["additionalProperties"] = additional
    d.update(extra)
    return d


def arr(items: Dict[str, Any], min_items: int | None = None) -> Dict[str, Any]:
    d: Dict[str, Any] = {"type": "array", "items": items}
    if min_items is not None:
        d["minItems"] = min_items
    return d


def str_arr(min_items: int | None = None) -> Dict[str, Any]:
    return arr({"type": "string"}, min_items)


def schema(obj_name: str, title: str, props: Dict[str, Any], required: List[str],
           defs: Dict[str, Any] | None = None, description: str = "") -> Dict[str, Any]:
    full_props = dict(props)
    full_props["schema_version"] = {"const": "1.0"}
    full_req = list(required) + ["schema_version"]
    doc: Dict[str, Any] = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": BASE_ID + obj_name + ".schema.json",
        "title": title,
        "description": description or f"PH1 core contract schema v1.0 for {obj_name} {title}.",
        "type": "object",
        "required": full_req,
        "properties": full_props,
        "additionalProperties": False,
    }
    if defs:
        doc["$defs"] = defs
    return doc


MUST_CHANGE = obj(
    {"dimension": {"enum": ["goal", "relationship", "resource", "knowledge", "promise"]},
     "description": {"type": "string", "minLength": 1},
     "min_delta": {"type": "number", "minimum": 0, "maximum": 1}},
    ["dimension", "description", "min_delta"],
)


def build() -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}

    out["D-01"] = schema("D-01.StoryIntent", "StoryIntent", {
        "intent_id": {"type": "string", "pattern": r"^INT-"},
        "raw_seed": {"type": "string", "minLength": 1},
        "mode": {"enum": ["original_fiction", "adaptation_forbidden", "undeclared"]},
        "genre_tags": str_arr(),
        "constraints": obj({"hard": str_arr(), "soft": str_arr(), "forbidden": str_arr()},
                           ["hard", "soft", "forbidden"]),
        "constraint_ref": {"type": "string"},
        "length_target": {"type": "string"},
        "pov": {"enum": ["first_person", "third_limited", "third_omniscient", "multi"]},
        "assumptions": arr(obj({
            "text": {"type": "string"},
            "confidence": UNIT,
            "reversible": {"type": "boolean"},
            "decided_by": {"type": "string"},
        }, ["text", "confidence", "reversible", "decided_by"])),
        "status": {"enum": ["open", "clarified", "frozen"]},
    }, ["intent_id", "raw_seed", "mode", "genre_tags", "constraints", "assumptions"],
        description="Normalized minimal authored intent (D-01).")

    out["D-02"] = schema("D-02.ReadingValueProfile", "ReadingValueProfile", {
        "value_id": {"type": "string"},
        "intent_id": {"type": "string", "pattern": r"^INT-"},
        "audience_hypothesis": str_arr(),
        "contract": obj({"core_experience": str_arr(), "must_have": str_arr(),
                         "delight": str_arr(), "taboo": str_arr()},
                        ["core_experience", "must_have", "delight", "taboo"]),
        "expectation_gaps": arr(obj({
            "gap": {"type": "string"},
            "scope": {"type": "string"},
            "confidence": UNIT,
            "source": {"enum": ["author", "licensed_market", "prior"]},
        }, ["gap", "scope", "confidence", "source"])),
        "confidence": UNIT,
        "evidence_refs": str_arr(),
    }, ["value_id", "intent_id", "audience_hypothesis", "contract",
        "expectation_gaps", "confidence", "evidence_refs"])

    out["D-03"] = schema("D-03.ThemeFrame", "ThemeFrame", {
        "theme_id": {"type": "string"},
        "intent_id": {"type": "string", "pattern": r"^INT-"},
        "genre_contract": str_arr(),
        "emotional_rewards": str_arr(),
        "cognitive_rewards": str_arr(),
        "social_rewards": str_arr(),
        "forbidden_moves": str_arr(),
        "tensions": str_arr(),
        "evidence_refs": str_arr(),
    }, ["theme_id", "intent_id", "genre_contract", "emotional_rewards",
        "cognitive_rewards", "forbidden_moves", "evidence_refs"])

    out["D-06"] = schema("D-06.WorldModel", "WorldModel", {
        "world_id": {"type": "string"},
        "period": obj({"start": {"type": "string"}, "calendar": {"type": "string"},
                       "region": {"type": "string"}}, ["start", "calendar", "region"]),
        "rules": arr(obj({
            "rule_id": {"type": "string"}, "type": {"type": "string"},
            "text": {"type": "string"}, "effects": str_arr(),
            "confidence": UNIT, "historical_refs": str_arr(),
        }, ["rule_id", "type", "text", "effects", "confidence", "historical_refs"])),
        "places": arr(obj({"place_id": {"type": "string"}, "name": {"type": "string"},
                           "attributes": {"type": "object"}}, ["place_id", "name", "attributes"])),
        "organizations": arr(obj({"org_id": {"type": "string"}, "name": {"type": "string"},
                                  "interests": str_arr(), "resources": {"type": "object"}},
                                 ["org_id", "name", "interests", "resources"])),
        "resource_ledger": {"type": "object"},
        "historical_facts": arr(obj({
            "fact_id": {"type": "string"}, "text": {"type": "string"},
            "status": {"enum": ["true_verified", "true_pending", "fictional"]},
            "visible_to_characters": {"type": "boolean"},
            "source_refs": str_arr(),
        }, ["fact_id", "text", "status", "visible_to_characters", "source_refs"])),
        "fictional_disclosures": arr(obj({"id": {"type": "string"}, "text": {"type": "string"}},
                                         ["id", "text"])),
        "version": {"type": "integer", "minimum": 1},
    }, ["world_id", "period", "rules", "places", "organizations",
        "resource_ledger", "historical_facts", "fictional_disclosures"])

    out["D-07"] = schema("D-07.Character", "Character", {
        "char_id": {"type": "string", "pattern": r"^CH-"},
        "name": {"type": "string", "minLength": 1},
        "role": {"enum": ["protagonist", "deuteragonist", "antagonist", "ally",
                          "foil", "minor", "crowd"]},
        "identity": obj({"age": {"type": "integer", "minimum": 0},
                         "origin": {"type": "string"}, "occupation": {"type": "string"},
                         "social_standing": {"type": "string"}, "family": {"type": "string"}},
                        ["age", "origin", "occupation", "social_standing", "family"]),
        "values": arr(obj({"value": {"type": "string"}, "weight": UNIT}, ["value", "weight"])),
        "goals": arr(obj({
            "goal_id": {"type": "string"},
            "level": {"enum": ["ultimate", "arc", "scene"]},
            "text": {"type": "string"}, "deadline": {"type": "string"},
            "status": {"type": "string"},
        }, ["goal_id", "level", "text"])),
        "desires": str_arr(),
        "resources": obj({"cash": {"type": "number"}, "credit_line": {"type": "number"},
                          "network": str_arr(), "information": str_arr()}),
        "capabilities": arr(obj({"skill": {"type": "string"}, "level": UNIT,
                                 "cost": {"type": "string"}},
                                ["skill", "level", "cost"])),
        "limitations": str_arr(),
        "beliefs_ref": str_arr(),
        "misbeliefs": str_arr(),
        "relationships": arr(obj({"to": {"type": "string"}, "type": {"type": "string"},
                                  "trust": UNIT, "fear": UNIT, "leverage": UNIT},
                                 ["to", "type", "trust", "fear", "leverage"])),
        "behavioral_tendencies": str_arr(),
        "risk_preference": obj({"type": {"type": "string"}, "loss_aversion": UNIT,
                                "note": {"type": "string"}}, ["type", "note"]),
        "commitments": arr(obj({"promise_id": {"type": "string"}, "to": {"type": "string"},
                                "text": {"type": "string"}, "due": {"type": "string"}},
                               ["promise_id", "to", "text", "due"])),
        "history": arr(obj({"event_id": {"type": "string"},
                            "chapter": {"type": "integer", "minimum": 0},
                            "summary": {"type": "string"}},
                           ["event_id", "chapter", "summary"])),
        "sim_level": {"enum": ["CHAR-T0_scripted", "CHAR-T1_state_machine",
                               "CHAR-T2_utility", "CHAR-T3_llm_actor", "CHAR-T4_reflective"]},
        "change_log": arr(obj({"chapter": {"type": "integer"}, "change": {"type": "string"},
                               "cause_event": {"type": "string"}, "cost": {"type": "string"}},
                              ["chapter", "change", "cause_event", "cost"])),
    }, ["char_id", "name", "role", "identity", "values", "goals", "desires", "resources",
        "capabilities", "limitations", "misbeliefs", "relationships",
        "behavioral_tendencies", "risk_preference", "commitments", "history"])

    out["D-08"] = schema("D-08.RelationshipEdge", "RelationshipEdge", {
        "edge_id": {"type": "string"},
        "from": {"type": "string", "pattern": r"^CH-"},
        "to": {"type": "string", "pattern": r"^CH-"},
        "type": {"type": "string"},
        "trust": UNIT, "fear": UNIT, "leverage": UNIT,
        "debt": {"type": ["string", "null"]},
        "notes": {"type": "string"},
        "last_event": {"type": "string", "pattern": r"^EV-"},
        "version": {"type": "integer", "minimum": 1},
    }, ["edge_id", "from", "to", "type", "trust", "fear", "leverage", "debt", "last_event"])

    out["D-09"] = schema("D-09.StoryDrive", "StoryDrive", {
        "drive_id": {"type": "string", "pattern": r"^DRV-"},
        "type": {"enum": ["survival", "resource_race", "relationship", "mystery",
                          "identity", "institution", "growth", "countdown"]},
        "statement": {"type": "string", "minLength": 1},
        "stakes": obj({"win": {"type": "string"}, "lose": {"type": "string"}}, ["win", "lose"]),
        "clock": obj({"kind": {"type": "string"}, "due": {"type": "string"},
                      "visible_to_reader": {"type": "boolean"}},
                     ["kind", "due", "visible_to_reader"]),
        "linked_characters": str_arr(),
        "linked_promises": str_arr(),
        "intensity": UNIT, "credibility": UNIT, "freshness": UNIT,
        "last_escalated_chapter": {"type": "integer", "minimum": 0},
        "expiry_policy": {"type": "string"},
        "status": {"enum": ["active", "dormant", "resolved", "transformed", "abandoned"]},
        "origin_event": {"type": "string", "pattern": r"^EV-"},
        "renewal_of": {"type": "string", "pattern": r"^DRV-"},
    }, ["drive_id", "type", "statement", "stakes", "clock", "linked_characters",
        "linked_promises", "intensity", "credibility", "freshness", "expiry_policy", "status"])

    out["D-13"] = schema("D-13.ChapterPlan", "ChapterPlan", {
        "chapter_plan_id": {"type": "string"},
        "work_id": {"type": "string"},
        "chapter_no": {"type": "integer", "minimum": 1},
        "must_change": arr(MUST_CHANGE),
        "banned": arr(obj({"pattern": {"type": "string"}, "evidence_ref": {"type": "string"}},
                          ["pattern", "evidence_ref"])),
        "exit_conditions": str_arr(),
        "scene_specs": str_arr(),
        "forecast_state_delta": UNIT,
        "status": {"enum": ["planned", "drafting", "blocked", "done"]},
    }, ["chapter_plan_id", "work_id", "chapter_no", "must_change", "banned",
        "exit_conditions", "scene_specs", "forecast_state_delta", "status"])

    out["D-14"] = schema("D-14.SceneSpec", "SceneSpec", {
        "scene_id": {"type": "string", "pattern": r"^SC-"},
        "chapter_no": {"type": "integer", "minimum": 1},
        "order": {"type": "integer", "minimum": 1},
        "pov": {"anyOf": [
            {"enum": ["first_person", "third_limited", "third_omniscient", "multi"]},
            {"type": "string", "pattern": r"^CH-"},
        ]},
        "time": STORY_TIME,
        "place": {"type": "string", "pattern": r"^PLC-"},
        "cast": arr({"type": "string", "pattern": r"^CH-"}),
        "purpose": {"type": "string", "minLength": 1},
        "must_change": arr(MUST_CHANGE),
        "conflict_source": {"type": "string", "minLength": 1},
        "visible_facts": str_arr(),
        "forbidden_leaks": str_arr(),
        "target_words": {"type": "integer", "minimum": 1},
        "exit_condition": {"type": "string", "minLength": 1},
        "beats": str_arr(),
    }, ["scene_id", "chapter_no", "order", "pov", "time", "place", "cast", "purpose",
        "must_change", "conflict_source", "visible_facts", "forbidden_leaks",
        "target_words", "exit_condition"])

    out["D-17"] = schema("D-17.EvalReport", "EvalReport", {
        "eval_id": {"type": "string", "pattern": r"^EVAL-"},
        "target_type": {"enum": ["scene", "chapter", "volume", "concept", "work"]},
        "target_id": {"type": "string", "minLength": 1},
        "rubric_version": {"type": "string", "minLength": 1},
        "policy_version": {"type": "string"},
        "hard_violations": arr(obj({
            "rule_id": {"type": "string"},
            "evidence": {"anyOf": [{"type": "string"}, {"type": "object"}]},
            "severity": {"type": "string"},
        }, ["rule_id", "evidence", "severity"])),
        "scores": {"type": "object", "additionalProperties": UNIT},
        "confidence": UNIT,
        "reviewers": arr(obj({
            "type": {"enum": ["rule", "llm", "human"]},
            "model_id": {"type": "string"}, "anchor_set_version": {"type": "string"},
        }, ["type"])),
        "disagreement": obj({"pairwise": {"type": "number"},
                             "flip_rate": UNIT}),
        "evidence_refs": str_arr(),
        "gate_result": {"enum": ["pass", "fail", "needs_review"]},
    }, ["eval_id", "target_type", "target_id", "rubric_version", "hard_violations",
        "scores", "confidence", "reviewers", "evidence_refs"],
        description="EvalReport (D-17). Scores are per-dimension only; no single total by default.")

    out["D-18"] = schema("D-18.CanonFact", "CanonFact", {
        "fact_id": {"type": "string", "pattern": r"^F-"},
        "world_id": {"type": "string"},
        "statement": {"type": "string", "minLength": 1},
        "valid_from": STORY_TIME,
        "valid_to": STORY_TIME,
        "status": {"enum": ["true", "retconned", "disputed"]},
        "source_event": {"type": "string", "pattern": r"^EV-"},
        "truth_scope": {"enum": ["objective", "official_record", "rumor_as_fact"]},
        "tags": str_arr(),
        "spoiler_level": {"type": "integer", "minimum": 0, "maximum": 3},
        "supersedes": {"type": "string", "pattern": r"^F-"},
    }, ["fact_id", "world_id", "statement", "valid_from", "status", "source_event", "tags"])

    out["D-19"] = schema("D-19.Belief", "Belief", {
        "belief_id": {"type": "string", "pattern": r"^BLF-"},
        "char_id": {"type": "string", "pattern": r"^CH-"},
        "fact_id": {"type": "string", "pattern": r"^F-"},
        "content": {"type": "string", "minLength": 1},
        "truth_value": {"type": "boolean"},
        "confidence": UNIT,
        "source": {"enum": ["witnessed", "told", "inferred", "hearsay", "self_deception"]},
        "acquired_at": STORY_TIME,
        "source_event": {"type": "string", "pattern": r"^EV-"},
        "visibility": {"anyOf": [
            {"const": "private"},
            {"type": "object", "required": ["shared_with"],
             "properties": {"shared_with": arr({"type": "string", "pattern": r"^CH-"})},
             "additionalProperties": False},
        ]},
        "revisable_by": str_arr(),
        "emotional_weight": UNIT,
        "status": {"enum": ["active", "doubted", "replaced"]},
    }, ["belief_id", "char_id", "content", "truth_value", "confidence", "source",
        "acquired_at", "source_event", "visibility"])

    out["D-20"] = schema("D-20.Event", "Event", {
        "event_id": {"type": "string", "pattern": r"^EV-"},
        "world_id": {"type": "string"},
        "type": {"type": "string", "minLength": 1},
        "story_time": STORY_TIME,
        "sequence": {"type": "integer", "minimum": 0},
        "actor": {"anyOf": [{"type": "string", "pattern": r"^(CH-|ORG-)"}, {"const": "ENV"}]},
        "participants": str_arr(),
        "witnesses": str_arr(),
        "location": {"type": "string"},
        "causes": str_arr(),
        "effects": arr(obj({"fact_id": {"type": "string", "pattern": r"^F-"},
                            "op": {"type": "string"},
                            "payload": {}}, ["op"])),
        "irreversible": {"type": "boolean"},
        "visibility": {"enum": ["public", "private", "secret"]},
        "canonical": {"type": "boolean"},
        "source_text_ref": {"type": "string"},
    }, ["event_id", "world_id", "type", "story_time", "sequence", "actor",
        "participants", "witnesses", "causes", "effects", "irreversible", "visibility"])

    out["D-22"] = schema("D-22.ReaderState", "ReaderState", {
        "reader_state_id": {"type": "string"},
        "work_id": {"type": "string"},
        "up_to_chapter": {"type": "integer", "minimum": 0},
        "reader_known_facts": arr({"type": "string", "pattern": r"^F-"}),
        "open_questions": arr({"type": "string", "pattern": r"^PRM-"}),
        "suspicions": arr(obj({"promise_id": {"type": "string"},
                               "level": UNIT}, ["promise_id", "level"])),
        "reader_emotion_curve": arr(obj({
            "chapter": {"type": "integer", "minimum": 0},
            "valence": {"type": "number", "minimum": -1, "maximum": 1},
            "arousal": UNIT,
        }, ["chapter", "valence", "arousal"])),
        "source_text_refs": str_arr(),
    }, ["reader_state_id", "work_id", "up_to_chapter", "reader_known_facts",
        "open_questions", "suspicions", "reader_emotion_curve"])

    out["D-24"] = schema("D-24.DecisionRecord", "DecisionRecord", {
        "decision_id": {"type": "string"},
        "actor": {"enum": ["author", "system", "policy"]},
        "decision_type": {"enum": ["concept_select", "path_select", "replan",
                                   "author_override", "policy_promote", "rollback", "other"]},
        "inputs": str_arr(),
        "options": arr(obj({"id": {"type": "string"}, "summary": {"type": "string"}},
                           ["id", "summary"])),
        "chosen": {"type": "string"},
        "reason": {"type": "string", "minLength": 1},
        "confidence": UNIT,
        "reversible": {"type": "boolean"},
        "supersedes": {"type": "string"},
        "created_at": DATETIME,
    }, ["decision_id", "actor", "decision_type", "inputs", "options", "chosen",
        "reason", "reversible", "created_at"])

    out["D-36"] = schema("D-36.CostLedger", "CostLedger", {
        "ledger_id": {"type": "string"},
        "trace_id": {"type": "string"},
        "task_ref": {"type": "string"},
        "module_id": {"type": "string", "pattern": r"^M-\d+$"},
        "model_id": {"type": "string"},
        "model_version": {"type": "string"},
        "prompt_version": {"type": "string"},
        "policy_version": {"type": "string"},
        "tokens_in": {"type": "integer", "minimum": 0},
        "tokens_out": {"type": "integer", "minimum": 0},
        "cached": {"type": "boolean"},
        "cost_rmb": {"type": "number", "minimum": 0},
        "timestamp": DATETIME,
    }, ["ledger_id", "trace_id", "task_ref", "module_id", "model_id",
        "tokens_in", "tokens_out", "cost_rmb", "timestamp"])

    out["D-38"] = schema("D-38.RevisionRecord", "RevisionRecord", {
        "revision_id": {"type": "string"},
        "world_id": {"type": "string"},
        "targets": str_arr(),
        "old_values": arr({"type": "object"}),
        "new_values": arr({"type": "object"}),
        "reason": {"type": "string", "minLength": 1},
        "actor": {"enum": ["author", "system"]},
        "affected_chapters": arr({"type": "integer", "minimum": 0}),
        "needs_rebuild": {"type": "boolean"},
        "created_at": DATETIME,
    }, ["revision_id", "world_id", "targets", "old_values", "new_values",
        "reason", "actor", "created_at"])

    return out


def main() -> None:
    os.makedirs(OUT, exist_ok=True)
    docs = build()
    for key, doc in docs.items():
        path = os.path.join(OUT, key + ".schema.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, indent=2)
            f.write("\n")
    index = {
        "schema_set": "story-engine-ph1-core",
        "version": "1.0.0",
        "json_schema_dialect": "https://json-schema.org/draft/2020-12/schema",
        "objects": [{"object_id": k, "file": k + ".schema.json",
                     "title": d["title"]} for k, d in sorted(docs.items())],
        "notes": [
            "Generated by tools/build_schemas.py; do not hand-edit generated files.",
            "schema_version is required and const '1.0' on all objects (v1.0 freeze).",
            "Generic common fields id/created_at/created_by/trace_id from 数据契约.json meta are NOT forced here; see ADR-0001 (CF-01).",
            "format is treated as an annotation by the bundled offline validator; dates/times are constrained by pattern.",
        ],
    }
    with open(os.path.join(OUT, "index.json"), "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"wrote {len(docs)} schemas to {OUT}")


if __name__ == "__main__":
    main()
