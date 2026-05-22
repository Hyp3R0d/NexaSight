"""赛题批量答题入口 (项目根级别).

等价于 ``python -m app.competition``, 但作为根目录脚本更直观.

示例:
    python run_competition.py \
        --xlsx "../中兴捧月星匠师巧匠精英挑战赛-超级智能体开发-省赛试题.xlsx" \
        --output result.jsonl \
        --backend mock -v
"""
from app.competition.__main__ import main

if __name__ == "__main__":
    raise SystemExit(main())
