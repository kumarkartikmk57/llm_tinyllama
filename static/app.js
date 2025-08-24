(function(){
  const $ = (sel, el = document) => el.querySelector(sel);
  const messagesEl = $('#messages');
  const form = $('#chat-form');
  const input = $('#chat-input');
  const sendBtn = $('#send-btn');
  const clearBtn = $('#clear-btn');

  function getSessionId(){
    let id = localStorage.getItem('kartz_session_id');
    if(!id){
      id = self.crypto?.randomUUID?.() || (Date.now().toString(36) + Math.random().toString(36).slice(2));
      localStorage.setItem('kartz_session_id', id);
    }
    return id;
  }

  const sessionId = getSessionId();

  function addMessage(role, content){
    const div = document.createElement('div');
    div.className = `message ${role}`;
    div.innerHTML = `<div class="role ${role}">${role === 'user' ? 'You' : 'KartZ LLM'}</div><div class="content">${escapeHtml(content)}</div>`;
    messagesEl.appendChild(div);
    messagesEl.scrollTop = messagesEl.scrollHeight;
  }

  function escapeHtml(str){
    return str.replace(/&/g, '&amp;')
              .replace(/</g, '&lt;')
              .replace(/>/g, '&gt;')
              .replace(/"/g, '&quot;')
              .replace(/'/g, '&#039;');
  }

  async function loadHistory(){
    try{
      const res = await fetch(`/api/history?session_id=${encodeURIComponent(sessionId)}`);
      const data = await res.json();
      (data.messages || []).forEach(m => {
        if(m.role === 'system') return; // don't show system prompt
        addMessage(m.role, m.content || '');
      });
    }catch(e){
      console.warn('Failed to load history', e);
    }
  }

  async function sendMessage(text){
    sendBtn.disabled = true;
    addMessage('user', text);
    input.value = '';
    try{
      const res = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ session_id: sessionId, message: text })
      });
      if(!res.ok){
        const err = await res.json().catch(()=>({detail: res.statusText}))
        throw new Error(err.detail || 'Request failed');
      }
      const data = await res.json();
      addMessage('assistant', data.reply);
    }catch(e){
      addMessage('assistant', `Error: ${e.message}`);
    }finally{
      sendBtn.disabled = false;
    }
  }

  form.addEventListener('submit', (e) => {
    e.preventDefault();
    const text = (input.value || '').trim();
    if(!text) return;
    sendMessage(text);
  });

  clearBtn.addEventListener('click', async () => {
    try{
      await fetch(`/api/clear?session_id=${encodeURIComponent(sessionId)}`, { method: 'POST' });
      messagesEl.innerHTML = '';
    }catch(e){
      console.warn('Failed to clear session', e);
    }
  });

  loadHistory();
})();