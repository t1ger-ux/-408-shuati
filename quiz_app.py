#!/usr/bin/env python3
"""408考研四科刷题软件 - Tkinter GUI"""

import json
import os
import re
import random
import tkinter as tk
from tkinter import ttk, messagebox
from collections import Counter, defaultdict

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(BASE_DIR, "408_全四科题库_846题.json")
PROGRESS_FILE = os.path.join(BASE_DIR, "quiz_progress.json")

class DataManager:
    def __init__(self):
        self.questions = {}  # subject -> list of questions
        self.flat = []       # flat list with _subject field
        self.load()

    def load(self):
        """加载题库JSON"""
        if not os.path.exists(DATA_FILE):
            raise FileNotFoundError(f"题库文件不存在: {DATA_FILE}")
        with open(DATA_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)

        self.questions = {}
        self.flat = []
        for subject, qs in data.items():
            for q in qs:
                q['_subject'] = subject
                q['_options'] = self._parse_options(q.get('question', ''))
                q['_tigan_clean'] = self._strip_html(q.get('tigan', ''))
                q['_analysis_clean'] = self._strip_html(q.get('analysis', ''))
            self.questions[subject] = qs
            self.flat.extend(qs)

    def _parse_options(self, question_str):
        """解析选项JSON为 {'A': '选项内容', ...}"""
        if not question_str:
            return {}
        try:
            opts = json.loads(question_str)
            if isinstance(opts, list) and len(opts) > 0:
                return opts[0]
            return {}
        except (json.JSONDecodeError, IndexError):
            return {}

    def _strip_html(self, text):
        """去除HTML标签"""
        if not text:
            return ''
        text = re.sub(r'<[^>]+>', '', text)
        text = text.replace('&nbsp;', ' ').replace('&amp;', '&').replace('&lt;', '<').replace('&gt;', '>')
        text = re.sub(r'\\\(|\\\)', '', text)
        return text.strip()

    def get_subjects(self):
        return list(self.questions.keys())

    def get_questions(self, subject=None, qtype='单选题'):
        """筛选题目：按科目和题型"""
        if subject and subject != '全部':
            pool = self.questions.get(subject, [])
        else:
            pool = self.flat
        return [q for q in pool if q.get('stTypeName') == qtype]

    def get_knowledge_points(self, subject=None):
        """获取考点列表，按层级组织"""
        kps = defaultdict(list)
        for q in (self.questions.get(subject, []) if subject else self.flat):
            path = q.get('knowledgePointPath', '')
            if path:
                root = path.split('>')[0].strip() if '>' in path else path
                kps[root].append(path)
        # Deduplicate
        result = {}
        for root, paths in kps.items():
            result[root] = list(set(paths))
        return result

    def get_years(self, subject=None):
        """获取年份范围"""
        pool = self.questions.get(subject, []) if subject else self.flat
        years = sorted(set(q.get('year', 0) for q in pool))
        return [y for y in years if y > 0]


class ProgressManager:
    """管理刷题进度和错题"""
    def __init__(self):
        self.data = self._load()
        if 'wrong' not in self.data:
            self.data['wrong'] = {}  # {qid: {'attempts': N, 'last_wrong': date}}
        if 'done' not in self.data:
            self.data['done'] = {}   # {qid: True/False}
        if 'stats' not in self.data:
            self.data['stats'] = {}  # {qid: True}

    def _load(self):
        if os.path.exists(PROGRESS_FILE):
            with open(PROGRESS_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {}

    def save(self):
        with open(PROGRESS_FILE, 'w', encoding='utf-8') as f:
            json.dump(self.data, f, ensure_ascii=False, indent=2)

    def mark_answer(self, qid, correct):
        """记录一道题的作答结果"""
        qid = str(qid)
        self.data['stats'][qid] = correct
        if not correct:
            if qid in self.data['wrong']:
                self.data['wrong'][qid]['attempts'] += 1
            else:
                self.data['wrong'][qid] = {'attempts': 1, 'last_wrong': ''}
        else:
            self.data['wrong'].pop(qid, None)
        self.data['done'][qid] = True
        self.save()

    def get_wrong_ids(self):
        return set(self.data.get('wrong', {}).keys())

    def get_stats(self):
        """返回统计信息"""
        stats = self.data.get('stats', {})
        total = len(stats)
        correct = sum(1 for v in stats.values() if v)
        return {'total': total, 'correct': correct, 'accuracy': correct/total*100 if total > 0 else 0}

    def get_wrong_count(self):
        return len(self.data.get('wrong', {}))


class ScrollableFrame(ttk.Frame):
    """可滚动的Frame"""
    def __init__(self, parent, *args, **kwargs):
        ttk.Frame.__init__(self, parent, *args, **kwargs)
        canvas = tk.Canvas(self, highlightthickness=0)
        scrollbar = ttk.Scrollbar(self, orient='vertical', command=canvas.yview)
        self.scrollable = ttk.Frame(canvas)
        self.scrollable.bind('<Configure>', lambda e: canvas.configure(scrollregion=canvas.bbox('all')))
        canvas.create_window((0, 0), window=self.scrollable, anchor='nw')
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')
        self.canvas = canvas
        # Mouse wheel scrolling
        self.bind_mousewheel(canvas)

    def bind_mousewheel(self, widget):
        def _on_mousewheel(event):
            widget.yview_scroll(-1 * (event.delta // 120), 'units')
        def _bind(e):
            widget.bind_all('<MouseWheel>', _on_mousewheel)
        def _unbind(e):
            widget.unbind_all('<MouseWheel>')
        widget.bind('<Enter>', _bind)
        widget.bind('<Leave>', _unbind)
        self._mousewheel = _on_mousewheel


class QuizApp:
    COLOR_BG = '#f0f0f0'
    COLOR_CORRECT = '#d4edda'
    COLOR_WRONG = '#f8d7da'
    COLOR_PRIMARY = '#4a90d9'
    COLOR_HEADER = '#2c3e50'
    FONT_TITLE = ('Microsoft YaHei', 16, 'bold')
    FONT_HEADING = ('Microsoft YaHei', 13, 'bold')
    FONT_BODY = ('Microsoft YaHei', 11)
    FONT_SMALL = ('Microsoft YaHei', 9)

    def __init__(self):
        self.data = DataManager()
        self.progress = ProgressManager()
        self.root = tk.Tk()
        self.root.title('408考研刷题助手')
        self.root.geometry('900x650')
        self.root.minsize(800, 600)
        self.root.configure(bg=self.COLOR_BG)

        # Configure styles
        self._setup_styles()

        # State
        self.current_subject = tk.StringVar(value='全部')
        self.current_qtype = tk.StringVar(value='单选题')
        self.current_frame = None

        self.show_main_menu()

    def _setup_styles(self):
        style = ttk.Style()
        style.theme_use('clam')
        style.configure('Title.TLabel', font=self.FONT_TITLE, background=self.COLOR_BG)
        style.configure('Heading.TLabel', font=self.FONT_HEADING, background=self.COLOR_BG)
        style.configure('Body.TLabel', font=self.FONT_BODY, background=self.COLOR_BG)
        style.configure('Small.TLabel', font=self.FONT_SMALL, background=self.COLOR_BG)
        style.configure('Primary.TButton', font=self.FONT_BODY, padding=8)
        style.configure('Option.TButton', font=self.FONT_BODY, padding=10, width=40)
        style.configure('Correct.TButton', font=self.FONT_BODY, padding=10, width=40)
        style.configure('Wrong.TButton', font=self.FONT_BODY, padding=10, width=40)

    def _clear_frame(self):
        if self.current_frame:
            self.current_frame.destroy()
            self.current_frame = None

    def show_main_menu(self):
        self._clear_frame()
        self.current_frame = ttk.Frame(self.root)
        self.current_frame.pack(fill='both', expand=True, padx=30, pady=20)

        # Title
        ttk.Label(self.current_frame, text='408 考研刷题助手',
                  font=self.FONT_TITLE, background=self.COLOR_BG).pack(pady=(20, 5))
        ttk.Label(self.current_frame, text='数据结构 | 计算机组成原理 | 操作系统 | 计算机网络',
                  font=self.FONT_SMALL, background=self.COLOR_BG, foreground='#666').pack(pady=(0, 20))

        # Stats bar
        stats = self.progress.get_stats()
        wrong_count = self.progress.get_wrong_count()
        stats_frame = ttk.Frame(self.current_frame)
        stats_frame.pack(pady=10)
        ttk.Label(stats_frame, text=f'已做题: {stats["total"]}  |  正确率: {stats["accuracy"]:.1f}%  |  错题本: {wrong_count}题',
                  font=self.FONT_BODY, background='#e8f4fd', padding=10).pack()

        # Subject & Type selector
        sel_frame = ttk.Frame(self.current_frame)
        sel_frame.pack(pady=15)
        ttk.Label(sel_frame, text='科目:', font=self.FONT_BODY).pack(side='left', padx=(0, 5))
        subjects = ['全部'] + self.data.get_subjects()
        cb1 = ttk.Combobox(sel_frame, textvariable=self.current_subject, values=subjects,
                           state='readonly', width=16, font=('Microsoft YaHei', 10))
        cb1.pack(side='left', padx=5)
        ttk.Label(sel_frame, text='题型:', font=self.FONT_BODY).pack(side='left', padx=(15, 5))
        cb2 = ttk.Combobox(sel_frame, textvariable=self.current_qtype,
                           values=['单选题', '综合题', '问答题'],
                           state='readonly', width=10, font=('Microsoft YaHei', 10))
        cb2.pack(side='left', padx=5)

        # Menu buttons
        btn_frame = ttk.Frame(self.current_frame)
        btn_frame.pack(pady=30)

        buttons = [
            ('顺序刷题', self.start_sequential, '按年份顺序逐题练习'),
            ('随机刷题', self.start_random, '随机抽取，模拟考试'),
            ('考点筛选', self.start_topic, '按考点分类专项突破'),
            ('错题本', self.show_wrong, '重做错题，查漏补缺'),
            ('刷题统计', self.show_stats, '查看各科正确率与进度'),
        ]

        for i, (text, cmd, desc) in enumerate(buttons):
            card = tk.Frame(btn_frame, bg='white', relief='solid', bd=1, padx=2, pady=2)
            card.grid(row=i//3, column=i%3, padx=10, pady=8, ipadx=20, ipady=15)
            btn = tk.Button(card, text=text, command=cmd, font=self.FONT_HEADING,
                          bg=self.COLOR_PRIMARY, fg='white', relief='flat',
                          padx=25, pady=15, cursor='hand2', activebackground='#357abd')
            btn.pack()
            tk.Label(card, text=desc, font=self.FONT_SMALL, bg='white', fg='#888').pack(pady=(5, 0))

    # ==================== Sequential Mode ====================
    def start_sequential(self):
        questions = self._get_filtered()
        if not questions:
            messagebox.showinfo('提示', '当前筛选条件无匹配题目')
            return
        # sort by year then ordNum
        questions.sort(key=lambda q: (q.get('year', 0), q.get('ordNum', 0)))
        self._show_quiz(questions, '顺序刷题')

    # ==================== Random Mode ====================
    def start_random(self):
        questions = self._get_filtered()
        if not questions:
            messagebox.showinfo('提示', '当前筛选条件无匹配题目')
            return
        count = min(len(questions), 40)  # default 40 like real exam
        picked = random.sample(questions, count)
        for q in picked:
            # Shuffle options
            self._shuffle_options(q)
        self._show_quiz(picked, f'随机刷题 ({count}题)')

    def _shuffle_options(self, q):
        """随机打乱选项顺序"""
        opts = q.get('_options', {})
        if not opts:
            return
        keys = list(opts.keys())
        random.shuffle(keys)
        new_opts = {}
        mapping = {}
        for new_key, old_key in enumerate(keys):
            new_letter = chr(ord('A') + new_key)
            new_opts[new_letter] = opts[old_key]
            mapping[old_key] = new_letter
        q['_options'] = new_opts
        q['_answer_mapped'] = mapping.get(q.get('answer', ''), q.get('answer', ''))

    # ==================== Topic Filter Mode ====================
    def start_topic(self):
        self._clear_frame()
        self.current_frame = ttk.Frame(self.root)
        self.current_frame.pack(fill='both', expand=True, padx=20, pady=15)

        # Header
        header = ttk.Frame(self.current_frame)
        header.pack(fill='x', pady=(0, 15))
        ttk.Label(header, text='考点筛选', font=self.FONT_TITLE, background=self.COLOR_BG).pack(side='left')
        ttk.Button(header, text='返回', command=self.show_main_menu).pack(side='right')

        subjects = self._get_subject_list()
        kp_map = {}
        all_roots = set()
        for subj in subjects:
            kps = self.data.get_knowledge_points(subj)
            kp_map[subj] = kps
            all_roots.update(kps.keys())

        # Display topic tree
        sf = ScrollableFrame(self.current_frame)
        sf.pack(fill='both', expand=True)

        subj_var = tk.StringVar(value=subjects[0] if subjects else '全部')

        # Subject tabs
        tab_frame = ttk.Frame(sf.scrollable)
        tab_frame.pack(fill='x', pady=(0, 10))
        for i, subj in enumerate(subjects):
            ttk.Radiobutton(tab_frame, text=subj, variable=subj_var, value=subj).pack(side='left', padx=5)

        # Topic buttons
        topic_frame = ttk.Frame(sf.scrollable)
        topic_frame.pack(fill='x')

        def show_topics(*args):
            for w in topic_frame.winfo_children():
                w.destroy()
            subj = subj_var.get()
            kps = kp_map.get(subj, {})
            if not kps:
                ttk.Label(topic_frame, text='该科目暂无考点数据', font=self.FONT_BODY).pack(pady=20)
                return

            for root_path in sorted(kps.keys()):
                sub_paths = kps[root_path]
                questions_in_kp = []
                for path in sub_paths:
                    for q in self.data.get_questions(subj if subj != '全部' else None):
                        if q.get('knowledgePointPath', '') == path:
                            questions_in_kp.append(q)

                count = len(questions_in_kp)
                if count == 0:
                    continue

                row = ttk.Frame(topic_frame)
                row.pack(fill='x', pady=3)
                btn = tk.Button(row, text=f'{root_path}  ({count}题)', font=self.FONT_BODY,
                              bg='white', relief='solid', bd=1, padx=15, pady=8,
                              anchor='w', cursor='hand2',
                              command=lambda qs=questions_in_kp, rp=root_path: self._show_quiz(qs, f'考点: {rp}'))
                btn.pack(fill='x')

        subj_var.trace('w', show_topics)
        show_topics()

    # ==================== Wrong Answer Mode ====================
    def show_wrong(self):
        wrong_ids = self.progress.get_wrong_ids()
        if not wrong_ids:
            messagebox.showinfo('错题本', '暂无错题，继续加油！')
            return
        questions = []
        for q in self.data.flat:
            if str(q['id']) in wrong_ids:
                questions.append(q)
        self._show_quiz(questions, f'错题本 ({len(questions)}题)')

    def show_stats(self):
        """显示刷题统计"""
        self._clear_frame()
        self.current_frame = ttk.Frame(self.root)
        self.current_frame.pack(fill='both', expand=True, padx=20, pady=15)

        header = ttk.Frame(self.current_frame)
        header.pack(fill='x', pady=(0, 15))
        ttk.Label(header, text='刷题统计', font=self.FONT_TITLE, background=self.COLOR_BG).pack(side='left')
        ttk.Button(header, text='返回', command=self.show_main_menu).pack(side='right')

        sf = ScrollableFrame(self.current_frame)
        sf.pack(fill='both', expand=True)

        stats = self.progress.get_stats()
        wrong_count = self.progress.get_wrong_count()

        # Overall stats
        ttk.Label(sf.scrollable, text=f'总进度: 已做 {stats["total"]} 题 | 正确率 {stats["accuracy"]:.1f}% | 错题 {wrong_count} 题',
                  font=self.FONT_HEADING).pack(pady=10)

        ttk.Separator(sf.scrollable, orient='horizontal').pack(fill='x', pady=10)

        # Per-subject stats
        done_map = self.progress.data.get('done', {})
        stat_map = self.progress.data.get('stats', {})

        for subject in self.data.get_subjects():
            total = 0
            done = 0
            correct = 0
            for q in self.data.get_questions(subject):
                total += 1
                qid = str(q['id'])
                if qid in done_map:
                    done += 1
                if stat_map.get(qid, False):
                    correct += 1

            if total == 0:
                continue

            acc = correct / done * 100 if done > 0 else 0
            pct = done / total * 100

            row = ttk.Frame(sf.scrollable)
            row.pack(fill='x', pady=5)
            ttk.Label(row, text=subject, font=self.FONT_BODY, width=16).pack(side='left')
            bar = ttk.Progressbar(row, length=300, mode='determinate', maximum=total, value=done)
            bar.pack(side='left', padx=10)
            ttk.Label(row, text=f'{done}/{total} ({pct:.0f}%)  正确率:{acc:.0f}%',
                      font=self.FONT_SMALL).pack(side='left', padx=5)

        ttk.Separator(sf.scrollable, orient='horizontal').pack(fill='x', pady=10)

        # Per-year stats
        ttk.Label(sf.scrollable, text='按年份统计', font=self.FONT_HEADING).pack(pady=10)
        years = self.data.get_years()
        year_stats = {}
        for y in years:
            qs = [q for q in self.data.get_questions('全部') if q.get('year') == y]
            total_y = len(qs)
            done_y = sum(1 for q in qs if str(q['id']) in done_map)
            correct_y = sum(1 for q in qs if stat_map.get(str(q['id']), False))

            if total_y > 0:
                row = ttk.Frame(sf.scrollable)
                row.pack(fill='x', pady=3)
                ttk.Label(row, text=f'{y}年', font=self.FONT_BODY, width=8).pack(side='left')
                bar = ttk.Progressbar(row, length=300, mode='determinate', maximum=total_y, value=done_y)
                bar.pack(side='left', padx=10)
                acc_y = correct_y/done_y*100 if done_y > 0 else 0
                ttk.Label(row, text=f'{done_y}/{total_y}  正确率:{acc_y:.0f}%',
                          font=self.FONT_SMALL).pack(side='left', padx=5)

        # Reset button
        ttk.Separator(sf.scrollable, orient='horizontal').pack(fill='x', pady=10)
        ttk.Button(sf.scrollable, text='重置所有进度',
                   command=self._reset_progress).pack(pady=10)

    def _reset_progress(self):
        if messagebox.askyesno('确认', '确定要清除所有刷题进度和错题记录吗？此操作不可撤销。'):
            self.progress.data = {'wrong': {}, 'done': {}, 'stats': {}}
            self.progress.save()
            self.show_main_menu()

    # ==================== Quiz Display ====================
    def _show_quiz(self, questions, title):
        if not questions:
            messagebox.showinfo('提示', '无题目可显示')
            return

        self._clear_frame()
        self.current_frame = ttk.Frame(self.root)
        self.current_frame.pack(fill='both', expand=True, padx=20, pady=10)

        # Header
        header = ttk.Frame(self.current_frame)
        header.pack(fill='x', pady=(0, 10))
        ttk.Label(header, text=title, font=self.FONT_TITLE, background=self.COLOR_BG).pack(side='left')
        ttk.Button(header, text='返回菜单', command=self.show_main_menu).pack(side='right', padx=5)
        ttk.Label(header, text=f'共{len(questions)}题', font=self.FONT_SMALL).pack(side='right', padx=10)

        # Progress bar
        pframe = ttk.Frame(self.current_frame)
        pframe.pack(fill='x', pady=(0, 10))
        self.quiz_progress_bar = ttk.Progressbar(pframe, length=600, mode='determinate', maximum=len(questions))

        # Stats during quiz
        self.quiz_stats_label = ttk.Label(pframe, text='0/0  正确:0  错误:0', font=self.FONT_SMALL)
        self.quiz_stats_label.pack(side='right', padx=5)
        self.quiz_progress_bar.pack(side='left', fill='x', expand=True, padx=(0, 10))

        # Question display area
        self.quiz_questions = questions
        self.quiz_index = 0
        self.quiz_correct_count = 0
        self.quiz_wrong_count = 0
        self.quiz_answered = False  # current question answered?

        # Scrollable question area
        self.quiz_sf = ScrollableFrame(self.current_frame)
        self.quiz_sf.pack(fill='both', expand=True)

        # Navigation
        nav = ttk.Frame(self.current_frame)
        nav.pack(fill='x', pady=(10, 5))

        self.quiz_prev_btn = ttk.Button(nav, text='上一题', command=self._quiz_prev)
        self.quiz_prev_btn.pack(side='left', padx=5)

        self.quiz_next_btn = ttk.Button(nav, text='下一题', command=self._quiz_next)
        self.quiz_next_btn.pack(side='right', padx=5)

        ttk.Button(nav, text='交卷统计', command=self._quiz_finish).pack(side='right', padx=5)

        self.quiz_page_label = ttk.Label(nav, text='', font=self.FONT_BODY)
        self.quiz_page_label.pack(side='right', padx=20)

        self._quiz_show_question()

    def _quiz_show_question(self):
        """显示当前题目"""
        for w in self.quiz_sf.scrollable.winfo_children():
            w.destroy()
        self.quiz_answered = False

        if self.quiz_index >= len(self.quiz_questions):
            self._quiz_finish()
            return

        q = self.quiz_questions[self.quiz_index]
        total = len(self.quiz_questions)
        idx = self.quiz_index + 1

        # Update header
        subject = q.get('_subject', '')
        year = q.get('year', '')
        qtype = q.get('stTypeName', '')
        self.quiz_page_label.config(text=f'{idx}/{total}')

        # Meta info bar
        meta = ttk.Frame(self.quiz_sf.scrollable)
        meta.pack(fill='x', pady=(5, 10))
        ttk.Label(meta, text=f'[{subject}]', font=self.FONT_BODY,
                  foreground='#4a90d9', background=self.COLOR_BG).pack(side='left')
        ttk.Label(meta, text=f'  {year}年 | {qtype} | 题号{q.get("ordNum","?")}',
                  font=self.FONT_SMALL).pack(side='left', padx=5)

        # Knowledge point
        kp = q.get('knowledgePointPath', '')
        if kp:
            ttk.Label(meta, text=f'  [{kp}]', font=self.FONT_SMALL, foreground='#888').pack(side='left', padx=5)

        # Question text
        tigan = q.get('_tigan_clean', '') or self.data._strip_html(q.get('tigan', ''))
        qlabel = tk.Label(self.quiz_sf.scrollable, text=tigan, font=('Microsoft YaHei', 12),
                         wraplength=800, justify='left', bg=self.COLOR_BG)
        qlabel.pack(fill='x', pady=(10, 20))

        # Options
        opts = q.get('_options', {})
        self.quiz_option_buttons = {}
        self.quiz_result_label = None
        self.quiz_analysis_frame = None

        if opts:
            opt_frame = ttk.Frame(self.quiz_sf.scrollable)
            opt_frame.pack(fill='x', pady=5)

            for letter in sorted(opts.keys()):
                btn = tk.Button(opt_frame, text=f'{letter}. {opts[letter]}',
                              font=self.FONT_BODY, bg='white', relief='solid', bd=1,
                              padx=15, pady=10, anchor='w', wraplength=700, justify='left',
                              cursor='hand2',
                              command=lambda l=letter: self._quiz_check_answer(l))
                btn.pack(fill='x', pady=2)
                self.quiz_option_buttons[letter] = btn

        # Result & Analysis area (hidden initially)
        self.quiz_result_frame = ttk.Frame(self.quiz_sf.scrollable)
        self.quiz_result_frame.pack(fill='x', pady=(15, 5))

        # Update nav buttons
        self.quiz_prev_btn.config(state='normal' if self.quiz_index > 0 else 'disabled')
        self.quiz_next_btn.config(text='下一题' if self.quiz_index < total - 1 else '完成')
        self.quiz_progress_bar['value'] = self.quiz_index

        # Scroll to top
        self.quiz_sf.canvas.yview_moveto(0)

    def _quiz_check_answer(self, chosen):
        """检查答案"""
        if self.quiz_answered:
            return
        self.quiz_answered = True

        q = self.quiz_questions[self.quiz_index]
        correct = q.get('answer', '')
        # Handle mapped answers for shuffled mode
        if '_answer_mapped' in q:
            correct = q['_answer_mapped']

        is_correct = (chosen == correct)

        # Update stats
        if is_correct:
            self.quiz_correct_count += 1
        else:
            self.quiz_wrong_count += 1
        self.quiz_stats_label.config(text=f'{self.quiz_index+1}/{len(self.quiz_questions)}  正确:{self.quiz_correct_count}  错误:{self.quiz_wrong_count}')

        # Save progress
        self.progress.mark_answer(q['id'], is_correct)

        # Highlight buttons
        for letter, btn in self.quiz_option_buttons.items():
            btn.config(state='disabled')
            if letter == correct:
                btn.config(bg=self.COLOR_CORRECT, fg='#155724')
            elif letter == chosen and not is_correct:
                btn.config(bg=self.COLOR_WRONG, fg='#721c24')

        # Show result
        result_text = '✓ 正确！' if is_correct else f'✗ 错误！正确答案是 {correct}'
        result_color = '#28a745' if is_correct else '#dc3545'
        self.quiz_result_label = tk.Label(self.quiz_result_frame, text=result_text,
                                          font=self.FONT_HEADING, fg=result_color, bg=self.COLOR_BG)
        self.quiz_result_label.pack(anchor='w')

        # Show analysis
        analysis = q.get('_analysis_clean', '') or self.data._strip_html(q.get('analysis', ''))
        if analysis:
            aframe = ttk.Frame(self.quiz_result_frame)
            aframe.pack(fill='x', pady=(5, 0))
            ttk.Label(aframe, text='解析:', font=self.FONT_HEADING).pack(anchor='w')
            # Truncate long analysis
            if len(analysis) > 500:
                analysis = analysis[:500] + '...'
            tk.Label(aframe, text=analysis, font=self.FONT_BODY, wraplength=800,
                    justify='left', bg='#fff3cd', padx=10, pady=5).pack(fill='x', pady=5)

        self.quiz_next_btn.config(text='下一题' if self.quiz_index < len(self.quiz_questions) - 1 else '完成')

    def _quiz_prev(self):
        if self.quiz_index > 0:
            self.quiz_index -= 1
            self._quiz_show_question()

    def _quiz_next(self):
        if self.quiz_index < len(self.quiz_questions) - 1:
            self.quiz_index += 1
            self._quiz_show_question()
        else:
            self._quiz_finish()

    def _quiz_finish(self):
        total = len(self.quiz_questions)
        if total == 0:
            return
        accuracy = self.quiz_correct_count / total * 100
        messagebox.showinfo('刷题统计',
            f'本次共{total}题\n正确: {self.quiz_correct_count}\n错误: {self.quiz_wrong_count}\n正确率: {accuracy:.1f}%')
        self.show_main_menu()

    # ==================== Helpers ====================
    def _get_filtered(self):
        subject = self.current_subject.get()
        qtype = self.current_qtype.get()
        return self.data.get_questions(subject if subject != '全部' else None, qtype)

    def _get_subject_list(self):
        return self.data.get_subjects()

    def run(self):
        self.root.mainloop()


if __name__ == '__main__':
    app = QuizApp()
    app.run()
