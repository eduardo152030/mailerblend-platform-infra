import json
import pathlib
import sqlite3

db = pathlib.Path('data/db/memory.sqlite').resolve()
conn = sqlite3.connect(db.as_uri() + '?mode=ro', uri=True)
results = {}
for entity, sql in {
  'learning': "select hex(id), body_sha256, trust_class, hex(author_id) from pages where path='notes/codex-learning.md' and is_latest=1",
  'checkpoint_session_handoff': "select hex(s.id), s.started_at, s.ended_at, hex(s.summary_page_id), hex(h.id), h.state from sessions s join observations o on o.session_id=s.id left join handoffs h on h.from_session_id=s.id where o.kind='user-prompt' and o.body like '%cobaltspoolquartz%'",
}.items():
    results[entity] = conn.execute(sql).fetchall()
    assert results[entity] and all(results[entity][0][:5])
print(json.dumps(results,sort_keys=True,default=lambda value: value.hex()))
