# Project team (name and student ID)
# 项目组成员（姓名与学号）
# Ping Lu 40881056
# xiyao Li 50205246
# Xinyi Xu 78287646

import asyncio
from types import SimpleNamespace
import pytest
from google.genai import errors
from ai_coder.gemini import Gemini
from ai_coder.models import Application
from ai_coder.usage import Ledger

VALID = '{"files":[{"path":"app.py","content":"pass"},{"path":"logic.py","content":"pass"},{"path":"README.md","content":"Run"}]}'

# Verify provider retry is bounded and tracked.
@pytest.mark.parametrize('recover', [True, False])
def test_provider_retry_is_bounded_and_tracked(tmp_path, monkeypatch, recover):
    waits=[]
    # Record backoff without delaying the test.
    async def sleep(delay): waits.append(delay)
    monkeypatch.setattr('ai_coder.gemini.asyncio.sleep', sleep)
    class Models:
        attempts=0
        # Simulate temporary provider errors and optional recovery.
        async def generate_content(self, **kwargs):
            self.attempts+=1
            if not recover or self.attempts < 4:
                raise errors.ServerError(503, {'error':{'message':'High demand'}})
            return SimpleNamespace(text=VALID, usage_metadata=None)
    model=Models()
    adapter=Gemini(Ledger(tmp_path/'usage.jsonl'), client=SimpleNamespace(aio=SimpleNamespace(models=model)))
    call=adapter.generate('r','planner','plan',{},Application)
    if recover: asyncio.run(call)
    else:
        with pytest.raises(RuntimeError, match='4 API attempts'): asyncio.run(call)
    assert model.attempts==4
    assert len(waits)==3
    assert all(base <= actual <= base+1 for base,actual in zip([5,10,20],waits))
    calls=adapter.ledger.calls()
    assert len(calls)==4
    assert calls[0]['error_code']==503
    assert adapter.ledger.summary()['failed_calls']==(3 if recover else 4)


# Verify failed ui has recovery without preview.
def test_failed_ui_has_recovery_without_preview():
    import gradio as gr
    from ai_coder.ui import display_values
    result={'status':'FAILED','detail':'one failing test','reports':[], 'trace':[]}
    values=display_values(('FAILED', '', '', {}, [], {}, 'failure.zip',result,gr.update(interactive=True)))
    assert values[10]['value']=='Generate again'
    assert values[12]['visible'] is False
    assert values[8]['label']=='Download diagnostics'
    assert values[15]['visible'] is True
    assert 'What to do next' in values[11]


# Verify running ui hides unused controls.
def test_running_ui_hides_unused_controls():
    import gradio as gr
    from ai_coder.ui import display_values
    values=display_values(('Starting','','',{},[],{},None,None,gr.update(interactive=False)))
    assert values[8]['visible'] is False
    assert values[12]['visible'] is False
    assert values[14]['visible'] is False
    assert values[16]['interactive'] is False
    assert 'Generation in progress' in values[11]


# Do not start a preview while generation owns the shared operation lock.
def test_preview_rejected_during_generation(monkeypatch):
    from ai_coder import ui
    monkeypatch.setattr(ui, 'PREVIEW', None)
    ui.BUSY.acquire()
    try:
        with pytest.raises(Exception, match='generation'):
            ui.start_preview({'status': 'PASSED', 'generated': '/not-used'})
    finally:
        ui.BUSY.release()


# Serialize generation and preview UI events to prevent stale completion updates.
def test_preview_and_generation_share_queue():
    from ai_coder.ui import build_ui
    app = build_ui()
    operations = [fn for fn in app.fns.values() if fn.fn and fn.fn.__name__ in {'generate_display', 'preview_display', 'stop_preview_display'}]
    assert len(operations) == 3
    assert {fn.concurrency_id for fn in operations} == {'generation'}
