#!/usr/bin/env python3
"""Generate the HTML quiz app with embedded question data"""

import json
import os
import re

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

def strip_html(text):
    if not text:
        return ''
    text = re.sub(r'<img[^>]*>', '[图片]', text)
    text = re.sub(r'<pre[^>]*>[\s\S]*?</pre>', '[代码块]', text)
    text = re.sub(r'<[^>]+>', '', text)
    text = text.replace('&nbsp;', ' ').replace('&amp;', '&')
    text = text.replace('&lt;', '<').replace('&gt;', '>')
    text = re.sub(r'\\\(|\\\)', '', text)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()

def parse_answer(raw):
    """Normalize answer to a simple letter like 'A', 'B', etc."""
    if not raw:
        return ''
    raw = str(raw).strip()
    # Direct letter
    if raw in 'ABCD':
        return raw
    # Try parsing as JSON: "[['A']]" or "['A']" or '["A"]'
    for _ in range(3):
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, list):
                while isinstance(parsed, list) and parsed:
                    parsed = parsed[0]
                raw = str(parsed)
            else:
                raw = str(parsed)
        except (json.JSONDecodeError, TypeError):
            break
    # Extract first letter A-D
    m = re.search(r'[ABCD]', raw)
    return m.group(0) if m else ''

# Load the question bank
with open(os.path.join(BASE_DIR, '408_全四科题库_846题.json'), 'r', encoding='utf-8') as f:
    all_data = json.load(f)

# Build flat question list with clean fields
questions = []
for subject, qs in all_data.items():
    for q in qs:
        opts_str = q.get('question', '') or ''
        try:
            opts_list = json.loads(opts_str)
            options = opts_list[0] if isinstance(opts_list, list) and opts_list else {}
        except (json.JSONDecodeError, IndexError):
            options = {}

        analysis_raw = q.get('analysis', '') or ''
        if isinstance(analysis_raw, str) and analysis_raw.startswith('[['):
            try:
                parsed = json.loads(analysis_raw)
                if isinstance(parsed, list) and parsed and isinstance(parsed[0], list):
                    analysis_raw = parsed[0][0] if parsed[0] else ''
            except (json.JSONDecodeError, TypeError):
                pass

        questions.append({
            'id': q['id'],
            'subject': subject,
            'year': q.get('year', ''),
            'ordNum': q.get('ordNum', ''),
            'type': q.get('stTypeName', ''),
            'tigan': strip_html(q.get('tigan', '')),
            'options': options,
            'answer': parse_answer(q.get('answer', '')),
            'analysis': strip_html(analysis_raw),
            'kp_path': q.get('knowledgePointPath', ''),
            'kp_detail': q.get('detailedKnowledgePoint', ''),
            'score': q.get('score', 2),
        })

print(f'Total questions: {len(questions)}')

# Build the HTML
html_template = open(os.path.join(BASE_DIR, 'quiz_template.html'), 'r', encoding='utf-8').read()

# Replace data placeholder - use unique markers to prevent boundary issues
data_json = json.dumps(questions, ensure_ascii=False)
html_content = html_template.replace('__QUESTION_DATA_PLACEHOLDER__', data_json)

# Double check: make sure placeholders are gone
assert '__QUESTION_DATA_PLACEHOLDER__' not in html_content, 'Placeholder still present!'

# Write the final HTML
output_path = os.path.join(BASE_DIR, '408刷题助手.html')
with open(output_path, 'w', encoding='utf-8') as f:
    f.write(html_content)

print(f'Generated: {output_path}')
print(f'File size: {os.path.getsize(output_path) / 1024:.0f} KB')
