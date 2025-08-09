import os
import time
import logging
from typing import Any

from openai import OpenAI


logger = logging.getLogger("uxray.report")


def generate_ux_report(*, cleaned_summary: str, file_key: str, openai_api_key: str) -> str:
    """Use OpenAI GPT-4o to generate a UX heuristic audit report in Markdown."""
    client = OpenAI(api_key=openai_api_key)

    system_instructions = (
        "You are an expert UX auditor. Analyze the provided Figma prototype summary using Nielsen's 10 usability heuristics. "
        "Be specific, actionable, and concise. If information is missing, call it out explicitly without hallucinating. "
        "Return only Markdown with the requested sections."
    )

    user_prompt = f"""
Please review the following Figma prototype summary and produce a UX heuristic audit using Nielsen's 10 principles.

Return Markdown with this exact structure:
## Summary
## ✅ Strengths
## ⚠️ Issues (grouped by heuristic)
## 💡 Recommendations

Guidance:
- Group issues under the appropriate heuristic label (e.g., "Visibility of system status", "Match between system and the real world", etc.).
- Prioritize severity (High/Medium/Low) and potential impact.
- Provide concrete, design-level recommendations.
- Do not fabricate content that isn't implied by the summary.

Context: Figma file key: {file_key}

----- Figma Summary Start -----
{cleaned_summary}
----- Figma Summary End -----
"""

    logger.info("report: requesting completion from OpenAI")
    chat = client.chat.completions.create(
        model="gpt-5-mini",
        messages=[
            {"role": "system", "content": system_instructions},
            {"role": "user", "content": user_prompt},
        ],
    )
    content = (chat.choices[0].message.content or "").strip()
    if not content:
        raise RuntimeError("Empty response from OpenAI Chat Completions API")
    logger.info("report: received completion from OpenAI")
    return content


def save_report(markdown: str, file_key: str) -> str:
    """Save Markdown report into the reports/ folder and return absolute path."""
    base_dir = os.path.dirname(os.path.abspath(__file__))
    reports_dir = os.path.join(base_dir, "reports")
    os.makedirs(reports_dir, exist_ok=True)
    timestamp = time.strftime("%Y%m%d-%H%M%S")
    filename = f"{file_key}-{timestamp}.md"
    abs_path = os.path.join(reports_dir, filename)
    with open(abs_path, "w", encoding="utf-8") as f:
        f.write(markdown)
    logger.info(f"report: saved Markdown to {abs_path}")
    return abs_path


