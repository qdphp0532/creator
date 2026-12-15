"""Portable skills are loadable and mapped to pipeline stages."""

from creator.pipeline.skillpack import STAGE_SKILLS, list_skills, load_skill, skill_for_stage
from creator.pipeline.skills import writer_system


def test_all_stage_skills_exist():
    catalog = {row["id"] for row in list_skills()}
    for skill_id in STAGE_SKILLS.values():
        assert skill_id in catalog
        pack = load_skill(skill_id)
        assert pack.name == skill_id
        assert pack.description


def test_reserved_skills_exist():
    for skill_id in ("radar-scan", "lead-scheduler"):
        pack = load_skill(skill_id)
        assert "预留" in pack.body or "Reserved" in pack.description or "reserved" in pack.description.lower()


def test_writer_system_from_article_production():
    text = writer_system(brief="父母独居选电饭煲", style="default", source_count=0)
    assert "电饭煲" in text
    assert "判断要明确" in text or "主笔" in text
    assert "save_draft" in text


def test_skill_for_stage():
    assert skill_for_stage("writing").id == "article-production"
    assert skill_for_stage("discover").id == "topic-discovery"
