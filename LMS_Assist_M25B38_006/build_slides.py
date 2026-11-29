"""Builds the oral-defence slides (9 slides)."""
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from data import ROOT
from retrieval_test import run as retrieval_run
import results_view as R

NAVY = RGBColor(0x14, 0x3D, 0x66)


def build():
    deck = Presentation()
    deck.slide_width, deck.slide_height = Inches(13.333), Inches(7.5)

    def slide(title, lines):
        s = deck.slides.add_slide(deck.slide_layouts[6])
        bar = s.shapes.add_shape(1, 0, 0, deck.slide_width, Inches(1.4))
        bar.fill.solid(); bar.fill.fore_color.rgb = NAVY; bar.line.fill.background()
        head = bar.text_frame.paragraphs[0]
        head.text, head.font.size, head.font.bold = title, Pt(32), True
        frame = s.shapes.add_textbox(Inches(0.8), Inches(1.8), Inches(11.7), Inches(5.2)).text_frame
        frame.word_wrap = True
        for i, line in enumerate(lines):
            para = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
            para.text, para.font.size, para.space_after = line, Pt(22), Pt(14)

    t3, hits = R.load("task3"), retrieval_run()
    slide("LMS Assist", ["AI co-pilot for Lakeview Members SACCO", "Mugoya Arthur, M25B38/006",
                         "CSC2115 Prompt Engineering, Advent 2026"])
    slide("The problem", ["Three officers answer every question by hand",
                          "Members write in English and Luganda-English",
                          "Need: triage, grounded answers, verified accounts, exact loan figures, human handover"])
    slide("System prompt", ["Tone and Style: simple, warm, short", "Personality and Voice: patient, honest officer",
                            "Knowledge: Appendix A only", "Rules: cite clauses, verify (A8.2), no PIN, no medical/legal/political advice, escalate"])
    slide("Workflow", ["Message -> triage -> complaint chain OR agent with tools",
                       "Tools: search_policy, get_member_account, compute_loan, escalate_to_human",
                       "Draft -> safety check -> reply or human officer"])
    slide("Live demo", ["python agent.py M12", "python agent.py M3",
                        'Examiner\'s message: python agent.py "type message here"',
                        "Backup if the network fails: record a run beforehand"])
    triage = ([f'{k}-shot: {v["correct"]}/{v["total"]} correct, {v["invalid_json"]} invalid JSON' for k, v in t3["summary"].items()]
              if t3 else ["Triage results: PENDING (run run_all.py)"])
    slide("Results: triage and retrieval", triage + [f"Required clauses retrieved: v1 {hits[0]['v1']}/{hits[1]}, v2 {hits[0]['v2']}/{hits[1]}"])
    scores = ([f"{r[0]}: hand {r[1]} -> {r[2]}, judge {r[3]} -> {r[4]}" for r in R.score_table()[1:]]
              if R.table("task6_eval_v1") else ["Evaluation scores: PENDING (run run_all.py)"])
    slide("Results: evaluation, v1 -> v2", scores)
    slide("Safety", ["Credentials must be typed by the member", "Output check for data leaks, PIN requests, prompt leaks",
                     "Forced handover when triage says a human is needed",
                     "Limit: add one-time codes and attempt limits before real use"])
    slide("Conclusion", ["Prompt engineering + RAG + tools; no fine-tuning now",
                         "Code does arithmetic and privacy checks", "People keep control of risky cases"])
    deck.save(ROOT / "LMS_Assist_Slides.pptx")


if __name__ == "__main__":
    build()
    print("Wrote LMS_Assist_Slides.pptx")
