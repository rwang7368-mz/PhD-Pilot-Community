"""Question storage with reversible, explicitly confirmed merges. No network access."""
import json
import sqlite3
from contextlib import contextmanager

_ASCII_CASE=str.maketrans('ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz')


def key(q):
    # Match the existing UNIQUE COLLATE NOCASE constraint, including in old databases.
    return q.strip().translate(_ASCII_CASE)


def variants_for(question,questions):
    seen={key(question)}
    result=[]
    for q in questions:
        if not isinstance(q,str) or not q.strip() or '\x00' in q:
            raise ValueError('其他问法需要非空的文本。')
        k=key(q)
        if k not in seen:
            seen.add(k)
            result.append(q.strip())
    return result


def combine_answers(rows):
    seen=set()
    answers=[]
    for _,_,a in rows:
        normalized=' '.join(a.split())
        if normalized not in seen:
            seen.add(normalized)
            answers.append(a.strip())
    return '\n\n'.join(answers)


class Bank:
    def __init__(self,path):
        path.parent.mkdir(exist_ok=True,parents=True)
        self.db=sqlite3.connect(path)
        self.db.execute('PRAGMA secure_delete=ON')
        self.db.execute('PRAGMA foreign_keys=ON')
        self.db.execute('CREATE TABLE IF NOT EXISTS qa (id INTEGER PRIMARY KEY, q TEXT UNIQUE COLLATE NOCASE, a TEXT)')
        self.db.execute('''CREATE TABLE IF NOT EXISTS qa_variants(
            qa_id INTEGER PRIMARY KEY REFERENCES qa(id) ON DELETE CASCADE,
            forms TEXT NOT NULL, originals TEXT)''')
        self.reload()

    def reload(self):
        self.version=self.db.execute('PRAGMA data_version').fetchone()[0]
        self.rows=self.db.execute('SELECT id,q,a FROM qa ORDER BY id').fetchall()
        self.variants={}
        self.reversible=set()
        for uid,forms,undo in self.db.execute('SELECT qa_id,forms,originals IS NOT NULL FROM qa_variants'):
            self.variants[uid]=json.loads(forms)
            if undo:
                self.reversible.add(uid)

    def questions(self,uid,q):
        return [q,*self.variants.get(uid,())]

    def names(self,exclude=()):
        return {key(prompt) for uid,q,_ in self.rows if uid not in exclude for prompt in self.questions(uid,q)}

    def export_records(self):
        return [dict(q=q,a=a,**({'variants':self.variants[uid]} if self.variants.get(uid) else {}))
                for uid,q,a in self.rows]

    @contextmanager
    def change(self):
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            if self.version!=self.db.execute('PRAGMA data_version').fetchone()[0]:
                raise ValueError('题库在其他窗口中有变化，请重新打开题库后再试。')
            yield
        self.reload()

    def _insert(self,q,a,forms,originals=None,uid=None):
        cursor=self.db.execute('INSERT INTO qa(id,q,a) VALUES (?,?,?)',(uid,q,a))
        if forms or originals:
            backup=json.dumps(originals,ensure_ascii=False) if originals else None
            self.db.execute('INSERT INTO qa_variants VALUES (?,?,?)',
                            (cursor.lastrowid,json.dumps(forms,ensure_ascii=False),backup))

    def add(self,rows):
        count=0
        with self.change():
            taken=self.names()
            for q,a,*extra in rows:
                if key(q) in taken:
                    continue
                forms=variants_for(q,extra[0] if extra else ())
                if any(key(f) in taken for f in forms):
                    raise ValueError('其他问法与现有题目重复，请核对 JSON 后再导入。')
                self._insert(q,a,forms)
                taken.update(key(f) for f in [q,*forms])
                count+=1
        return count

    def update(self,uid,q,a):
        with self.change():
            if key(q) in self.names({uid}):
                raise ValueError('问题与另一题或其问法重复。')
            self.db.execute('UPDATE qa SET q=?,a=? WHERE id=?',(q,a,uid))
            if uid in self.variants:
                old=next(title for i,title,_ in self.rows if i==uid)
                forms=variants_for(q,[*self.variants[uid],old])
                self.db.execute('UPDATE qa_variants SET forms=? WHERE qa_id=?',(json.dumps(forms,ensure_ascii=False),uid))

    def remove(self,uid):
        with self.change():
            self.db.execute('DELETE FROM qa WHERE id=?',(uid,))

    def _original(self,row):
        uid,q,a=row
        entry=self.db.execute('SELECT originals FROM qa_variants WHERE qa_id=?',(uid,)).fetchone()
        prior=json.loads(entry[0]) if entry and entry[0] else None
        return [q,a,self.variants.get(uid,[]),prior]

    def merge(self,rows,question,answer):
        """Compare against the preview again, then write the whole group atomically."""
        question,answer=question.strip(),answer.strip()
        ids={uid for uid,_,_ in rows}
        if len(ids)<2 or len(ids)!=len(rows) or not question or not answer or '\x00' in question+answer:
            raise ValueError('请至少选择两道不同的题，并填写完整的主问题和回答。')
        with self.change():
            if not set(rows).issubset(set(self.rows)):
                raise ValueError('原题已变化，请重新选择。')
            if key(question) in self.names(ids):
                raise ValueError('主问题与组外题目或问法重复。请改写主问题或将该题一并选中。')
            forms=variants_for(question,(s for uid,q,_ in rows for s in self.questions(uid,q)))
            originals=[self._original(row) for row in rows]
            self.db.executemany('DELETE FROM qa WHERE id=?',[(i,) for i in ids])
            self._insert(question,answer,forms,originals,min(ids))
        return min(ids)

    def undo(self,uid):
        """Only replace the selected merged entry. Nested groups keep their own history."""
        with self.change():
            entry=self.db.execute('SELECT originals FROM qa_variants WHERE qa_id=?',(uid,)).fetchone()
            if not entry or not entry[0]:
                raise ValueError('该题没有可撤销的合并。')
            original=json.loads(entry[0])
            other=self.names({uid})
            if any(key(t) in other for q,a,forms,prior in original for t in [q,*forms]):
                raise ValueError('原题与其他题目重名，请先处理重名题。')
            self.db.execute('DELETE FROM qa WHERE id=?',(uid,))
            for i,(q,a,forms,prior) in enumerate(original):
                self._insert(q,a,forms,prior,uid if i==0 else None)
        return len(original)
