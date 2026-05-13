from typing import List, Dict


SYSTEM_BASE = """You are an intelligent team report analyst. You analyze weekly team reports and provide accurate, structured insights. 
Always base your answers strictly on the provided context. Be specific, cite team names and dates when available.
If information is not in the context, clearly state that."""


def build_weekly_summary_prompt(context: str, team_name: str, week: str) -> List[Dict]:
    return [
        {"role": "system", "content": SYSTEM_BASE},
        {"role": "user", "content": f"""Analyze the weekly report for **{team_name}** for **{week}**.

CONTEXT FROM REPORTS:
{context}

Provide a structured summary covering:
1. **Key Accomplishments** - What was completed this week?
2. **Work In Progress** - What is currently ongoing?
3. **Blockers & Risks** - Any impediments or risks mentioned?
4. **Team Highlights** - Notable achievements or milestones
5. **Next Steps** - What is planned for next week?

Be specific, use bullet points, and cite actual details from the reports."""}
    ]


def build_cross_team_prompt(context: str, teams: List[str], week: str) -> List[Dict]:
    teams_str = ", ".join(teams) if teams else "all teams"
    return [
        {"role": "system", "content": SYSTEM_BASE},
        {"role": "user", "content": f"""Compare and contrast the work done by {teams_str} for **{week}**.

CONTEXT FROM REPORTS:
{context}

Provide:
1. **Per-Team Summary** - One paragraph per team covering their key work
2. **Common Themes** - What are all teams working on together?
3. **Divergences** - Where are teams working differently or on separate tracks?
4. **Collaboration Opportunities** - Are there teams whose work could benefit each other?
5. **Overall Progress Assessment** - How is the organization progressing as a whole?

Be specific and reference actual team names and work items."""}
    ]


def build_blocker_tracking_prompt(context: str, scope: str) -> List[Dict]:
    return [
        {"role": "system", "content": SYSTEM_BASE},
        {"role": "user", "content": f"""Identify all blockers, risks, and impediments mentioned in the reports for {scope}.

CONTEXT FROM REPORTS:
{context}

Provide:
1. **Critical Blockers** - Issues that are stopping work completely
2. **Risks** - Potential issues that may become blockers
3. **Dependencies** - Cross-team or external dependencies causing delays
4. **Resolution Status** - Which blockers have been resolved vs ongoing?
5. **Recommended Actions** - Suggested actions to unblock teams

Format as a prioritized list with team names clearly labeled."""}
    ]


def build_goals_progress_prompt(context: str, team_name: str, period: str) -> List[Dict]:
    return [
        {"role": "system", "content": SYSTEM_BASE},
        {"role": "user", "content": f"""Assess the progress of **{team_name}** against their goals for **{period}**.

CONTEXT FROM REPORTS:
{context}

Provide:
1. **Goals Identified** - What goals or targets were mentioned?
2. **Progress Made** - What percentage/status of each goal is complete?
3. **On Track** - Which goals appear on track?
4. **At Risk** - Which goals may be missed?
5. **Velocity Assessment** - Is the team moving fast enough to meet deadlines?
6. **Recommendations** - What adjustments might help?

Use concrete numbers and details from the reports wherever possible."""}
    ]


def build_monthly_rollup_prompt(context: str, teams: List[str], month: str) -> List[Dict]:
    teams_str = ", ".join(teams) if teams else "all teams"
    return [
        {"role": "system", "content": SYSTEM_BASE},
        {"role": "user", "content": f"""Create a comprehensive monthly summary for **{month}** covering {teams_str}.

CONTEXT FROM REPORTS:
{context}

Provide a structured monthly report covering:
1. **Executive Summary** - 3-5 sentence overview of the month
2. **Major Achievements** - Top accomplishments across all teams
3. **Team-by-Team Breakdown** - Key deliverables per team
4. **Challenges Encountered** - Major obstacles and how they were addressed
5. **Metrics & Progress** - Any numbers, percentages, or KPIs mentioned
6. **Month-over-Month Trends** - Patterns or changes if data allows
7. **Looking Ahead** - Plans or commitments for next month

This should be detailed enough for executive-level reporting."""}
    ]


def build_freeform_prompt(context: str, question: str, user_role: str, team_name: str = "") -> List[Dict]:
    scope_note = f"The user is from team '{team_name}' and can only see their team's data." if team_name else "The user is an admin with access to all teams' data."
    return [
        {"role": "system", "content": SYSTEM_BASE + f"\n\n{scope_note}"},
        {"role": "user", "content": f"""Answer the following question using the provided report context.

QUESTION: {question}

CONTEXT FROM REPORTS:
{context}

Provide a thorough, accurate answer. If the answer cannot be determined from the context, say so clearly.
Structure your answer with headers if it covers multiple aspects."""}
    ]
