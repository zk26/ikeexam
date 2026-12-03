# -*- coding: utf-8 -*-
"""
OCR 题目识别模块
支持拍照/图片导入，自动识别题目并解析为题库格式。
支持单题和整页识别（自动切分多题）。
"""
import os
import re
import sys

# 题目类型识别
QTYPE_KEYWORDS = {
    "single": ("单选", "单项选择", "单选题"),
    "multi": ("多选", "多项选择", "多选题"),
    "judge": ("判断", "判断题", "对错"),
    "blank": ("填空", "填空题"),
    "code": ("程序填空", "编程题", "代码"),
}

# 题目分隔模式
QUESTION_PATTERNS = [
    r"^\s*(\d{1,3})[.、．]\s*",           # 1. 2. 3.
    r"^\s*第\s*(\d{1,3})\s*题",           # 第1题
    r"^\s*[(（](\d{1,3})[)）]\s*",         # (1) (2)
    r"^\s*([一二三四五六七八九十]{1,3})[、.．]\s*",  # 一、二、
]

# 选项模式
OPTION_PATTERN = re.compile(
    r"^\s*([A-Fa-f])[.、．)）:：]\s*(.+)$"
)

# 答案模式
ANSWER_PATTERNS = [
    re.compile(r"答案[:：]\s*([A-Fa-f][A-Fa-f\s,，、]*)"),
    re.compile(r"正确答案[:：]\s*([A-Fa-f][A-Fa-f\s,，、]*)"),
    re.compile(r"参考答案[:：]\s*([A-Fa-f][A-Fa-f\s,，、]*)"),
    re.compile(r"答案[:：]\s*(对|错|正确|错误|√|×)"),
]

# 分值模式
SCORE_PATTERNS = [
    re.compile(r"分值[:：]\s*(\d+(?:\.\d+)?)\s*分?"),
    re.compile(r"(\d+(?:\.\d+)?)\s*分"),
    re.compile(r"\[(\d+(?:\.\d+)?)\s*分\]"),
]

# 判断题答案
JUDGE_TRUE = ("对", "正确", "√", "T", "True", "true")
JUDGE_FALSE = ("错", "错误", "×", "F", "False", "false")


def ocr_recognize(image_path, engine="cnocr"):
    """
    对图片进行 OCR 识别，返回文本行列表。
    
    :param image_path: 图片文件路径
    :param engine: OCR 引擎 ("cnocr" 或 "paddle")
    :return: list[str] 识别出的文本行
    """
    if not os.path.isfile(image_path):
        raise FileNotFoundError(f"图片不存在: {image_path}")
    
    if engine == "cnocr":
        return _ocr_cnocr(image_path)
    elif engine == "paddle":
        return _ocr_paddle(image_path)
    else:
        raise ValueError(f"不支持的 OCR 引擎: {engine}")


def _ocr_cnocr(image_path):
    """使用 cnocr 进行识别"""
    try:
        from cnocr import CnOcr
        ocr = CnOcr()
        result = ocr.ocr(image_path)
        lines = []
        for item in result:
            text = item.get("text", "").strip()
            if text:
                lines.append(text)
        return lines
    except ImportError:
        raise ImportError(
            "cnocr 未安装。请运行: pip install cnocr\n"
            "或使用 pip install paddleocr 替代"
        )


def _ocr_paddle(image_path):
    """使用 PaddleOCR 进行识别（备用）"""
    try:
        from paddleocr import PaddleOCR
        ocr = PaddleOCR(use_angle_cls=True, lang="ch", show_log=False)
        result = ocr.ocr(image_path, cls=True)
        lines = []
        if result and result[0]:
            for line in result[0]:
                text = line[1][0].strip()
                if text:
                    lines.append(text)
        return lines
    except ImportError:
        raise ImportError(
            "paddleocr 未安装。请运行: pip install paddleocr"
        )


def parse_questions(lines):
    """
    将 OCR 识别的文本行解析为题目列表。
    
    :param lines: OCR 识别出的文本行
    :return: list[dict] 题目列表，每题包含:
        - qtype: 题型 (single/multi/judge/blank)
        - stem: 题干
        - options: 选项列表
        - answer: 答案
        - score: 分值
    """
    if not lines:
        return []
    
    # 合并文本用于分析
    full_text = "\n".join(lines)
    
    # 识别题目类型
    qtype = _detect_qtype(full_text)
    
    # 按题目分隔
    question_blocks = _split_questions(lines)
    
    # 解析每道题
    questions = []
    for block in question_blocks:
        q = _parse_question_block(block, qtype)
        if q:
            questions.append(q)
    
    return questions


def _detect_qtype(text):
    """根据文本内容识别题目类型"""
    text_lower = text.lower()
    
    # 判断题：包含"判断"或"对/错"
    if any(kw in text for kw in QTYPE_KEYWORDS["judge"]):
        return "judge"
    
    # 多选题：包含"多选"或答案包含多个字母
    if any(kw in text for kw in QTYPE_KEYWORDS["multi"]):
        return "multi"
    
    # 检查答案是否为多个字母（如 ABC, ACD）
    answer_match = re.search(r"答案[:：]\s*([A-Fa-f]{2,})", text)
    if answer_match and len(answer_match.group(1).strip()) > 1:
        return "multi"
    
    # 单选题：包含"单选"或有选项
    if any(kw in text for kw in QTYPE_KEYWORDS["single"]):
        return "single"
    
    # 填空题：包含"填空"
    if any(kw in text for kw in QTYPE_KEYWORDS["blank"]):
        return "blank"
    
    # 默认：如果有选项则为单选，否则为填空
    if re.search(r"[A-Fa-f][.、．)", text):
        return "single"
    return "blank"


def _split_questions(lines):
    """按题目编号分割文本"""
    questions = []
    current = []
    
    for line in lines:
        is_new_question = False
        for pattern in QUESTION_PATTERNS:
            if re.match(pattern, line):
                is_new_question = True
                break
        
        if is_new_question and current:
            questions.append(current)
            current = []
        current.append(line)
    
    if current:
        questions.append(current)
    
    return questions


def _parse_question_block(block, default_qtype="single"):
    """解析单个题目块"""
    if not block:
        return None
    
    text = "\n".join(block)
    
    # 提取题干（去掉题目编号）
    stem = _extract_stem(block)
    if not stem:
        return None
    
    # 提取选项
    options = _extract_options(block)
    
    # 提取答案
    answer = _extract_answer(block, default_qtype)
    
    # 提取分值
    score = _extract_score(block)
    
    # 确定题型
    qtype = default_qtype
    if not options and default_qtype in ("single", "multi"):
        qtype = "blank"
    
    return {
        "qtype": qtype,
        "stem": stem,
        "options": options,
        "answer": answer,
        "score": score,
    }


def _extract_stem(block):
    """提取题干"""
    stem_lines = []
    for line in block:
        # 跳过选项行
        if OPTION_PATTERN.match(line):
            continue
        # 跳过答案行
        if any(p.search(line) for p in ANSWER_PATTERNS):
            continue
        # 跳过纯分值行
        if re.match(r"^\s*[\[（(]?\d+(?:\.\d+)?\s*分[\]）)]?\s*$", line):
            continue
        
        # 去掉题目编号
        cleaned = line
        for pattern in QUESTION_PATTERNS:
            cleaned = re.sub(pattern, "", cleaned, count=1)
        
        if cleaned.strip():
            stem_lines.append(cleaned.strip())
    
    return " ".join(stem_lines)


def _extract_options(block):
    """提取选项"""
    options = []
    for line in block:
        match = OPTION_PATTERN.match(line)
        if match:
            text = match.group(2).strip()
            if text:
                options.append(text)
    return options


def _extract_answer(block, qtype):
    """提取答案"""
    text = "\n".join(block)
    
    for pattern in ANSWER_PATTERNS:
        match = pattern.search(text)
        if match:
            answer = match.group(1).strip()
            
            # 判断题答案标准化
            if qtype == "judge":
                if answer in JUDGE_TRUE:
                    return "对"
                elif answer in JUDGE_FALSE:
                    return "错"
                return answer
            
            # 选择题答案标准化（去掉空格和逗号）
            if qtype in ("single", "multi"):
                answer = re.sub(r"[\s,，、]+", "", answer)
                return answer.upper()
            
            return answer
    
    return ""


def _extract_score(block):
    """提取分值"""
    text = "\n".join(block)
    
    for pattern in SCORE_PATTERNS:
        match = pattern.search(text)
        if match:
            try:
                return float(match.group(1))
            except (ValueError, TypeError):
                continue
    
    return 2.0  # 默认分值


def recognize_and_parse(image_path, engine="cnocr"):
    """
    一步完成 OCR 识别和题目解析。
    
    :param image_path: 图片文件路径
    :param engine: OCR 引擎
    :return: list[dict] 题目列表
    """
    lines = ocr_recognize(image_path, engine)
    questions = parse_questions(lines)
    return questions, lines


def format_question_preview(question):
    """生成题目预览文本（用于 UI 显示）"""
    parts = []
    parts.append(f"【{question['qtype']}】{question['stem']}")
    
    if question['options']:
        for i, opt in enumerate(question['options']):
            letter = chr(65 + i)  # A, B, C, D
            parts.append(f"  {letter}. {opt}")
    
    parts.append(f"  答案: {question['answer']}")
    parts.append(f"  分值: {question['score']}分")
    
    return "\n".join(parts)
