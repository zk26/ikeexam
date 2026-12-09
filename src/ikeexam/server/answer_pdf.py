# -*- coding: utf-8 -*-
"""生成学生作答原卷 PDF（理论作答、实操记录、画图与拼豆图片）。"""
import io
import json
import os
import re
from xml.sax.saxutils import escape

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.platypus import (Image, PageBreak, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)


# 题目里的 img:文件名.png 说明 语法
_IMG_RE = re.compile(r'img:([^\s]+)(?:\s+(.*))?')


def _text(value):
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def _paragraph(value, style):
    return Paragraph(escape(_text(value)).replace("\n", "<br/>"), style)


def _image_flow(path, resolver, styles):
    resolved = resolver(path) if resolver else path
    if not resolved:
        return _paragraph("图片文件缺失，无法嵌入。", styles["Muted"])
    try:
        with PILImage.open(resolved) as source:
            image = source.convert("RGB")
            image.thumbnail((1200, 1200))
            buffer = io.BytesIO()
            image.save(buffer, format="JPEG", quality=88)
        buffer.seek(0)
        width, height = image.size
        max_width, max_height = 170 * mm, 150 * mm
        scale = min(max_width / width, max_height / height, 1)
        flow = Image(buffer, width=width * scale, height=height * scale)
        flow.hAlign = "CENTER"
        return flow
    except Exception:
        return _paragraph("图片无法读取，无法嵌入。", styles["Muted"])


def _parse_img_text(text, qimg_dir=None):
    """
    把题干/选项里的「img:文件名.png 说明」拆成 (文字部分，图片文件名列表)。
    返回 (display_text, [img_filenames])。
    """
    if not text:
        return ("", [])
    imgs = []
    def _repl(m):
        imgs.append(m.group(1))
        return m.group(2) or ""
    display = _IMG_RE.sub(_repl, text).strip()
    return (display, imgs)


def build_answer_pdf(exam, rows, questions, submissions, drawings, resolver=None):
    """把选中的本场学生合并为一个 PDF，不输出机器标识和 IP。"""
    pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
    base = getSampleStyleSheet()
    styles = {
        "Title": ParagraphStyle("ExamTitle", parent=base["Title"], fontName="STSong-Light",
                                fontSize=20, leading=28, alignment=TA_CENTER, spaceAfter=12),
        "Heading": ParagraphStyle("ExamHeading", parent=base["Heading2"],
                                  fontName="STSong-Light", fontSize=14, leading=20,
                                  textColor=colors.HexColor("#1e3a5f"), spaceBefore=10,
                                  spaceAfter=6),
        "Body": ParagraphStyle("ExamBody", parent=base["BodyText"], fontName="STSong-Light",
                               fontSize=10, leading=16, spaceAfter=5),
        "Muted": ParagraphStyle("ExamMuted", parent=base["BodyText"], fontName="STSong-Light",
                                fontSize=9, leading=14, textColor=colors.HexColor("#666666")),
        "Question": ParagraphStyle("ExamQuestion", parent=base["BodyText"],
                                   fontName="STSong-Light", fontSize=10.5, leading=17,
                                   spaceBefore=7, spaceAfter=4),
    }
    output = io.BytesIO()
    document = SimpleDocTemplate(output, pagesize=A4, leftMargin=18 * mm,
                                rightMargin=18 * mm, topMargin=18 * mm,
                                bottomMargin=18 * mm,
                                title=f"{exam.get('title', '考试')} · 学生作答原卷",
                                author="iKeExam")
    story = [Paragraph(escape(_text(exam.get("title") or "考试") + " · 学生作答原卷"),
                       styles["Title"]),
             _paragraph(f"班级：{exam.get('klass') or '未分班'}    考号：{exam.get('code') or '—'}",
                        styles["Muted"]),
             Spacer(1, 8)]

    for row_index, row in enumerate(rows):
        if row_index:
            story.append(PageBreak())
        pid = int(row.get("participant_id") or 0)
        hostname = row.get("hostname") or ""
        name = row.get("name") or "未命名"
        story.append(Paragraph(escape(f"座位 {row.get('seat') or '—'} · {name}"),
                               styles["Heading"]))
        summary = [
            ["理论", _text(row.get("theory")), "理论满分", _text(row.get("theory_full"))],
            ["实操", _text(row.get("practice") if row.get("practice") is not None else "未交"),
             "实操满分", _text(row.get("practice_full") or "—")],
            ["总分", _text(row.get("total")), "交卷", "已交" if row.get("submitted") else "未交"],
        ]
        table = Table(summary, colWidths=[25 * mm, 40 * mm, 25 * mm, 40 * mm])
        table.setStyle(TableStyle([
            ("FONTNAME", (0, 0), (-1, -1), "STSong-Light"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#eef3f8")),
            ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#eef3f8")),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        story.extend([table, Spacer(1, 8), Paragraph("理论作答", styles["Heading"])])
        for number, question in enumerate(row.get("_questions") or questions, 1):
            stem = question.get("stem") or ""
            options = question.get("options") or []
            answer_data = question.get("student_answer")
            answer = answer_data.get("answer") if isinstance(answer_data, dict) else answer_data

            # 题干文字 + 图片
            stem_text, stem_imgs = _parse_img_text(stem)
            story.append(_paragraph(f"第{number}题（{question.get('score', 0)}分）",
                                    styles["Question"]))
            if stem_text:
                story.append(_paragraph(stem_text, styles["Body"]))
            for img_name in stem_imgs:
                story.append(_image_flow(img_name, resolver, styles))

            # 选项文字 + 图片
            for index, option in enumerate(options):
                opt_text, opt_imgs = _parse_img_text(option)
                prefix = f"{chr(65 + index)}. "
                if opt_text:
                    story.append(_paragraph(f"{prefix}{opt_text}", styles["Body"]))
                else:
                    story.append(_paragraph(prefix, styles["Body"]))
                for img_name in opt_imgs:
                    story.append(_image_flow(img_name, resolver, styles))

            if question.get("qtype") == "code" and question.get("code"):
                story.append(_paragraph(f"代码模板：\n{question.get('code')}", styles["Muted"]))
            story.append(_paragraph(f"学生作答：{answer if answer not in (None, '') else '（未作答）'}",
                                    styles["Body"]))
            story.append(_paragraph(f"正确答案：{question.get('answer') or '—'}", styles["Muted"]))
            if isinstance(answer_data, dict):
                story.append(_paragraph(
                    f"判定：{'正确' if answer_data.get('correct') else '错误'}    得分：{answer_data.get('got', 0)}",
                    styles["Muted"]))
        if not questions:
            story.append(_paragraph("本场没有理论题。", styles["Muted"]))

        story.append(Paragraph("实操作答记录", styles["Heading"]))
        practice_rows = [item for item in submissions
                         if (int(item.get("participant_id") or 0) == pid
                             and (pid or item.get("hostname") == hostname))]
        if not practice_rows:
            story.append(_paragraph("没有实操提交记录。", styles["Muted"]))
        for item in practice_rows:
            filename = _text(item.get("filename") or "—").replace(hostname, "")
            story.append(_paragraph(
                f"{item.get('task_name') or '实操题'}：{item.get('score') if item.get('score') is not None else '评分中'}"
                f" / {item.get('full') or '—'} 分\n答卷文件：{filename}",
                styles["Body"]))
            for detail in item.get("detail") or []:
                story.append(_paragraph(
                    f"  {detail.get('id') or '评分点'}：{detail.get('got', 0)}/{detail.get('full', 0)} · {detail.get('msg') or ''}",
                    styles["Muted"]))

        story.append(Paragraph("画图与拼豆作品", styles["Heading"]))
        student_drawings = [item for item in drawings
                            if (int(item.get("participant_id") or 0) == pid
                                and (pid or item.get("hostname") == hostname))]
        if not student_drawings:
            story.append(_paragraph("没有画图或拼豆作品。", styles["Muted"]))
        for kind, title in (("draw", "画图题"), ("beads", "拼豆题")):
            for item in [entry for entry in student_drawings
                         if (entry.get("kind") or "draw") == kind]:
                story.append(Paragraph(title, styles["Question"]))
                story.append(_image_flow(item.get("saved_path"), resolver, styles))
                story.append(Spacer(1, 6))

    def page_number(canvas, _document):
        canvas.saveState()
        canvas.setFont("STSong-Light", 8)
        canvas.setFillColor(colors.HexColor("#777777"))
        canvas.drawCentredString(A4[0] / 2, 9 * mm, f"第 {_document.page} 页")
        canvas.restoreState()

    document.build(story, onFirstPage=page_number, onLaterPages=page_number)
    output.seek(0)
    return output
