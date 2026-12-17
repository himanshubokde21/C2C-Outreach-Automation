"""Optional AI tailoring for DOCX resumes; keeps source documents untouched."""
import json
import os
from pathlib import Path

from storage import ROOT


def _extract_docx(path):
    try:
        from docx import Document
    except ImportError as exc:
        raise RuntimeError("python-docx is required for resume tailoring") from exc
    doc = Document(path)
    paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
    tables = [[cell.text for row in table.rows for cell in row.cells] for table in doc.tables]
    return doc, paragraphs, tables


def _generate(prompt):
    import requests
    key = os.getenv("GEMINI_API_KEY") or os.getenv("OPENROUTER_API_KEY") or os.getenv("GROQ_API_KEY")
    if not key:
        raise RuntimeError("Configure GEMINI_API_KEY, OPENROUTER_API_KEY, or GROQ_API_KEY")
    if os.getenv("GEMINI_API_KEY"):
        model = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
        response = requests.post(url, json={"contents": [{"parts": [{"text": prompt}]}]}, timeout=60)
        response.raise_for_status()
        text = response.json()["candidates"][0]["content"]["parts"][0]["text"]
    else:
        groq = bool(os.getenv("GROQ_API_KEY")) and not os.getenv("OPENROUTER_API_KEY")
        url = "https://api.groq.com/openai/v1/chat/completions" if groq else "https://openrouter.ai/api/v1/chat/completions"
        model = os.getenv("GROQ_MODEL" if groq else "OPENROUTER_MODEL", "llama-3.3-70b-versatile")
        response = requests.post(url, headers={"Authorization": f"Bearer {key}"}, json={"model": model, "messages": [{"role": "user", "content": prompt}], "response_format": {"type": "json_object"}}, timeout=60)
        response.raise_for_status()
        text = response.json()["choices"][0]["message"]["content"]
    return json.loads(text.strip().removeprefix("```json").removesuffix("```").strip())


def customize_resume(source, job_description, candidate_name="Candidate"):
    source = Path(source)
    if source.suffix.lower() != ".docx":
        raise RuntimeError("Provide a DOCX resume. Convert PDFs to DOCX with pdf2docx before tailoring.")
    doc, paragraphs, tables = _extract_docx(source)
    payload = {"summary": paragraphs[:8], "experience": paragraphs[8:], "skills_tables": tables, "job_description": job_description}
    prompt = "Rewrite only factual resume content to align with this job. Never invent employers, dates, credentials, achievements, or skills. Keep similar length. Return JSON with rewritten_paragraphs (array exactly same length as experience), rewritten_summary (array exactly same length as summary), rewritten_skills (array). Input:\n" + json.dumps(payload, ensure_ascii=False)
    answer = _generate(prompt)
    # Update existing paragraph runs only, retaining paragraph and run styling.
    targets = [p for p in doc.paragraphs if p.text.strip()]
    replacements = list(answer.get("rewritten_summary", [])) + list(answer.get("rewritten_paragraphs", []))
    for paragraph, value in zip(targets, replacements):
        if paragraph.runs:
            paragraph.runs[0].text = str(value)
            for run in paragraph.runs[1:]:
                run.text = ""
    output_dir = ROOT / "scratch"
    output_dir.mkdir(exist_ok=True)
    output = output_dir / f"{source.stem}_tailored.docx"
    doc.save(output)
    try:
        from docx2pdf import convert
        convert(str(output), str(output.with_suffix(".pdf")))
        return output.with_suffix(".pdf")
    except Exception as exc:
        raise RuntimeError(f"Tailored DOCX saved at {output}; PDF conversion needs Microsoft Word: {exc}") from exc
